"""
脚本生成 Celery 任务

职责：
- 从一组截图中分析业务「场景」（ScenarioAnalyzer）
- 对每个场景调用增强脚本生成器（EnhancedScriptGenerator）
- 为每个场景创建对应的 TestCase 记录
- 通过 ScriptGenerationTask 记录任务进度 / 当前场景 / 结果

说明：
- 这里是「场景化脚本生成任务」的实现，面向 ScriptGenerationTask 表；
- 旧的基于 TestTask.task_type == \"script_generation\" 的任务逻辑在
  app.tasks.script_generation 中，暂时保留以兼容前端现有接口。
"""
import asyncio
import json
import time
import re
from typing import List, Dict, Any

from loguru import logger
from celery import Task
from sqlalchemy import select
from types import SimpleNamespace
from datetime import datetime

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
from app.ai.scenario_analyzer import scenario_analyzer
from app.ai.enhanced_script_generator import enhanced_script_generator


def _generate_jump_script(
    next_page_title: str = "",
    next_page_url: str = "",
    platform: str = "web"
) -> str:
    """
    生成跳转到下一个页面的脚本代码
    
    Args:
        next_page_title: 下一个页面的标题
        next_page_url: 下一个页面的URL（仅Web平台）
        platform: 平台类型 (web, android, ios)
        
    Returns:
        跳转脚本代码字符串
    """
    jump_script_lines = []
    
    # 添加注释说明
    jump_comment = "# 跳转到下一个相关页面"
    if next_page_title:
        jump_comment += f" ({next_page_title})"
    jump_script_lines.append(jump_comment)
    jump_script_lines.append("")
    
    if platform == "web":
        # Web平台：使用导航或AI操作跳转
        if next_page_url:
            jump_script_lines.append(f"    # 导航到下一个页面: {next_page_title}")
            jump_script_lines.append(f'    await page.navigate_to("{next_page_url}")')
        else:
            # 使用AI操作跳转
            jump_action = f"跳转到{next_page_title}" if next_page_title else "跳转到下一个页面"
            jump_script_lines.append(f"    # 使用AI跳转到下一个页面")
            jump_script_lines.append(f'    await agent.ai_action("{jump_action}")')
        
        # 添加等待和验证
        jump_script_lines.append("    # 等待页面加载完成")
        if next_page_title:
            jump_script_lines.append(f'    await agent.ai_assert("页面显示{next_page_title}相关内容")')
        else:
            jump_script_lines.append('    await agent.ai_assert("页面加载完成")')
    
    elif platform == "android":
        # Android平台：使用AI操作跳转
        jump_action = f"跳转到{next_page_title}" if next_page_title else "跳转到下一个页面"
        jump_script_lines.append(f"    # 使用AI跳转到下一个页面")
        jump_script_lines.append(f'    await agent.ai_action("{jump_action}")')
        
        # 添加等待和验证
        jump_script_lines.append("    # 等待页面加载完成")
        if next_page_title:
            jump_script_lines.append(f'    await agent.ai_assert("页面显示{next_page_title}相关内容")')
        else:
            jump_script_lines.append('    await agent.ai_assert("页面加载完成")')
    
    elif platform == "ios":
        # iOS平台：使用AI操作跳转
        jump_action = f"跳转到{next_page_title}" if next_page_title else "跳转到下一个页面"
        jump_script_lines.append(f"    # 使用AI跳转到下一个页面")
        jump_script_lines.append(f'    await agent.ai_action("{jump_action}")')
        
        # 添加等待和验证
        jump_script_lines.append("    # 等待页面加载完成")
        if next_page_title:
            jump_script_lines.append(f'    await agent.ai_assert("页面显示{next_page_title}相关内容")')
        else:
            jump_script_lines.append('    await agent.ai_assert("页面加载完成")')
    
    else:
        # 默认使用AI操作
        jump_action = f"跳转到{next_page_title}" if next_page_title else "跳转到下一个页面"
        jump_script_lines.append(f"    # 使用AI跳转到下一个页面")
        jump_script_lines.append(f'    await agent.ai_action("{jump_action}")')
        jump_script_lines.append('    await agent.ai_assert("页面加载完成")')
    
    jump_script_lines.append("")
    jump_script_lines.append('    print("✅ 已跳转到下一个页面")')
    
    return "\n".join(jump_script_lines)


def _build_fallback_script(
    scenario_name: str,
    screenshots: list[dict],
    platform: str
) -> str:
    """
    当主力模型不可用时，基于截图元数据生成兜底脚本，避免任务直接失败。
    """
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", scenario_name).strip("_") or "scenario"
    titles: list[str] = []
    urls: list[str] = []
    for idx, s in enumerate(screenshots):
        titles.append(s.get("page_title") or f"页面{idx + 1}")
        urls.append(s.get("page_url") or "")
    
    lines: list[str] = [
        f"# Fallback script generated locally for: {scenario_name}",
        "import pytest",
        "import allure",
    ]
    
    if platform == "android":
        lines.append("from midscene.android import AndroidAgent")
    elif platform == "ios":
        lines.append("from midscene.ios import IOSAgent")
    else:
        lines.append("from midscene import Agent")
        lines.append("from midscene.web import PlaywrightWebPage")
    
    lines.append("")
    lines.append(f"@allure.story('Fallback | {scenario_name}')")
    lines.append("@pytest.mark.asyncio")
    lines.append(f"async def test_{slug}_fallback():")
    lines.append('    """LLM 生成失败时的兜底脚本，基于页面标题进行最小化断言。"""')
    
    if platform == "android":
        lines.append("    agent = AndroidAgent()")
    elif platform == "ios":
        lines.append("    agent = IOSAgent()")
    else:
        lines.append("    # Create Playwright page and agent")
        lines.append("    async with await PlaywrightWebPage.create(headless=False) as page:")
        lines.append("        agent = Agent(page)")
        if urls and urls[0]:
            lines.append(f'        await page.navigate_to("{urls[0]}")')
    
    for idx, title in enumerate(titles):
        if platform != "android" and platform != "ios":
            lines.append(f'        await agent.ai_assert("页面包含{title}")')
            if idx < len(titles) - 1:
                lines.append(f'        await agent.ai_action("跳转到{titles[idx + 1]}")')
        else:
            lines.append(f'    await agent.ai_assert("页面包含{title}")')
            if idx < len(titles) - 1:
                lines.append(f'    await agent.ai_action("跳转到{titles[idx + 1]}")')

    if platform != "android" and platform != "ios":
        lines.append('        allure.attach("playwright", name="generation_mode")')
    else:
        lines.append('    allure.attach("native", name="generation_mode")')
    return "\n".join(lines)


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
        import redis  # type: ignore

        try:
            r = redis.from_url(settings.REDIS_URL)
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
                    raise Exception("Task cancelled by user")
        except redis.RedisError as e:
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
    # 初始化结果变量，确保在任何代码路径中都被定义
    results = []
    created_test_cases = []

    logger.info(f"Script generation task {task_id} started, checking initial state...")

    logger.info(
        "Starting script generation task %s for %s screenshots (platform=%s)",
        task_id,
        len(screenshot_ids),
        platform,
    )

    # 使用 asyncio 驱动异步逻辑；在 Celery worker 进程中创建新的事件循环
    # 注意：Celery worker 使用 fork，每个进程需要独立的事件循环
    # 总是创建新的事件循环，避免与父进程或其他任务的事件循环冲突
    
    # 检查是否已有正在运行的事件循环
    try:
        asyncio.get_running_loop()
        # 如果有正在运行的循环，这不应该发生在 Celery worker 中
        logger.error("Event loop is already running in Celery worker, this should not happen")
        # 如果确实有运行的循环，我们需要使用不同的策略
        # 但这种情况不应该发生，所以返回错误
        return {"success": False, "error": "Event loop conflict in Celery worker"}
    except RuntimeError:
        # 没有正在运行的循环，这是正常情况
        pass
    
    # 清除任何已设置但未运行的事件循环
    try:
        loop = asyncio.get_event_loop()
        if loop and not loop.is_closed():
            # 尝试关闭未运行的循环
            try:
                # 检查循环是否为空
                if not loop.is_running():
                    loop.close()
            except Exception:
                pass
    except RuntimeError:
        # 没有已设置的循环，这是正常情况
        pass
    
    # 清除事件循环引用
    try:
        asyncio.set_event_loop(None)
    except Exception:
        pass
    
    # 创建新的事件循环
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # 在新的事件循环中创建数据库引擎和会话工厂
    # 这确保数据库操作绑定到正确的事件循环
    task_engine = None
    try:
        # 创建新的数据库引擎，绑定到当前事件循环
        task_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=5,  # 任务中使用较小的连接池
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
        
        # 使用 run_until_complete 运行异步函数
        # 确保所有异步操作都在同一个事件循环中执行
        result = loop.run_until_complete(
            _generate_scripts_async(
                self,
                task_id,
                screenshot_ids,
                project_id,
                platform,
                generation_config,
                TaskAsyncSessionLocal,  # 传入任务专用的会话工厂
            )
        )
        return result
    except Exception as e:
        logger.error(f"Error in script generation task: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return {"success": False, "error": str(e)}
    finally:
        # 清理：关闭事件循环
        # 注意：run_until_complete 已经等待协程完成，所以这里只需要关闭循环
        try:
            # 先取消所有未完成的任务
            try:
                pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                for task in pending:
                    try:
                        task.cancel()
                    except Exception:
                        pass
            except (RuntimeError, AttributeError):
                # 循环可能已经关闭，忽略
                pass
            
            # 关闭事件循环
            try:
                if not loop.is_closed():
                    # 不等待任务完成，直接关闭
                    # 因为 run_until_complete 已经等待主协程完成
                    loop.close()
            except Exception:
                pass
        except Exception as e:
            logger.debug(f"Error during loop cleanup (may be expected): {e}")
        finally:
            # 清理数据库引擎
            if task_engine is not None:
                try:
                    # 如果循环还没有关闭，使用它来清理引擎
                    if not loop.is_closed():
                        loop.run_until_complete(task_engine.dispose())
                    else:
                        # 如果循环已关闭，创建一个临时循环来清理
                        temp_loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(temp_loop)
                        try:
                            temp_loop.run_until_complete(task_engine.dispose())
                        finally:
                            temp_loop.close()
                            asyncio.set_event_loop(None)
                except Exception as e:
                    logger.debug(f"Error disposing task engine: {e}")
            
            # 清理事件循环
            try:
                asyncio.set_event_loop(None)
            except Exception:
                pass


async def run_script_generation_task(
    task_id: int,
    screenshot_ids: List[int],
    project_id: int,
    platform: str,
    generation_config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    本地运行脚本生成任务（不通过 Celery），用于API回退或测试。

    这里构造一个“假”的 celery_task 对象，只提供 request.id 和
    check_pause_or_cancel() 两个属性。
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

    这里不直接依赖 Celery，只接收一个"类 Celery 任务对象"，
    主要是为了复用 check_pause_or_cancel 能力，便于单元测试或本地调用。

    """
    logger.info("=== STARTING _generate_scripts_async for task %s ===", task_id)
    logger.info("Parameters: screenshot_ids=%s, project_id=%s, platform=%s", screenshot_ids, project_id, platform)

    Args:
        db_session_factory: Database session factory, if None use default AsyncSessionLocal
    """
    # 标准化平台字符串，便于分支逻辑使用
    platform_str = platform.lower() if isinstance(platform, str) else str(platform).lower()
    # 确保在正确的事件循环中执行
    # 获取当前事件循环，确保所有异步操作都在同一个循环中
    try:
        current_loop = asyncio.get_running_loop()
        logger.debug(f"Using event loop: {id(current_loop)}")
    except RuntimeError:
        logger.error("No running event loop found")
        return {"success": False, "error": "No event loop available"}
    
    # 使用传入的会话工厂，如果没有则使用默认的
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
            task.mark_as_running()
            task.celery_task_id = celery_task.request.id
            await db.commit()
            
            # 3. 获取截图数据
            from app.models.screenshot import Screenshot

            logger.info(
                "Task %s: Looking for %d screenshots with IDs: %s",
                task_id,
                len(screenshot_ids),
                screenshot_ids[:10] if len(screenshot_ids) > 10 else screenshot_ids
            )
            
            result = await db.execute(
                select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
            )
            screenshots = result.scalars().all()
            
            if not screenshots:
                error_msg = (
                    f"No screenshots found for IDs: {screenshot_ids[:10]}{'...' if len(screenshot_ids) > 10 else ''}. "
                    f"Please ensure screenshots exist and are associated with project {project_id}."
                )
                logger.error(
                    "Task %s: %s (Total screenshot IDs requested: %d)",
                    task_id,
                    error_msg,
                    len(screenshot_ids)
                )
                task.mark_as_failed(error_msg)
                if task.generation_log:
                    task.generation_log += f"\n[ERROR] {datetime.now().isoformat()}: {error_msg}"
                else:
                    task.generation_log = f"[ERROR] {datetime.now().isoformat()}: {error_msg}"
                await db.commit()
                
                # 同步 TestTask 状态
                test_task_id = None
                if isinstance(task.generation_config, dict):
                    test_task_id = task.generation_config.get("test_task_id")
                if test_task_id:
                    result_tt = await db.execute(
                        select(TestTask).where(TestTask.id == int(test_task_id))
                    )
                    test_task = result_tt.scalar_one_or_none()
                    if test_task:
                        test_task.status = TaskStatus.FAILED
                        test_task.error_message = error_msg
                        test_task.completed_at = datetime.utcnow()
                        await db.commit()
                        logger.info(
                            "TestTask %s marked as failed due to missing screenshots",
                            test_task_id
                        )
                
                return {"success": False, "error": error_msg}
            
            # 4. 准备截图路径列表
            logger.info("Preparing screenshots for task %s ...", task_id)
            celery_task.check_pause_or_cancel()

            screenshot_paths = []
            screenshot_data = []
            invalid_screenshots = []
            for s in screenshots:
                # 优先使用 minio_path，如果没有则使用 file_path
                screenshot_path = s.minio_path or s.file_path
                if screenshot_path:
                    screenshot_paths.append(screenshot_path)
                    screenshot_data.append({
                        "id": s.id,
                        "file_path": s.file_path,
                        "minio_path": s.minio_path,
                        "page_title": s.page_title,
                        "page_url": s.page_url,
                        "platform": s.platform
                    })
                else:
                    invalid_screenshots.append({
                        "id": s.id,
                        "file_path": s.file_path,
                        "minio_path": s.minio_path
                    })
            
            if not screenshot_paths:
                error_msg = (
                    f"No valid screenshot paths found. "
                    f"Found {len(screenshots)} screenshots but none have valid file_path or minio_path. "
                    f"Invalid screenshots (first 5): {invalid_screenshots[:5]}"
                )
                logger.error(
                    "Task %s: %s (Total screenshots checked: %d, Invalid: %d)",
                    task_id,
                    error_msg,
                    len(screenshots),
                    len(invalid_screenshots)
                )
                task.mark_as_failed(error_msg)
                if task.generation_log:
                    task.generation_log += f"\n[ERROR] {datetime.now().isoformat()}: {error_msg}"
                else:
                    task.generation_log = f"[ERROR] {datetime.now().isoformat()}: {error_msg}"
                await db.commit()
                
                # 同步 TestTask 状态
                test_task_id = None
                if isinstance(task.generation_config, dict):
                    test_task_id = task.generation_config.get("test_task_id")
                if test_task_id:
                    result_tt = await db.execute(
                        select(TestTask).where(TestTask.id == int(test_task_id))
                    )
                    test_task = result_tt.scalar_one_or_none()
                    if test_task:
                        test_task.status = TaskStatus.FAILED
                        test_task.error_message = error_msg
                        test_task.completed_at = datetime.utcnow()
                        await db.commit()
                        logger.info(
                            "TestTask %s marked as failed due to invalid screenshot paths",
                            test_task_id
                        )
                
                return {"success": False, "error": error_msg}
            
            logger.info(
                "Task %s: Found %d valid screenshots out of %d total",
                task_id,
                len(screenshot_paths),
                len(screenshots)
            )
            
            # 5. 从Redis和Neo4j获取界面信息和关系信息（只读取已有的分析结果，不阻塞等待）
            logger.info("Fetching UI info from Redis and Neo4j for task %s ...", task_id)

            # 从 generation_config 中获取配置
            vision_model = (generation_config or {}).get("vision_model", settings.VISION_MODEL)
            use_midscene = (generation_config or {}).get("use_midscene", True)
            use_cache = (generation_config or {}).get("use_cache", True)
            batch_size = (generation_config or {}).get("batch_size", 5)  # 默认每批5张截图

            # 更新进度：开始获取数据
            task.current_scenario = "正在从Redis/Neo4j获取界面信息..."
            task.progress_percentage = 5.0
            await db.commit()

            # 通过截图ID从Redis和Neo4j获取数据
            # 重要：只读取已有的分析结果，不进行新的分析
            # 如果截图尚未分析完成，使用截图的基本信息生成脚本
            from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service

            ui_info_result = None
            try:
                # 设置5秒超时，快速读取缓存
                ui_info_result = await asyncio.wait_for(
                    enhanced_ui_analysis_service.get_ui_info_by_screenshot_ids(
                        screenshot_ids=[s.id for s in screenshots]
                    ),
                    timeout=5.0
                )
            except asyncio.TimeoutError:
                logger.warning(
                    f"Cache read timeout for task {task_id}, "
                    f"will use screenshot metadata directly"
                )
            except Exception as e:
                logger.warning(
                    f"Cache read failed for task {task_id}: {e}, "
                    f"will use screenshot metadata directly"
                )

            # 获取已分析的截图信息
            ui_info_list = ui_info_result.get("ui_info_list", []) if ui_info_result else []
            analyzed_screenshots = {}  # screenshot_id -> ui_info
            for info in ui_info_list:
                if info.get("ui_info") or info.get("relationship_info"):
                    analyzed_screenshots[info.get("screenshot_id")] = info

            analyzed_count = len(analyzed_screenshots)
            total_count = len(screenshots)
            logger.info(
                f"Task {task_id}: Found {analyzed_count}/{total_count} pre-analyzed screenshots in cache"
            )

            # 6. 构建场景列表（使用简单的分组策略，不进行复杂的相似度分析）
            # 直接使用每个截图作为一个场景，避免场景分析阶段的耗时
            logger.info(
                f"Task {task_id}: Building scenarios using simple per-screenshot grouping "
                f"(skipping complex scenario analysis to avoid timeout)"
            )

            scenarios = []
            for idx, s in enumerate(screenshot_data):
                screenshot_id = s.get("id")
                screenshot_name = (
                    (s.get("page_title") or "").strip()
                    or (Path(s.get("file_path") or "").stem if s.get("file_path") else "")
                    or (Path(s.get("minio_path") or "").stem if s.get("minio_path") else "")
                    or f"截图 {screenshot_id or idx + 1}"
                )
                # 如果有预分析结果，使用它来丰富场景信息
                ui_info = analyzed_screenshots.get(screenshot_id, {}).get("ui_info", {})

                # 从预分析结果中获取页面标题和OCR文本
                page_title = s.get("page_title") or ""
                if not page_title and ui_info:
                    # 尝试从vision_result中获取
                    vision_result = ui_info.get("vision_result", {})
                    layout = vision_result.get("layout_structure", {})
                    page_title = layout.get("page_type", "") or layout.get("description", "")

                scenario_name = page_title or screenshot_name or f"场景 {idx + 1}"

                # 构建场景描述
                description = f"基于截图 {screenshot_name} 的测试场景"
                if ui_info:
                    # 使用预分析的OCR文本丰富描述
                    ocr_result = ui_info.get("ocr_result", {})
                    ocr_text = ocr_result.get("full_text", "")[:100] if ocr_result else ""
                    if ocr_text:
                        description = f"{description}。界面文本摘要: {ocr_text}"

                scenarios.append({
                    "scenario_name": scenario_name,
                    "description": description,
                    "screenshots": [s],
                    "screenshot_ids": [screenshot_id] if screenshot_id else [],
                    "ui_info": ui_info,  # 附加预分析结果
                    "has_analysis": bool(ui_info),  # 标记是否有预分析结果
                })

            # 对场景名称进行增强（使用 scenario_analyzer 的命名逻辑）
            # 对所有场景做一次名称/描述增强，避免出现难以分辨的"场景 1 / 场景 2"
            enriched_scenarios = []
            for idx, scenario in enumerate(scenarios, 1):
                scenario = dict(scenario) if not isinstance(scenario, dict) else scenario
                scenario_name = (scenario.get("scenario_name") or "").strip()
                scenario_desc = (scenario.get("description") or "").strip()
                screenshots_in_scenario = scenario.get("screenshots", []) or []

                # 尝试从截图的 page_title 中提取更有意义的名称
                titles = [
                    s.get("page_title")
                    for s in screenshots_in_scenario
                    if s.get("page_title")
                ]
                # 回退使用截图名
                if not titles and screenshots_in_scenario:
                    for shot in screenshots_in_scenario:
                        name = (
                            (shot.get("page_title") or "").strip()
                            or (Path(shot.get("file_path") or "").stem if shot.get("file_path") else "")
                            or (Path(shot.get("minio_path") or "").stem if shot.get("minio_path") else "")
                        )
                        if name:
                            titles.append(name)
                best_title = titles[0] if titles else ""
                    
                    # 如果场景名为空、或类似“场景 X / 未知场景 / 相似界面”，优先用页面标题；
                    # 对于 iOS，可以使用 OCR/布局信息自动生成更友好的“计划页面-xxx / 个人中心-xxx”风格名称
                    if (
                        not scenario_name
                        or scenario_name.startswith("场景 ")
                        or scenario_name in ("未知场景", "相似界面")
                    ):
                        if platform_str == "ios":
                            # 优先从 UI 分析结果中获取 OCR/布局信息，生成业务化名称
                            first_sid = None
                            if screenshots_in_scenario:
                                first_sid = screenshots_in_scenario[0].get("id")
                            ocr_text = ""
                            layout = {}
                            if ui_info_list:
                                # ui_info_list 结构：[{screenshot_id, ui_info, relationship_info}, ...]
                                for ui_item in ui_info_list:
                                    if ui_item.get("screenshot_id") == first_sid:
                                        ui_info = ui_item.get("ui_info") or {}
                                        ocr = (ui_info.get("ocr_result") or {})
                                        ocr_text = ocr.get("full_text", "") or ""
                                        vision = (ui_info.get("vision_result") or {})
                                        layout = vision.get("layout_structure") or {}
                                        break
                            scenario_name = scenario_analyzer.generate_screen_title(
                                page_title=best_title,
                                ocr_text=ocr_text,
                                layout=layout,
                                default_prefix=None,
                                screenshot_id=first_sid,
                            )
                        else:
                            if best_title:
                                scenario_name = best_title
                            elif screenshots_in_scenario:
                                first_sid = screenshots_in_scenario[0].get("id")
                                if first_sid:
                                    scenario_name = f"截图 {first_sid}"
                                else:
                                    scenario_name = scenario_name or f"未命名场景 {idx}"
                    
                    # 如果没有自定义描述，则基于页面标题 / 截图ID生成一句更友好的描述
                    if not scenario_desc:
                        if best_title:
                            scenario_desc = f"基于页面「{best_title}」生成的测试用例组"
                        elif screenshots_in_scenario:
                            ids = [s.get("id") for s in screenshots_in_scenario if s.get("id")]
                            # 用截图名称作为描述，便于前端显示
                            names = []
                            for shot in screenshots_in_scenario:
                                name = (
                                    (shot.get("page_title") or "").strip()
                                    or (Path(shot.get("file_path") or "").stem if shot.get("file_path") else "")
                                    or (Path(shot.get("minio_path") or "").stem if shot.get("minio_path") else "")
                                )
                                if name:
                                    names.append(name)
                            if ids:
                                if len(ids) == 1:
                                    scenario_desc = f"基于截图 {names[0] if names else ids[0]} 生成的测试用例组"
                                else:
                                    scenario_desc = (
                                        f"基于截图 {names[0] if names else ids[0]} 等 "
                                        f"{len(ids)} 张截图生成的测试用例组"
                                    )
                        if not scenario_desc:
                            scenario_desc = f"基于场景 {scenario_name} 生成的测试用例组"
                    
                    scenario["scenario_name"] = scenario_name
                    scenario["description"] = scenario_desc
                    enriched_scenarios.append(scenario)
                
                task.scenarios = enriched_scenarios
                task.total_scenarios = len(enriched_scenarios)
                task.progress_percentage = 10.0
                await db.commit()
                
                logger.info("Identified %s scenarios for task %s", len(enriched_scenarios), task_id)
            else:
                # 使用缓存数据，构建场景信息
                logger.info("Using cached UI info from Redis/Neo4j for task %s", task_id)
                scenarios = []
                for idx, ui_info in enumerate(ui_info_list):
                    screenshot_id = ui_info.get("screenshot_id")
                    ui_data = ui_info.get("ui_info", {})
                    
                    # 找到对应的截图数据
                    screenshot = next((s for s in screenshots if s.id == screenshot_id), None)
                    if screenshot:
                        scenario = {
                            "scenario_name": ui_data.get("page_title", f"场景 {idx + 1}") if ui_data else f"场景 {idx + 1}",
                            "description": "",
                            "screenshot_ids": [screenshot_id],
                            # 补充 screenshots 列表，便于场景级脚本生成器直接使用截图路径
                            "screenshots": [{
                                "id": screenshot.id,
                                "file_path": screenshot.file_path,
                                "minio_path": screenshot.minio_path,
                                "page_title": screenshot.page_title,
                                "page_url": screenshot.page_url,
                                "platform": screenshot.platform,
                            }],
                            "ui_info": ui_data,
                            "relationship_info": ui_info.get("relationship_info")
                        }
                        scenarios.append(scenario)
                
                task.scenarios = scenarios
                task.total_scenarios = len(scenarios)
                task.progress_percentage = 10.0
                await db.commit()
                
                logger.info("Using %s cached scenarios for task %s", len(scenarios), task_id)
            
            # 6. 生成测试脚本：支持按场景分组或按截图生成
            # iOS 默认使用按截图生成模式，避免额外的场景级分析损耗
            default_generation_mode = "screenshot" if platform_str == "ios" else "scenario"
            generation_mode = (generation_config or {}).get("generation_mode", default_generation_mode)
            generated_test_case_ids = []
            
            # 脚本生成占90%
            base_progress = 10.0
            
            if generation_mode == "scenario":
                # === 场景级脚本生成（推荐）：每个场景生成一个可独立执行的 Pytest + Allure + Midscene 脚本 ===
                scenario_count = len(scenarios)
                progress_per_scenario = 90.0 / scenario_count if scenario_count else 0

                logger.info(
                    "Task %s: Using scenario-based script generation for %s scenarios (base_progress=%.1f%%, progress_per_scenario=%.2f%%)",
                    task_id,
                    scenario_count,
                    base_progress,
                    progress_per_scenario,
                )

                # 边界情况处理：如果没有场景，直接返回空结果
                logger.info(
                    "Task %s: Checking scenario_count - value=%d, scenarios_length=%d",
                    task_id,
                    scenario_count,
                    len(scenarios)
                )

                if scenario_count == 0:
                    logger.warning("Task %s: No scenarios found for script generation (scenario_count=0)", task_id)
                    results = []  # 确保results变量已定义
                else:
                    logger.info(
                        "Task %s: Proceeding with scenario-based script generation (scenario_count=%d)",
                        task_id,
                        scenario_count
                    )
                    # 详细的配置信息日志
                    generation_config_info = generation_config or {}
                    max_concurrent = generation_config_info.get("max_concurrent", 8)
                    max_concurrent = min(max(1, max_concurrent), 15)
                    batch_commit_size = generation_config_info.get("batch_commit_size", 3)

                    # 初始化results变量以避免作用域问题
                    results = []

                    logger.info(
                        "Task %s: Generation config - max_concurrent=%d, batch_commit_size=%d, project_id=%d, platform=%s",
                        task_id,
                        max_concurrent,
                        batch_commit_size,
                        project_id,
                        platform,
                    )

                    semaphore = asyncio.Semaphore(max_concurrent)
                    completed_count = 0
                    completed_lock = asyncio.Lock()

                    async def generate_scenario_script(scenario, idx):
                        """Generate script for single scenario (parallel processing)"""
                        nonlocal completed_count

                        async with semaphore:
                            celery_task.check_pause_or_cancel()

                            scenario_name = scenario.get("scenario_name") or f"场景 {idx}"
                            scenario_desc = scenario.get("description", "")
                            scenario_screenshots = scenario.get("screenshots", []) or []

                            # 构造传给 EnhancedScriptGenerator 的场景结构
                            scenario_for_generator = {
                                "scenario_name": scenario_name,
                                "description": scenario_desc,
                                "screenshots": [],
                            }
                            for s in scenario_screenshots:
                                spath = s.get("file_path") or s.get("minio_path")
                                logger.info(
                                    "Processing screenshot for scenario %s: file_path=%s, minio_path=%s, selected_path=%s",
                                    scenario_name,
                                    s.get("file_path"),
                                    s.get("minio_path"),
                                    spath
                                )
                                if not spath:
                                    logger.warning(
                                        "Screenshot has no valid path for scenario %s: %s",
                                        scenario_name,
                                        s
                                    )
                                    continue
                                scenario_for_generator["screenshots"].append(
                                    {
                                        "screenshot_path": spath,
                                        "page_title": s.get("page_title") or scenario_name,
                                        "page_url": s.get("page_url", ""),
                                    }
                                )

                        logger.info(
                            "Scenario %s has %d valid screenshots after processing",
                            scenario_name,
                            len(scenario_for_generator["screenshots"])
                        )

                        if not scenario_for_generator["screenshots"]:
                            logger.warning(
                                "Scenario %s has no valid screenshot paths, skipping script generation",
                                scenario_name,
                            )
                            return None
                        
                        logger.info(
                            "Generating scenario-based script for scenario %s/%s: %s (task=%s)",
                            idx,
                            scenario_count,
                            scenario_name,
                            task_id,
                        )
                        
                        fallback_note = ""
                        max_retries = 3
                        script_content = None

                        for retry in range(max_retries):
                            try:
                                logger.info(
                                    "Generating scenario-based script for scenario %s/%s: %s (attempt %d/%d, task=%s)",
                                    idx,
                                    scenario_count,
                                    scenario_name,
                                    retry + 1,
                                    max_retries,
                                    task_id,
                                )

                                logger.info(
                                    "About to call enhanced_script_generator.generate_scenario_based_script for scenario %s with %d screenshots (platform=%s)",
                                    scenario_name,
                                    len(scenario_for_generator["screenshots"]),
                                    platform
                                )

                                # 使用场景化脚本生成器，生成 Pytest + Allure + Midscene 结构的脚本
                                script_content = await enhanced_script_generator.generate_scenario_based_script(
                                    scenarios=[scenario_for_generator],
                                    platform=platform,
                                    project_config=generation_config,
                                )

                                logger.info(
                                    "enhanced_script_generator returned for scenario %s: script_length=%d, script_is_none=%s",
                                    scenario_name,
                                    len(script_content) if script_content else 0,
                                    script_content is None
                                )

                                if script_content and script_content.strip():
                                    # 验证脚本语法
                                    try:
                                        compile(script_content, '<script>', 'exec')
                                        logger.info(
                                            "Successfully generated and validated script for scenario %s (task=%s) on attempt %d",
                                            scenario_name,
                                            task_id,
                                            retry + 1
                                        )
                                        break
                                    except SyntaxError as e:
                                        logger.warning(
                                            "Generated script has syntax error for scenario %s (attempt %d): %s",
                                            scenario_name,
                                            retry + 1,
                                            str(e)
                                        )
                                        script_content = None
                                        if retry == max_retries - 1:
                                            fallback_note = f"Script syntax validation failed after {max_retries} attempts: {e}"
                                        continue
                                else:
                                    logger.warning(
                                        "Empty script generated for scenario %s (attempt %d/%d, task=%s)",
                                        scenario_name,
                                        retry + 1,
                                        max_retries,
                                        task_id,
                                    )
                                    script_content = None

                            except Exception as e:
                                logger.error(
                                    "Error generating scenario-based script for %s (attempt %d/%d, task=%s): %s",
                                    scenario_name,
                                    retry + 1,
                                    max_retries,
                                    task_id,
                                    e,
                                    exc_info=True
                                )

                                if retry == max_retries - 1:
                                    fallback_note = f"LLM generation error after {max_retries} attempts: {e}"
                                else:
                                    # 等待一段时间后重试
                                    import asyncio
                                    await asyncio.sleep(2 * (retry + 1))  # 递增等待时间
                                    continue

                        if not script_content:
                            logger.error(
                                "Failed to generate script for scenario %s after all retries: %s (task=%s)",
                                scenario_name,
                                fallback_note,
                                task_id,
                            )
                            script_content = None
                        
                        # 如果主模型失败，使用本地兜底模板生成最小脚本，避免任务直接失败
                        if not script_content:
                            logger.warning(
                                "Using local fallback script for scenario %s (task=%s): %s",
                                scenario_name,
                                task_id,
                                fallback_note or "unknown reason",
                            )
                            script_content = _build_fallback_script(
                                scenario_name,
                                scenario_for_generator["screenshots"],
                                platform,
                            )
                            log_line = (
                                f"[WARN] {datetime.now().isoformat()}: "
                                f"{fallback_note or 'LLM generation returned empty result'}，已使用兜底模板生成脚本。"
                            )
                            if task.generation_log:
                                task.generation_log += f"\n{log_line}"
                            else:
                                task.generation_log = log_line
                        
                        if not script_content:
                            logger.warning(
                                "No script content generated for scenario %s, skipping test case creation",
                                scenario_name
                            )
                            return None

                        try:
                            platform_enum = PlatformEnum(platform.lower())
                        except Exception:
                            platform_enum = platform

                        # 准备测试用例数据，但不立即创建
                        test_case_data = {
                            "project_id": project_id,
                            "name": scenario_name,
                            "description": scenario_desc or f"基于场景 {scenario_name} 生成的测试用例组",
                            "test_steps": [],  # 默认空数组
                            "expected_result": None,
                            "priority": "medium",
                            "tags": [],
                            "test_type": "ai_generated",
                            "platform": platform_enum,
                            "script_content": script_content,
                            "status": TestCaseStatus.DRAFT,
                            "script_generation_task_id": task_id,
                        }

                        async with completed_lock:
                            completed_count += 1
                            current_progress = base_progress + completed_count * progress_per_scenario
                            task.progress_percentage = min(current_progress, 100.0)
                            task.current_scenario = f"{scenario_name} ({completed_count}/{scenario_count})"
                            task.completed_scenarios = completed_count

                            logger.info(
                                "Task %s: Progress updated to %.1f%% (%d/%d scenarios completed, current: %s)",
                                task_id,
                                task.progress_percentage,
                                completed_count,
                                scenario_count,
                                scenario_name
                            )

                        # 返回测试用例数据而不是创建数据库记录
                        return test_case_data

                    # 并行处理所有场景
                    logger.info(
                        "Task %s: Setting up parallel processing for %d scenarios",
                        task_id,
                        len(scenarios)
                    )

                    tasks = [
                        generate_scenario_script(scenario, idx)
                        for idx, scenario in enumerate(scenarios, 1)
                    ]

                    logger.info(
                        "Task %s: Created %d parallel tasks, about to call asyncio.gather",
                        task_id,
                        len(tasks)
                    )

                    results = await asyncio.gather(*tasks, return_exceptions=True)

                    logger.info(
                        "Task %s: asyncio.gather completed, got %d results",
                        task_id,
                        len(results)
                    )

                    for result in results:
                        if isinstance(result, Exception):
                            logger.error(
                                "Exception in parallel scenario-based script generation: %s",
                                result,
                            )
                        elif result is not None:
                            generated_test_case_ids.append(result)

                    # 处理并发执行结果，批量创建测试用例
                    # 确保results变量存在
                    if 'results' not in locals():
                        results = []

                    logger.info(
                        "Task %s: Processing %s generation results, creating test cases in database",
                        task_id,
                        len([r for r in results if r is not None and not isinstance(r, Exception)])
                    )

                    batch_size = min(5, max(1, len(results) // 4))  # 动态批量大小
                    created_test_cases = []

                    for i, result in enumerate(results):
                        if isinstance(result, Exception):
                            logger.error(
                                "Exception in parallel scenario-based script generation: %s",
                                result,
                                exc_info=True
                            )
                        elif result is not None and isinstance(result, dict):
                            # 批量创建测试用例
                            try:
                                test_case = TestCase(**result)
                                db.add(test_case)
                                created_test_cases.append(test_case)

                                # 批量提交
                                if len(created_test_cases) >= batch_size:
                                    batch_num = (i // batch_size) + 1 if 'i' in locals() else 1
                                    logger.info(
                                        "Task %s: Batch creating %s test cases (batch %d)",
                                        task_id,
                                        len(created_test_cases),
                                        batch_num
                                    )
                                    await db.commit()

                                    # 记录创建的测试用例ID
                                    for tc in created_test_cases:
                                        generated_test_case_ids.append(tc.id)

                                    created_test_cases.clear()

                            except Exception as e:
                                logger.error(
                                    "Task %s: Failed to create test case for data %s: %s",
                                    task_id,
                                    result.get('name', 'unknown'),
                                    e,
                                    exc_info=True
                                )
                                # 尝试回滚以避免部分提交
                                await db.rollback()

            # 提交剩余的测试用例
            if 'created_test_cases' not in locals():
                created_test_cases = []
            if created_test_cases:
                try:
                    logger.info(
                        "Task %s: Final batch creating %s remaining test cases",
                        task_id,
                        len(created_test_cases)
                    )
                    await db.commit()

                    # 记录创建的测试用例ID
                    for tc in created_test_cases:
                        generated_test_case_ids.append(tc.id)

                except Exception as e:
                    logger.error(
                        "Task %s: Failed to commit final batch of test cases: %s",
                        task_id,
                        e,
                        exc_info=True
                    )
                    await db.rollback()

            logger.info(
                "Task %s: Completed scenario-based script generation. Generated %s/%s grouped test cases",
                task_id,
                len(generated_test_case_ids),
                len(scenarios),
            )

            # 如果按场景生成模式下一个脚本都没有生成，视为失败场景，
            # 否则前端会看到 completed 但没有任何用例，排查困难。
            if not generated_test_case_ids:
                msg = (
                    "Scenario-based script generation finished but no scripts were generated. "
                    "可能原因：所有场景的脚本生成都返回了空结果或发生异常，请检查 DeepSeek / 模型日志。"
                )
                logger.error("Task %s: %s", task_id, msg)
                # 抛出异常让外层捕获并标记 ScriptGenerationTask 失败
                raise RuntimeError(msg)

            else:
                logger.info(
                    "Task %s: Using SCREENSHOT-BASED generation mode (generation_mode=%s, platform=%s)",
                    task_id,
                    generation_mode,
                    platform_str
                )
                # 兼容模式：仍按"每个截图一个脚本"的方式生成
                # 收集所有需要生成测试用例的截图（每个截图一个用例）
                all_screenshots_to_process = []
                screenshot_to_scenario_map = {}  # 截图ID -> 场景信息

                for scenario in scenarios:
                    scenario_screenshots = scenario.get('screenshots', [])
                    for screenshot in scenario_screenshots:
                        screenshot_id = screenshot.get('id')
                        if screenshot_id:
                            all_screenshots_to_process.append({
                                'id': screenshot_id,
                                'screenshot_path': screenshot.get('file_path') or screenshot.get('minio_path'),
                                'page_title': screenshot.get('page_title') or f"截图 {screenshot_id}",
                                'page_url': screenshot.get('page_url', ''),
                                'scenario_name': scenario.get('scenario_name', ''),
                                'scenario_description': scenario.get('description', ''),
                                'platform': platform_str,
                                'scenario_id': scenario.get('scenario_id')  # 添加场景ID用于UI分析查询
                            })
                            screenshot_to_scenario_map[screenshot_id] = {
                                'scenario_name': scenario.get('scenario_name', ''),
                                'description': scenario.get('description', ''),
                                'screenshots': scenario_screenshots
                            }

                logger.info(
                    "Task %s: Processing %s screenshots for script generation (screenshot mode)",
                    task_id,
                    len(all_screenshots_to_process)
                )

                if not all_screenshots_to_process:
                    logger.warning("Task %s: No screenshots to process for script generation", task_id)
                    results = []  # 确保results变量已定义
                else:
                    # 定义函数，确保在调用之前定义
                    async def generate_single_script(screenshot_info, idx):
                        """Generate script for single screenshot (parallel processing)"""
                        nonlocal completed_count, pending_test_cases
                        async with semaphore:  # Control concurrency
                            celery_task.check_pause_or_cancel()

                            screenshot_id = screenshot_info.get('id')
                            screenshot_path = screenshot_info.get('file_path') or screenshot_info.get('minio_path')

                            # 获取该截图所属的场景信息
                            scenario = screenshot_to_scenario_map.get(screenshot_id)

                            # 生成测试用例名称
                            base_name = _screenshot_display_name(screenshot_info)
                            if scenario:
                                scenario_name = scenario.get('scenario_name', '')
                                # 如果场景中有多个截图，为每个截图生成带序号的名字
                                scenario_screenshots = scenario.get('screenshots', [])
                                if len(scenario_screenshots) > 1:
                                    screenshot_index = next(
                                        (i for i, s in enumerate(scenario_screenshots) if s.get('id') == screenshot_id),
                                        -1
                                    )
                                    if screenshot_index >= 0:
                                        test_case_name = f"{base_name}-{screenshot_index + 1}"
                                    else:
                                        test_case_name = base_name
                                else:
                                    test_case_name = base_name
                            else:
                                # 如果没有场景信息，根据截图信息生成名称：
                                # 1) 优先使用截图的 page_title 或文件名，便于前端直接看到业务含义；
                                # 2) 如果没有标题，再退回到根据文件名/ID生成。
                                page_title = (screenshot_info.get('page_title') or '').strip()

                                if platform_str == "ios":
                                    # 对 iOS 用例名统一走自动命名逻辑，生成"计划页面-xxx / 个人中心-xxx"风格名称
                                    ocr_text = ""
                                    layout = {}
                                    if ui_info_result:
                                        ui_info_list_tmp = ui_info_result.get("ui_info_list", [])
                                    else:
                                        ui_info_list_tmp = []
                                    if ui_info_list_tmp:
                                        for ui_item in ui_info_list_tmp:
                                            if ui_item.get("screenshot_id") == screenshot_id:
                                                ui_info = ui_item.get("ui_info") or {}
                                                ocr = (ui_info.get("ocr_result") or {})
                                                ocr_text = ocr.get("full_text", "") or ""
                                                vision = (ui_info.get("vision_result") or {})
                                                layout = vision.get("layout_structure") or {}
                                                break

                                    test_case_name = scenario_analyzer.generate_screen_title(
                                        page_title=page_title,
                                        ocr_text=ocr_text,
                                        layout=layout,
                                        default_prefix=None,
                                        screenshot_id=screenshot_id,
                                    )
                                else:
                                    if page_title:
                                        # 非 iOS 平台：直接使用完整标题
                                        test_case_name = page_title
                                    else:
                                        file_path = screenshot_info.get('file_path') or screenshot_info.get('minio_path', '')
                                        if file_path:
                                            from pathlib import Path
                                            filename = Path(file_path).stem
                                            base_name = scenario_analyzer._extract_base_name_from_filename(filename)
                                            test_case_name = base_name if base_name else f"场景 {screenshot_id}"
                                        else:
                                            test_case_name = base_name if base_name else f"场景 {screenshot_id}"

                            logger.info(
                                "Generating script for screenshot %s/%s: %s (task=%s)",
                                idx,
                                len(all_screenshots_to_process),
                                test_case_name,
                                task_id,
                            )

                            try:
                                # 获取该截图相关的UI信息
                                screenshot_ui_info = None
                                screenshot_relationship_info = None

                                # 从之前获取的UI信息列表中查找
                                if ui_info_result:
                                    ui_info_list = ui_info_result.get("ui_info_list", [])
                                else:
                                    ui_info_list = []

                                if ui_info_list:
                                    for ui_info in ui_info_list:
                                        if ui_info.get("screenshot_id") == screenshot_id:
                                            screenshot_ui_info = ui_info.get("ui_info")
                                            screenshot_relationship_info = ui_info.get("relationship_info")
                                            break

                                # 调用AI增强的脚本生成服务
                                script_result = enhanced_script_generator.enhanced_script_generation(
                                    task=task,
                                    db=db,
                                    screenshot_info=screenshot_info,
                                    screenshot_ui_info=screenshot_ui_info,
                                    screenshot_relationship_info=screenshot_relationship_info,
                                    test_case_name=test_case_name,
                                    scenario=scenario,
                                    platform_str=platform_str,
                                    generation_config=generation_config,
                                    test_case_analysis_mode=test_case_analysis_mode
                                )

                                if script_result and isinstance(script_result, dict):
                                    # 处理生成的测试用例
                                    generated_test_case = script_result.get("test_case")
                                    if generated_test_case:
                                        logger.info(
                                            "Task %s: Generated test case %s for screenshot %s (attempt %d/%d, task=%s)",
                                            task_id,
                                            generated_test_case.get("name", "unknown"),
                                            screenshot_id,
                                            script_result.get("attempt_count", 0),
                                            script_result.get("max_attempts", 1),
                                            task_id,
                                        )

                                        # 检查生成的测试用例是否有效
                                        test_case_code = generated_test_case.get("code", "").strip()
                                        if test_case_code and test_case_code not in ["Error generating script", "Error generating test case", "Script generation failed", ""]:
                                            created_test_cases.append(generated_test_case)
                                            pending_test_cases.append(generated_test_case)
                                            logger.debug(f"Task {task_id}: Added test case to pending list: {generated_test_case.get('name', 'unknown')}")

                                            # 批量提交测试用例（每生成一个就提交，避免丢失）
                                            if len(pending_test_cases) >= batch_commit_size:
                                                try:
                                                    await db.add_all(pending_test_cases)
                                                    await db.commit()
                                                    logger.debug(f"Task {task_id}: Batch committed {len(pending_test_cases)} test cases")
                                                    pending_test_cases.clear()
                                                except Exception as batch_err:
                                                    logger.error(f"Task {task_id}: Failed to batch commit test cases: {batch_err}")
                                                    await db.rollback()
                                        else:
                                            logger.warning(
                                                f"Task {task_id}: Invalid or empty script generated for screenshot {screenshot_id}"
                                            )
                                    else:
                                        logger.warning(
                                            f"Task {task_id}: No test case generated for screenshot {screenshot_id}"
                                        )
                                else:
                                    logger.error(
                                        f"Task {task_id}: Script generation failed or returned invalid result for screenshot {screenshot_id}"
                                    )

                            except Exception as e:
                                error_msg = f"Failed to generate script for screenshot {screenshot_id}: {str(e)}"
                                logger.error(f"Task {task_id}: {error_msg}")
                                # 继续处理其他截图，不让单个失败影响整体任务

                            finally:
                                # 无论成功与否，都更新进度
                                completed_count += 1
                                progress = base_progress + (completed_count / len(all_screenshots_to_process)) * progress_per_screenshot

                                # 更新任务进度
                                task.mark_as_progress(float(progress))
                                if task.progress_percentage != float(progress):
                                    await db.commit()

                                # 定期检查暂停或取消
                                if (completed_count % check_interval == 0 or
                                    completed_count == len(all_screenshots_to_process)):
                                    celery_task.check_pause_or_cancel()
                                    if check_interval:
                                        progress = base_progress + (completed_count / len(all_screenshots_to_process)) * progress_per_screenshot
                                        task.mark_as_progress(float(progress))
                                        if task.progress_percentage != float(progress):
                                            await db.commit()

                    # 并行处理所有截图
                    tasks = [
                        generate_single_script(screenshot_info, idx)
                        for idx, screenshot_info in enumerate(all_screenshots_to_process, 1)
                    ]

                    # 等待所有任务完成
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # 脚本生成占90%
                base_progress = 10.0
                progress_per_screenshot = 90.0 / len(all_screenshots_to_process) if all_screenshots_to_process else 0
                
                # 获取并发配置（默认8个并发，最多15个，提高性能）
                max_concurrent = (generation_config or {}).get("max_concurrent", 8)
                max_concurrent = min(max(1, max_concurrent), 15)  # 限制在1-15之间，提高并发数
                
                logger.info(
                    f"Task {task_id}: Processing {len(all_screenshots_to_process)} screenshots with {max_concurrent} concurrent workers (legacy per-screenshot mode)"
                )
                
                # 使用信号量控制并发数
                semaphore = asyncio.Semaphore(max_concurrent)
                completed_count = 0
                completed_lock = asyncio.Lock()
                
                # 批量提交配置：每生成N个测试用例后批量提交一次，减少数据库操作
                batch_commit_size = (generation_config or {}).get("batch_commit_size", 5)
                pending_test_cases = []  # Test cases pending commit

                def _screenshot_display_name(info: Dict[str, Any]) -> str:
                    """Use screenshot page_title first, otherwise filename/ID."""
                    name = (info.get("page_title") or "").strip()
                    if not name:
                        fp = info.get("file_path") or info.get("minio_path") or ""
                        if fp:
                            name = Path(fp).stem
                    if not name and info.get("id"):
                        name = f"Screenshot{info.get('id')}"
                    return name or "Unnamed Screenshot"
                
                async def generate_single_script(screenshot_info, idx):
                    """Generate script for single screenshot (parallel processing)"""
                    nonlocal completed_count, pending_test_cases
                    async with semaphore:  # Control concurrency
                        celery_task.check_pause_or_cancel()
                        
                        screenshot_id = screenshot_info.get('id')
                        screenshot_path = screenshot_info.get('file_path') or screenshot_info.get('minio_path')
                        
                        # 获取该截图所属的场景信息
                        scenario = screenshot_to_scenario_map.get(screenshot_id)
                        
                        # 生成测试用例名称
                        base_name = _screenshot_display_name(screenshot_info)
                        if scenario:
                            scenario_name = scenario.get('scenario_name', '')
                            # 如果场景中有多个截图，为每个截图生成带序号的名字
                            scenario_screenshots = scenario.get('screenshots', [])
                            if len(scenario_screenshots) > 1:
                                screenshot_index = next(
                                    (i for i, s in enumerate(scenario_screenshots) if s.get('id') == screenshot_id),
                                    -1
                                )
                                if screenshot_index >= 0:
                                    test_case_name = f"{base_name}-{screenshot_index + 1}"
                                else:
                                    test_case_name = base_name
                            else:
                                test_case_name = base_name
                        else:
                            # 如果没有场景信息，根据截图信息生成名称：
                            # 1) 优先使用截图的 page_title 或文件名，便于前端直接看到业务含义；
                            # 2) 如果没有标题，再退回到根据文件名/ID生成。
                            page_title = (screenshot_info.get('page_title') or '').strip()

                            if platform_str == "ios":
                                # 对 iOS 用例名统一走自动命名逻辑，生成“计划页面-xxx / 个人中心-xxx”风格名称
                                ocr_text = ""
                                layout = {}
                                if ui_info_result:
                                    ui_info_list_tmp = ui_info_result.get("ui_info_list", [])
                                else:
                                    ui_info_list_tmp = []
                                if ui_info_list_tmp:
                                    for ui_item in ui_info_list_tmp:
                                        if ui_item.get("screenshot_id") == screenshot_id:
                                            ui_info = ui_item.get("ui_info") or {}
                                            ocr = (ui_info.get("ocr_result") or {})
                                            ocr_text = ocr.get("full_text", "") or ""
                                            vision = (ui_info.get("vision_result") or {})
                                            layout = vision.get("layout_structure") or {}
                                            break

                                test_case_name = scenario_analyzer.generate_screen_title(
                                    page_title=page_title,
                                    ocr_text=ocr_text,
                                    layout=layout,
                                    default_prefix=None,
                                    screenshot_id=screenshot_id,
                                )
                            else:
                                if page_title:
                                    # 非 iOS 平台：直接使用完整标题
                                    test_case_name = page_title
                                else:
                                    file_path = screenshot_info.get('file_path') or screenshot_info.get('minio_path', '')
                                    if file_path:
                                        from pathlib import Path
                                        filename = Path(file_path).stem
                                        base_name = scenario_analyzer._extract_base_name_from_filename(filename)
                                        test_case_name = base_name if base_name else f"场景 {screenshot_id}"
                                    else:
                                        test_case_name = base_name if base_name else f"场景 {screenshot_id}"
                        
                        logger.info(
                            "Generating script for screenshot %s/%s: %s (task=%s)",
                            idx,
                            len(all_screenshots_to_process),
                            test_case_name,
                            task_id,
                        )
                        
                        try:
                            # 获取该截图相关的UI信息
                            screenshot_ui_info = None
                            screenshot_relationship_info = None
                            
                            # 从之前获取的UI信息列表中查找
                            if ui_info_result:
                                ui_info_list = ui_info_result.get("ui_info_list", [])
                            else:
                                ui_info_list = []
                            
                            if ui_info_list:
                                for ui_info in ui_info_list:
                                    if ui_info.get("screenshot_id") == screenshot_id:
                                        screenshot_ui_info = ui_info.get("ui_info")
                                        screenshot_relationship_info = ui_info.get("relationship_info")
                                        break
                            
                            # 如果截图有UI信息，使用它
                            if screenshot_ui_info or screenshot_relationship_info:
                                # 获取截图名称（page_title）
                                screenshot_name = screenshot_info.get('page_title', '') or screenshot_ui_info.get('page_title', '') if screenshot_ui_info else ''
                                if not screenshot_name:
                                    screenshot_name = f"截图{screenshot_id}"
                                
                                # 确保UI信息中包含截图名称
                                if screenshot_ui_info:
                                    screenshot_ui_info['screenshot_name'] = screenshot_name
                                    screenshot_ui_info['page_title'] = screenshot_name
                                
                                # 构建分析结果，包含UI信息和截图名称
                                analysis_result = {
                                    "success": True,
                                    "ui_info_list": [{
                                        "screenshot_id": screenshot_id,
                                        "screenshot_name": screenshot_name,  # 添加截图名称
                                        "ui_info": screenshot_ui_info,
                                        "relationship_info": screenshot_relationship_info
                                    }]
                                }
                                
                                # 使用DeepSeek生成脚本
                                script = await enhanced_script_generator._generate_with_deepseek_from_analysis(
                                    analysis_result=analysis_result,
                                    platform=platform,
                                    project_config=generation_config,
                                    batch_size=1  # 单个截图
                                )
                                # 确保生成的脚本经过统一的增强流程（错误处理、Midscene注入、弹窗兜底等）
                                script = await enhanced_script_generator._enhance_script(script, platform)
                                
                                generation_result = {
                                    "success": True,
                                    "script": script
                                }
                            else:
                                # 如果没有UI信息，使用原有的增强分析流程
                                if screenshot_path:
                                    generation_result = await enhanced_script_generator.generate_with_enhanced_analysis(
                                        screenshot_paths=[screenshot_path],
                                        platform=platform,
                                        vision_model=vision_model,
                                        use_midscene=use_midscene,
                                        use_cache=use_cache,
                                        project_config=generation_config
                                    )
                                else:
                                    logger.warning(
                                        "No screenshot path for screenshot %s (task=%s)",
                                        screenshot_id,
                                        task_id
                                    )
                                    return None
                            
                            if not generation_result.get("success"):
                                logger.warning(
                                    "Failed to generate script for screenshot %s (task=%s): %s",
                                    screenshot_id,
                                    task_id,
                                    generation_result.get("error", "Unknown error")
                                )
                                return None
                            
                            script_content = generation_result.get("script")
                            if not script_content:
                                logger.warning(
                                    "No script content generated for screenshot %s (task=%s)",
                                    screenshot_id,
                                    task_id
                                )
                                return None
                            
                            
                            # 创建测试用例（需要在数据库会话中执行）
                            try:
                                platform_enum = PlatformEnum(platform.lower())
                            except Exception:
                                platform_enum = platform

                            test_case = TestCase(
                                project_id=project_id,
                                name=test_case_name,
                                description=scenario.get('description', '') if scenario else f"基于截图 {screenshot_id} 生成的测试用例",
                                test_type="ai_generated",
                                platform=platform_enum,
                                script_content=script_content,
                                status=TestCaseStatus.DRAFT,
                                script_generation_task_id=task_id,
                            )
                            
                            db.add(test_case)
                            await db.flush()
                            test_case_id = test_case.id
                            
                            # 添加到待提交列表
                            pending_test_cases.append(test_case_id)
                            
                            # 更新进度（需要加锁）
                            async with completed_lock:
                                completed_count += 1
                                current_progress = base_progress + (completed_count / len(all_screenshots_to_process)) * 90.0
                                task.progress_percentage = min(current_progress, 100.0)
                                task.current_scenario = f"{test_case_name} ({completed_count}/{len(all_screenshots_to_process)})"
                                task.completed_scenarios = completed_count

                                # 立即提交进度更新，确保进度能够及时反映到前端
                                await db.commit()
                                logger.info(
                                    "Task %s: Progress updated to %.1f%% (%d/%d screenshots completed, current: %s)",
                                    task_id,
                                    task.progress_percentage,
                                    completed_count,
                                    len(all_screenshots_to_process),
                                    test_case_name
                                )

                                # 批量提交test cases以减少数据库压力
                                if len(pending_test_cases) >= batch_commit_size:
                                    logger.debug(f"Batch committed {len(pending_test_cases)} test cases")
                                    pending_test_cases.clear()
                            
                            logger.info(
                                "Completed script generation for screenshot %s/%s: %s (task=%s)",
                                completed_count,
                                len(all_screenshots_to_process),
                                test_case_name,
                                task_id,
                            )
                            
                            return test_case_id
                        
                        except Exception as e:
                            logger.error(
                                "Error generating script for screenshot %s (task=%s): %s",
                                screenshot_id,
                                task_id,
                                e,
                            )
                            return None
                
                # 并行处理所有截图
                tasks = [
                    generate_single_script(screenshot_info, idx)
                    for idx, screenshot_info in enumerate(all_screenshots_to_process, 1)
                ]
                
                # 等待所有任务完成
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # 确保所有待提交的测试用例都被提交
                if pending_test_cases:
                    async with completed_lock:
                        await db.commit()
                        logger.debug(f"Final batch committed {len(pending_test_cases)} test cases")
                        pending_test_cases.clear()
                
                # 收集成功生成的测试用例ID
                # 确保results变量存在
                if 'results' not in locals():
                    results = []

                for result in results:
                    if isinstance(result, Exception):
                        logger.error(f"Exception in parallel script generation: {result}")
                    elif result is not None:
                        generated_test_case_ids.append(result)
                
                logger.info(
                    "Task %s: Completed parallel script generation. Generated %s/%s test cases",
                    task_id,
                    len(generated_test_case_ids),
                    len(all_screenshots_to_process)
                )

                # 如果一个脚本都没生成，视为失败，避免任务卡在10%
                if len(generated_test_case_ids) == 0 and len(all_screenshots_to_process) > 0:
                    msg = (
                        "Screenshot-based script generation finished but no scripts were generated. "
                        "可能原因：LLM 返回空脚本、截图路径缺失，或模型异常。"
                    )
                    logger.error("Task %s: %s", task_id, msg)
                    raise RuntimeError(msg)
            
            
            # 7. 存储任务执行结果和生成的脚本信息到Redis
            try:
                from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service
                await enhanced_ui_analysis_service.init_redis()
                
                if enhanced_ui_analysis_service.redis_client:
                    task_result_key = f"script_generation_task:{task_id}"
                    task_result_data = {
                        "task_id": task_id,
                        "status": task.status.value if hasattr(task.status, 'value') else str(task.status),
                        "progress_percentage": task.progress_percentage,
                        "total_scenarios": task.total_scenarios,
                        "completed_scenarios": task.completed_scenarios,
                        "generated_test_case_ids": generated_test_case_ids,
                        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
                        "created_at": task.created_at.isoformat() if task.created_at else None
                    }
                    
                    # 存储任务结果到Redis（30天过期）
                    await enhanced_ui_analysis_service.redis_client.setex(
                        task_result_key,
                        30 * 24 * 3600,
                        json.dumps(task_result_data, ensure_ascii=False)
                    )
                    
                    # 存储每个生成的测试用例脚本到Redis
                    for test_case_id in generated_test_case_ids:
                        result = await db.execute(
                            select(TestCase).where(TestCase.id == test_case_id)
                        )
                        test_case = result.scalar_one_or_none()
                        if test_case and test_case.script_content:
                            script_key = f"test_case_script:{test_case_id}"
                            script_data = {
                                "test_case_id": test_case_id,
                                "name": test_case.name,
                                "script_content": test_case.script_content,
                                "platform": test_case.platform.value if hasattr(test_case.platform, 'value') else str(test_case.platform),
                                "created_at": test_case.created_at.isoformat() if test_case.created_at else None
                            }
                            await enhanced_ui_analysis_service.redis_client.setex(
                                script_key,
                                30 * 24 * 3600,
                                json.dumps(script_data, ensure_ascii=False)
                            )
                    
                    logger.info(f"Stored task result and scripts to Redis for task {task_id}")
            except Exception as e:
                logger.error(f"Failed to store task result to Redis: {e}")
            
            # 8. 标记任务完成
            task.generated_test_case_ids = generated_test_case_ids
            task.mark_as_completed()
            await db.commit()

            # 尝试同步更新关联的 TestTask（如果 generation_config 中携带了 test_task_id）
            try:
                test_task_id = None
                if isinstance(task.generation_config, dict):
                    test_task_id = task.generation_config.get("test_task_id")

                if test_task_id:
                    result_tt = await db.execute(
                        select(TestTask).where(TestTask.id == int(test_task_id))
                    )
                    test_task = result_tt.scalar_one_or_none()
                    if test_task:
                        test_task.progress = int(task.progress_percentage or 100)
                        if task.status == ScriptGenerationStatus.completed:
                            test_task.status = TaskStatus.COMPLETED
                        elif task.status == ScriptGenerationStatus.failed:
                            test_task.status = TaskStatus.FAILED
                        elif task.status == ScriptGenerationStatus.cancelled:
                            test_task.status = TaskStatus.CANCELLED

                        test_task.completed_at = task.completed_at or datetime.utcnow()
                        await db.commit()
            except Exception as sync_err:
                logger.error(
                    "Failed to sync ScriptGenerationTask %s to TestTask: %s",
                    task_id,
                    sync_err,
                )

            logger.info(
                "Script generation task %s completed. Generated %s test cases",
                task_id,
                len(generated_test_case_ids),
            )
            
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
            
            # 记录详细错误信息
            logger.error(
                "Error in script generation task %s: %s\nTraceback:\n%s",
                task_id,
                error_message,
                error_traceback
            )

            # 构建详细的错误信息（包含堆栈跟踪的前500个字符）
            detailed_error = error_message
            # 安全地检查results变量是否存在，避免在不同异常上下文中访问
            has_results = False
            try:
                # 尝试检查results变量是否在当前作用域中
                if 'results' in locals():
                    has_results = True
            except:
                has_results = False

            if has_results and len(error_traceback) > 0:
                # 提取关键错误信息（最后几行堆栈跟踪）
                traceback_lines = error_traceback.split('\n')
                # 保留最后10行堆栈跟踪
                relevant_traceback = '\n'.join(traceback_lines[-10:])
                detailed_error = f"{error_message}\n\nStack trace (last 10 lines):\n{relevant_traceback}"
                # 限制总长度，避免数据库字段过长
                if len(detailed_error) > 2000:
                    detailed_error = detailed_error[:2000] + "... (truncated)"

            # 标记 ScriptGenerationTask 失败，并尽量同步 TestTask 状态
            try:
                # 如果上面 select 成功，task 会存在；否则再查一次
                if "task" not in locals() or not task:
                    result = await db.execute(
                        select(ScriptGenerationTaskORM).where(
                            ScriptGenerationTaskORM.id == task_id
                        )
                    )
                    task = result.scalar_one_or_none()

                if task:
                    task.mark_as_failed(detailed_error)
                    # 同时记录到generation_log
                    if task.generation_log:
                        task.generation_log += f"\n\n[ERROR] {datetime.now().isoformat()}: {detailed_error}"
                    else:
                        task.generation_log = f"[ERROR] {datetime.now().isoformat()}: {detailed_error}"
                    await db.commit()

                    # 同步 TestTask
                    test_task_id = None
                    if isinstance(task.generation_config, dict):
                        test_task_id = task.generation_config.get("test_task_id")
                    if test_task_id:
                        result_tt = await db.execute(
                            select(TestTask).where(TestTask.id == int(test_task_id))
                        )
                        test_task = result_tt.scalar_one_or_none()
                        if test_task:
                            test_task.status = TaskStatus.FAILED
                            # TestTask的error_message字段可能较短，只保存主要错误信息
                            test_task.error_message = error_message[:1000] if len(error_message) <= 1000 else error_message[:997] + "..."
                            test_task.completed_at = datetime.utcnow()
                            await db.commit()
                            
                            logger.info(
                                "Task %s (TestTask %s) marked as failed with error: %s",
                                task_id,
                                test_task_id,
                                error_message[:200]
                            )
            except Exception as sync_err:
                import traceback as sync_tb
                logger.error(
                    "Failed to mark ScriptGenerationTask %s failed or sync TestTask: %s\nTraceback:\n%s",
                    task_id,
                    sync_err,
                    sync_tb.format_exc()
                )

            return {"success": False, "error": error_message}
