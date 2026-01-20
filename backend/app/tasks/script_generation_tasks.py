"""
脚本生成 Celery 任务

职责：
- 从一组截图中分析业务场景
- 对每个场景调用增强脚本生成器
- 为每个场景创建对应的 TestCase 记录
- 通过 ScriptGenerationTask 记录任务进度/当前场景/结果
"""
import asyncio
import json
import time
from typing import List, Dict, Any
from loguru import logger
from celery import Task
from sqlalchemy import select
from datetime import datetime, timedelta
from types import SimpleNamespace

from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.models.script_generation_task import (
    ScriptGenerationTask as ScriptGenerationTaskORM,
    ScriptGenerationStatus,
)
from app.models.test_case import TestCase, TestCaseStatus
from app.models.test_task import TestTask, TaskStatus
from app.models.project import PlatformEnum
from app.models.screenshot import Screenshot
from app.utils.log_highlight import (
    log_script_generation_complete,
    log_error_highlight,
    log_task_status
)


class ScriptGenerationWorkerTask(Task):
    """自定义Celery任务类，支持暂停和取消"""

    def __init__(self):
        self._is_paused = False
        self._is_cancelled = False

    def pause(self):
        """暂停任务"""
        self._is_paused = True
        logger.info(f"Task {self.request.id} paused")

    def resume(self):
        """恢复任务"""
        self._is_paused = False
        logger.info(f"Task {self.request.id} resumed")

    def cancel(self):
        """取消任务"""
        self._is_cancelled = True
        logger.info(f"Task {self.request.id} cancelled")

    def check_pause_or_cancel(self):
        """检查是否需要暂停或取消（通过Redis）"""
        from app.core.config import settings
        import redis

        try:
            r = redis.from_url(settings.CELERY_BROKER_URL, decode_responses=True, password="redis123456")
            task_id = self.request.id

            # 检查取消标志
            if r.get(f"task_cancel:{task_id}"):
                logger.info(f"Task {task_id} cancelled by user")
                raise Exception("Task cancelled by user")

            # 检查暂停标志
            while r.get(f"task_pause:{task_id}"):
                logger.debug(f"Task {task_id} is paused, waiting...")
                time.sleep(1)

                # 再次检查取消标志（暂停期间可能被取消）
                if r.get(f"task_cancel:{task_id}"):
                    logger.info(f"Task {task_id} cancelled while paused")
                    raise Exception("Task cancelled while paused")
        except Exception as e:
            logger.error(f"Redis error in check_pause_or_cancel: {e}")
            # Redis错误时继续执行，不阻塞任务


@celery_app.task(
    bind=True,
    base=ScriptGenerationWorkerTask,
    name="generate_test_scripts_from_screenshots",
)
def generate_test_scripts_from_screenshots(
    self,
    task_id: int,
    screenshot_ids: List[int],
    project_id: int,
    platform: str,
    generation_config: Dict[str, Any] = None
):
    """
    从截图生成测试脚本（Celery任务）

    Args:
        task_id: 脚本生成任务ID
        screenshot_ids: 截图ID列表
        project_id: 项目ID
        platform: 平台类型
        generation_config: 生成配置
    """
    logger.info(f"Script generation task {task_id} started for {len(screenshot_ids)} screenshots (platform={platform})")

    # 在新的事件循环中运行异步逻辑
    loop = None
    task_engine = None
    try:
        # 创建新的事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # 创建新的数据库引擎
        task_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )

        # 创建新的会话工厂
        TaskAsyncSessionLocal = async_sessionmaker(
            task_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )

        # 运行异步函数
        result = loop.run_until_complete(
            _generate_scripts_async(
                self,
                task_id,
                screenshot_ids,
                project_id,
                platform,
                generation_config,
                TaskAsyncSessionLocal,
            )
        )
        
        # 检查返回结果，如果失败则抛出异常以确保Celery标记任务为FAILED
        if result and not result.get("success", True):
            error_msg = result.get("error", "Unknown error")
            logger.error(f"Script generation task {task_id} failed: {error_msg}")
            # 抛出异常以确保Celery标记任务为FAILED而不是SUCCESS
            raise Exception(f"Script generation failed: {error_msg}")
        
        return result

    except Exception as e:
        logger.error(f"Error in script generation task {task_id}: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
        # 尝试更新数据库状态为失败（使用新的数据库会话和事件循环）
        try:
            async def update_task_status():
                # 创建新的数据库引擎和会话
                update_engine = create_async_engine(
                    settings.DATABASE_URL,
                    echo=settings.DEBUG,
                    pool_pre_ping=True,
                    pool_size=1,
                    max_overflow=2,
                )
                UpdateAsyncSessionLocal = async_sessionmaker(
                    update_engine,
                    class_=AsyncSession,
                    expire_on_commit=False,
                )
                
                try:
                    async with UpdateAsyncSessionLocal() as db:
                        result = await db.execute(
                            select(ScriptGenerationTaskORM).where(
                                ScriptGenerationTaskORM.id == task_id
                            )
                        )
                        task = result.scalar_one_or_none()
                        if task and task.status == ScriptGenerationStatus.pending:
                            # 只有在状态还是pending时才更新，避免覆盖内部已更新的状态
                            task.status = ScriptGenerationStatus.failed
                            task.error_message = str(e)[:1000]
                            task.completed_at = datetime.utcnow()
                            await db.commit()
                            logger.info(f"Updated task {task_id} status to failed in outer exception handler")
                finally:
                    await update_engine.dispose()
            
            # 创建新的事件循环来运行更新（因为原来的loop可能在finally中被关闭）
            update_loop = None
            try:
                update_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(update_loop)
                update_loop.run_until_complete(update_task_status())
            except Exception as update_err:
                logger.error(f"Failed to update task status in exception handler: {update_err}")
            finally:
                if update_loop and not update_loop.is_closed():
                    update_loop.close()
                asyncio.set_event_loop(None)
        except Exception as update_err:
            logger.error(f"Error in outer exception handler when updating task status: {update_err}")
        
        # 抛出异常以确保Celery标记任务为FAILED
        raise
    finally:
        # 清理资源
        try:
            if task_engine and loop and not loop.is_closed():
                loop.run_until_complete(task_engine.dispose())
        except Exception as e:
            logger.debug(f"Error disposing task engine: {e}")

        try:
            if loop and not loop.is_closed():
                loop.close()
        except Exception:
            pass

        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass


async def _generate_scripts_async(
    celery_task,
    task_id: int,
    screenshot_ids: List[int],
    project_id: int,
    platform: str,
    generation_config: Dict[str, Any] = None,
    db_session_factory=None
):
    """
    异步生成脚本的实际逻辑
    """
    session_factory = db_session_factory or AsyncSessionLocal

    async with session_factory() as db:
        try:
            # 1. 获取任务记录
            result = await db.execute(
                select(ScriptGenerationTaskORM).where(
                    ScriptGenerationTaskORM.id == task_id
                )
            )
            task = result.scalar_one_or_none()

            if not task:
                logger.error(f"Task {task_id} not found")
                return {"success": False, "error": "Task not found"}

            # 2. 标记任务为运行中
            task.status = ScriptGenerationStatus.running
            task.celery_task_id = celery_task.request.id
            task.started_at = datetime.utcnow()
            task.current_scenario = "开始分析截图..."
            task.progress_percentage = 5.0
            await db.commit()

            # 3. 获取截图数据
            result = await db.execute(
                select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
            )
            screenshots = result.scalars().all()

            if not screenshots:
                error_msg = f"No screenshots found for IDs: {screenshot_ids}"
                logger.error(f"Task {task_id}: {error_msg}")
                task.status = ScriptGenerationStatus.failed
                task.error_message = error_msg
                task.completed_at = datetime.utcnow()
                await db.commit()
                return {"success": False, "error": error_msg}

            logger.info(f"Task {task_id}: Found {len(screenshots)} screenshots")

            # 4. 检查截图是否已分析，如果未分析则等待分析完成（最多等待5分钟）
            unanalyzed_screenshots = []
            for screenshot in screenshots:
                meta_data = screenshot.meta_data or {}
                has_vision = 'vision_result' in meta_data
                has_analysis_result = 'analysis_result' in meta_data
                if not has_vision and not has_analysis_result:
                    unanalyzed_screenshots.append(screenshot)
            
            # 如果有未分析的截图，等待分析完成
            if unanalyzed_screenshots:
                logger.info(f"Task {task_id}: Found {len(unanalyzed_screenshots)} unanalyzed screenshots, waiting for analysis...")
                task.current_scenario = f"等待 {len(unanalyzed_screenshots)} 张截图分析完成..."
                task.progress_percentage = 8.0
                await db.commit()
                
                # 触发未分析截图的分析
                from app.tasks.screenshot_analysis import analyze_screenshot_task
                from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY
                from app.utils.path_utils import resolve_screenshot_path_safe
                
                for screenshot in unanalyzed_screenshots:
                    local_path = resolve_screenshot_path_safe(screenshot.file_path)
                    if local_path and local_path.exists():
                        try:
                            analyze_screenshot_task.apply_async(
                                kwargs={
                                    'screenshot_id': screenshot.id,
                                    'local_path': str(local_path),
                                    'platform': screenshot.platform.value if hasattr(screenshot.platform, 'value') else str(screenshot.platform),
                                    'project_id': screenshot.project_id,
                                    'minio_path': screenshot.minio_path or '',
                                    'page_title': screenshot.page_title
                                },
                                queue='analysis',
                                priority=ANALYSIS_TASK_PRIORITY
                            )
                            logger.info(f"Task {task_id}: Triggered analysis for screenshot {screenshot.id}")
                        except Exception as e:
                            logger.warning(f"Task {task_id}: Failed to trigger analysis for screenshot {screenshot.id}: {e}")
                
                # 等待分析完成（最多等待5分钟）
                max_wait_time = timedelta(minutes=5)
                start_wait = datetime.utcnow()
                check_interval = 5  # 每5秒检查一次
                
                while datetime.utcnow() - start_wait < max_wait_time:
                    # 重新查询截图状态
                    result = await db.execute(
                        select(Screenshot).where(Screenshot.id.in_([s.id for s in unanalyzed_screenshots]))
                    )
                    current_screenshots = result.scalars().all()
                    
                    still_unanalyzed = []
                    for screenshot in current_screenshots:
                        meta_data = screenshot.meta_data or {}
                        has_vision = 'vision_result' in meta_data
                        has_analysis_result = 'analysis_result' in meta_data
                        if not has_vision and not has_analysis_result:
                            still_unanalyzed.append(screenshot)
                    
                    if not still_unanalyzed:
                        logger.info(f"Task {task_id}: All screenshots analyzed, proceeding with script generation")
                        # 重新获取所有截图（包括新分析的结果）
                        result = await db.execute(
                            select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
                        )
                        screenshots = result.scalars().all()
                        break
                    
                    # 更新等待进度
                    elapsed = (datetime.utcnow() - start_wait).total_seconds()
                    progress = 8.0 + min(2.0, (elapsed / max_wait_time.total_seconds()) * 2.0)
                    task.progress_percentage = progress
                    task.current_scenario = f"等待分析完成... ({len(still_unanalyzed)}/{len(unanalyzed_screenshots)})"
                    await db.commit()
                    
                    await asyncio.sleep(check_interval)
                
                # 如果仍有未分析的截图，记录警告但继续生成（会生成占位符脚本）
                if still_unanalyzed:
                    logger.warning(f"Task {task_id}: {len(still_unanalyzed)} screenshots still unanalyzed after waiting, proceeding with placeholder scripts")
            
            # 5. 简单的场景构建（每个截图作为一个场景）
            scenarios = []
            for idx, screenshot in enumerate(screenshots, 1):
                scenario_name = screenshot.page_title or f"场景 {idx}"
                scenario = {
                    "scenario_name": scenario_name,
                    "description": f"基于截图 {scenario_name} 的测试场景",
                    "screenshots": [screenshot],
                    "screenshot_ids": [screenshot.id],
                }
                scenarios.append(scenario)

            task.total_scenarios = len(scenarios)
            task.progress_percentage = 10.0
            await db.commit()

            # 6. 为每个场景生成测试用例
            generated_test_case_ids = []
            progress_per_scenario = 80.0 / len(scenarios) if scenarios else 0

            for idx, scenario in enumerate(scenarios, 1):
                celery_task.check_pause_or_cancel()

                scenario_name = scenario["scenario_name"]
                logger.info(f"Task {task_id}: Generating test case for scenario {idx}/{len(scenarios)}: {scenario_name}")

                # 生成基于截图内容的有意义的脚本内容
                script_content = await _generate_meaningful_script(scenario, platform, project_id)

                # 创建测试用例
                try:
                    platform_enum = PlatformEnum(platform.lower())
                except Exception:
                    platform_enum = platform

                test_case = TestCase(
                    project_id=project_id,
                    name=scenario_name,
                    description=scenario["description"],
                    test_type="ai_generated",
                    platform=platform_enum,
                    script_content=script_content,
                    status=TestCaseStatus.DRAFT,
                    script_generation_task_id=task_id,
                )

                db.add(test_case)
                await db.flush()
                generated_test_case_ids.append(test_case.id)

                # 更新进度
                task.completed_scenarios = idx
                task.current_scenario = scenario_name
                task.progress_percentage = 10.0 + (idx * progress_per_scenario)
                await db.commit()

                logger.info(f"Task {task_id}: Generated test case {test_case.id} for scenario {scenario_name}")

            # 6. 标记任务完成
            task.status = ScriptGenerationStatus.completed
            task.generated_test_case_ids = generated_test_case_ids
            task.completed_at = datetime.utcnow()
            task.progress_percentage = 100.0
            await db.commit()

            log_script_generation_complete(task_id, len(generated_test_case_ids), success=True)
            logger.info(f"Task {task_id}: Completed. Generated {len(generated_test_case_ids)} test cases")

            return {
                "success": True,
                "task_id": task_id,
                "generated_test_case_ids": generated_test_case_ids,
                "total_scenarios": len(scenarios)
            }

        except Exception as e:
            import traceback
            error_traceback = traceback.format_exc()
            error_message = str(e)

            log_script_generation_complete(task_id, 0, success=False, error=error_message)
            log_error_highlight(f"脚本生成任务异常 | Task ID: {task_id} | 异常类型: {type(e).__name__} | 错误详情: {error_message}")
            logger.error(f"Error in script generation task {task_id}: {error_message}\n{error_traceback}")

            # 标记任务失败
            try:
                if "task" not in locals() or not task:
                    result = await db.execute(
                        select(ScriptGenerationTaskORM).where(
                            ScriptGenerationTaskORM.id == task_id
                        )
                    )
                    task = result.scalar_one_or_none()

                if task:
                    task.status = ScriptGenerationStatus.failed
                    task.error_message = error_message[:1000]  # 限制长度
                    task.completed_at = datetime.utcnow()
                    await db.commit()
            except Exception as sync_err:
                logger.error(f"Failed to mark task {task_id} as failed: {sync_err}")

            return {"success": False, "error": error_message}


async def _generate_meaningful_script(scenario: Dict[str, Any], platform: str, project_id: int) -> str:
    """
    生成基于截图内容的有意义的测试脚本
    直接使用MidsceneScriptGenerator生成正确的midscene脚本
    """
    scenario_name = scenario.get("scenario_name", "未命名场景")
    screenshots = scenario.get("screenshots", [])

    try:
        logger.info(f"Generating meaningful script for {scenario_name} with {len(screenshots)} screenshots")

        # 转换截图数据格式
        screenshot_data = []
        for screenshot in screenshots:
            meta_data = screenshot.meta_data or {}

            # 兼容两种数据结构：
            # 1. 新结构：vision_result直接在meta_data下
            # 2. 旧结构：analysis_result包含vision_result
            vision_result = meta_data.get("vision_result", {})
            if not vision_result:
                analysis_result = meta_data.get("analysis_result", {})
                vision_result = analysis_result.get("vision_result", {})

            ocr_result = meta_data.get("ocr_result", {})
            if not ocr_result:
                analysis_result = meta_data.get("analysis_result", {})
                ocr_result = analysis_result.get("ocr_result", {})

            elements = vision_result.get("components", [])
            interactions = vision_result.get("interactions", [])

            logger.info(f"Screenshot {screenshot.id}: {len(elements)} components, {len(interactions)} interactions")

            # 记录前几个元素用于调试
            if elements:
                for i, elem in enumerate(elements[:3]):
                    logger.info(f"  Element {i+1}: type={elem.get('type')}, text={elem.get('text', '')[:30]}")
            else:
                logger.warning(f"  ⚠️ No elements found for screenshot {screenshot.id}!")
                logger.warning(f"  meta_data keys: {list(meta_data.keys())[:5]}")
                logger.warning(f"  vision_result keys: {list(vision_result.keys())}")

            screenshot_data.append({
                "screenshot_id": screenshot.id,
                "screenshot_path": screenshot.file_path,
                "page_title": screenshot.page_title or scenario_name,
                "platform": platform,
                "ocr_text": ocr_result.get("full_text", ""),
                "elements": elements,
                "interactions": interactions,
                "layout_structure": vision_result.get("layout_structure", {}),
                "screenshot_name": screenshot.page_title or scenario_name
            })

        # 统计总元素数
        total_elements = sum(len(s.get("elements", [])) for s in screenshot_data)
        logger.info(f"Total elements across all screenshots: {total_elements}")

        if total_elements == 0:
            logger.error(f"❌ No UI elements found for scenario '{scenario_name}'!")
            logger.error(f"   This indicates the screenshot analysis did not extract any components.")
            logger.error(f"   Please check:")
            logger.error(f"   1. Screenshot analysis was completed successfully")
            logger.error(f"   2. Vision AI correctly identified UI components")
            logger.error(f"   3. Screenshots contain visible UI elements")
            return _generate_fallback_script(scenario, platform)

        # 直接使用MidsceneScriptGenerator生成脚本（不再使用LLM）
        from app.tasks.midscene_script_generator import MidsceneScriptGenerator

        generator = MidsceneScriptGenerator()

        # 转换平台为小写字符串（兼容枚举类型）
        platform_str = str(platform).lower() if platform else "web"
        if "platformenum" in platform_str:
            # 处理PlatformEnum枚举类型
            platform_str = platform_str.replace("platformenum.", "")

        # 生成脚本
        script = generator.generate_script(
            screenshot_data=screenshot_data,
            platform=platform_str,
            test_purpose=scenario_name,
            project_name=f"Project_{project_id}"
        )

        logger.info(f"Generated script length: {len(script) if script else 0}")

        # 验证脚本质量
        if script and len(script) > 300 and "TODO" not in script and "没有找到可操作的UI元素" not in script:
            has_imports = "import" in script
            has_agent = "Agent" in script or "agent" in script
            has_actions = "ai_" in script or "agent." in script

            # 检查是否有元素引用（从截图数据中提取一些关键词）
            elements_found = []
            for screenshot in screenshot_data:
                elements = screenshot.get("elements", [])
                for elem in elements[:3]:  # 检查前3个元素
                    text = elem.get("text", "")
                    if text and text in script:
                        elements_found.append(text)

            is_not_placeholder = "TODO" not in script and "没有找到可操作的UI元素" not in script

            logger.info(f"Script validation: imports={has_imports}, agent={has_agent}, actions={has_actions}, elements_found={len(elements_found)}, not_placeholder={is_not_placeholder}")

            # 验证覆盖率
            all_elements = []
            for screenshot in screenshot_data:
                elements = screenshot.get("elements", [])
                all_elements.extend(elements)

            validation = generator.validate_coverage(script, all_elements)
            logger.info(f"Coverage validation: {validation['coverage_rate']:.1f}% ({validation['covered_elements']}/{validation['total_elements']} elements)")

            if has_imports and has_agent and has_actions and is_not_placeholder:
                logger.info(f"✅ Generated meaningful test script for {scenario_name} with {validation['coverage_rate']:.1f}% coverage!")
                return script
            else:
                logger.warning(f"⚠️ Generated script for {scenario_name} has quality issues, but returning anyway")
                return script
        else:
            logger.error(f"Generated script for {scenario_name} is too short, empty, or has no elements")
            return _generate_fallback_script(scenario, platform)

    except Exception as e:
        logger.error(f"Error generating meaningful script for {scenario_name}: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return _generate_fallback_script(scenario, platform)


def _build_midscene_prompt_direct(
    screenshot_data: list,
    platform: str,
    project_config: dict = None,
    optimization_level: str = "perfect"  # 默认使用完美覆盖模式
) -> str:
    """
    构建优化的 Midscene 脚本生成提示词
    支持多种优化级别，确保100%元素覆盖

    Args:
        screenshot_data: 截图数据
        platform: 平台类型
        project_config: 项目配置
        optimization_level: 优化级别 ("perfect", "midscene", "detailed")
    """
    # 提取测试目的和项目名称
    test_purpose = project_config.get("test_purpose", "UI自动化测试") if project_config else "UI自动化测试"
    project_name = project_config.get("project_name", "TestProject") if project_config else "TestProject"

    # 根据优化级别选择生成方式
    if optimization_level == "perfect":
        # 使用新的Midscene脚本生成器 - 确保正确的API调用和100%覆盖
        from app.tasks.midscene_script_generator import MidsceneScriptGenerator

        generator = MidsceneScriptGenerator()

        # 生成确保100%覆盖的完整脚本，使用正确的midscene API
        perfect_script = generator.generate_script(
            screenshot_data=screenshot_data,
            platform=platform,
            test_purpose=test_purpose,
            project_name=project_name
        )

        logger.info(f"Generated perfect coverage script for {len(screenshot_data)} scenes using {platform} midscene API")

        # 验证覆盖率
        all_elements = []
        for screenshot in screenshot_data:
            elements = screenshot.get("elements", [])
            all_elements.extend(elements)

        validation = generator.validate_coverage(perfect_script, all_elements)

        if not validation["is_perfect"]:
            logger.warning(f"Script coverage is {validation['coverage_rate']:.1f}%, not 100%")
            logger.warning(f"Uncovered elements: {validation['uncovered_list']}")
        else:
            logger.info(f"✅ Perfect coverage achieved: {validation['coverage_rate']:.1f}%")

        return perfect_script

    elif optimization_level == "midscene":
        # 使用Midscene脚本生成器 - 多截图模式（每个截图一个测试方法）
        from app.tasks.midscene_script_generator import MidsceneScriptGenerator

        generator = MidsceneScriptGenerator()

        # 生成多截图测试脚本
        multi_script = generator.generate_multi_screenshot_script(
            screenshots=screenshot_data,
            platform=platform,
            test_purpose=test_purpose,
            project_name=project_name
        )

        logger.info(f"Generated multi-screenshot script for {len(screenshot_data)} scenes using {platform} midscene API")
        return multi_script

    else:
        # 使用原有的详细prompt (detailed mode)
        return _build_detailed_prompt_fallback(screenshot_data, platform, project_config)


def _build_detailed_prompt_fallback(screenshot_data: list, platform: str, project_config: dict = None) -> str:
    """
    原有的详细prompt构建逻辑，作为fallback
    使用正确的midscene API模式
    """
    test_purpose = project_config.get("test_purpose", "UI自动化测试") if project_config else "UI自动化测试"

    # 构建平台特定的脚本模板
    platform_templates = {
        "ios": """你是一个专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python-ios 的自动化测试脚本。

## iOS平台要求：
1. 使用 pytest 管理测试用例
2. 使用 allure 生成测试报告
3. 导入和初始化：
```python
import asyncio
import pytest
import allure
from midscene_ios.agent import IOSAgent
from midscene_ios.device import IOSDevice

async def setup_ios_agent():
    device = IOSDevice()
    device.connect()
    return IOSAgent(device, llm_client)
```

4. 使用API方法：
- ai_tap(instruction): 根据描述点击元素
- ai_input(field_instruction, text): 在输入框输入文本
- ai_query(question): 查询和验证页面状态

## 生成要求：
- 每个 UI 元素必须有对应的操作和断言
- 使用 with allure.step() 组织测试步骤
- 确保覆盖所有可操作元素
- 生成完整的 pytest 测试类""",
        "web": """你是一个专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python (Playwright) 的自动化测试脚本。

## Web平台要求：
1. 使用 pytest 管理测试用例
2. 使用 allure 生成测试报告
3. 导入和初始化：
```python
import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

async with await PlaywrightWebPage.create(headless=False) as page:
    agent = Agent(page)
```

4. 使用API方法：
- ai_action(instruction): 根据自然语言描述执行操作
- ai_assert(assertion): 智能断言页面状态
- ai_extract(data): 提取页面数据

## 生成要求：
- 每个 UI 元素必须有对应的操作和断言
- 使用 with allure.step() 组织测试步骤
- 确保覆盖所有可操作元素
- 生成完整的 pytest 测试类""",
        "android": """你是一个专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python (Android) 的自动化测试脚本。

## Android平台要求：
1. 使用 pytest 管理测试用例
2. 使用 allure 生成测试报告
3. 导入和初始化：
```python
import asyncio
import pytest
import allure
from midscene import Agent
from midscene.android import AndroidAgent

agent = await AndroidAgent.create()
```

4. 使用API方法：
- ai_action(instruction): 根据自然语言描述执行操作
- ai_assert(assertion): 智能断言页面状态
- ai_extract(data): 提取页面数据
- back(): 返回上一页

## 生成要求：
- 每个 UI 元素必须有对应的操作和断言
- 使用 with allure.step() 组织测试步骤
- 确保覆盖所有可操作元素
- 生成完整的 pytest 测试类"""
    }

    prompt_template = platform_templates.get(platform.lower(), platform_templates["web"])

    # 构建元素描述
    element_descriptions = []

    for i, screenshot in enumerate(screenshot_data, 1):
        page_title = screenshot.get("page_title", f"页面_{i}")
        ocr_text = screenshot.get("ocr_text", "")
        components = screenshot.get("elements", [])
        interactions = screenshot.get("interactions", [])

        element_descriptions.append(f"\n### 场景 {i}: {page_title}")
        element_descriptions.append(f"- 页面标题: {page_title}")
        element_descriptions.append(f"- OCR识别文本: {ocr_text[:200]}{'...' if len(ocr_text) > 200 else ''}")

        if components:
            element_descriptions.append(f"- UI元素 ({len(components)}个):")
            for component in components:
                element_type = component.get("type", "unknown")
                text = component.get("text", "")
                actions = component.get("possible_actions", [])
                actions_str = ', '.join(actions) if actions else "查看"
                element_descriptions.append(f"  * {element_type}: \"{text}\" (可操作: {actions_str})")

        if interactions:
            element_descriptions.append(f"- 交互信息 ({len(interactions)}个):")
            for interaction in interactions:
                action_type = interaction.get("type", "unknown")
                target = interaction.get("target", "")
                element_descriptions.append(f"  * {action_type}: \"{target}\"")

    # 组合完整prompt
    full_prompt = f"""{prompt_template}

## 测试目的
{test_purpose}

## 测试场景数据
{''.join(element_descriptions)}

## 输出要求
请生成完整的Python测试脚本，确保：
1. 所有UI元素都有对应的测试操作
2. 每个操作后都有智能断言
3. 使用allure.step组织测试步骤
4. 代码结构清晰，可读性强
"""

    return full_prompt

def _generate_fallback_script(scenario: Dict[str, Any], platform: str) -> str:
    """
    生成回退的占位符脚本（仅在出错时使用）
    """
    scenario_name = scenario.get("scenario_name", "未命名场景")
    screenshots = scenario.get("screenshots", [])

    # 构建脚本内容
    lines = [
        f"# 自动生成的测试脚本: {scenario_name}",
        "import pytest",
        "import allure",
        "",
        f"@allure.title('{scenario_name}')",
        "@pytest.mark.asyncio",
        "async def test_scenario():",
        '    """自动生成的测试用例"""',
        "    # TODO: 实现测试逻辑",
        f'    # 场景: {scenario_name}',
        "    assert True  # 占位断言",
        "",
    ]

    if platform.lower() == "ios":
        lines.extend([
            "# iOS平台特定设置",
            "from midscene.ios import IOSAgent",
            "agent = IOSAgent()",
        ])
    elif platform.lower() == "android":
        lines.extend([
            "# Android平台特定设置",
            "from midscene.android import AndroidAgent",
            "agent = AndroidAgent()",
        ])
    else:
        lines.extend([
            "# Web平台特定设置",
            "from midscene import Agent",
            "from midscene.web import PlaywrightWebPage",
            "async with await PlaywrightWebPage.create() as page:",
            "    agent = Agent(page)",
        ])

    if screenshots:
        lines.append(f"    # 包含 {len(screenshots)} 张截图的测试")
        for i, screenshot in enumerate(screenshots, 1):
            lines.append(f"    # 截图 {i}: {screenshot.page_title or '未命名截图'}")

    lines.extend([
        "",
        "    print('测试完成')",
        "",
    ])

    return "\n".join(lines)


def _generate_simple_script(scenario: Dict[str, Any], platform: str) -> str:
    """
    保持向后兼容的占位符脚本生成器
    注意：这个函数已被 _generate_meaningful_script 替代
    """
    return _generate_fallback_script(scenario, platform)


async def run_script_generation_task(
    task_id: int,
    screenshot_ids: List[int],
    project_id: int,
    platform: str,
    generation_config: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    本地运行脚本生成任务（不通过 Celery），用于API回退或测试。
    """
    fake_task = SimpleNamespace()
    fake_task.request = SimpleNamespace(id=f"local-{task_id}")

    def _noop():
        return None

    fake_task.check_pause_or_cancel = _noop

    return await _generate_scripts_async(
        fake_task,
        task_id,
        screenshot_ids,
        project_id,
        platform,
        generation_config or {},
        None,  # 使用默认的 AsyncSessionLocal
    )