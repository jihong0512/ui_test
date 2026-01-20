"""
Test script generation Celery tasks using DeepSeek
Generates comprehensive test scripts from analyzed screenshot data
"""
import asyncio
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.tasks.celery_app import celery_app, GENERATION_TASK_PRIORITY
from app.core.database import AsyncSessionLocal
from app.models.screenshot import Screenshot
from app.models.project import Project
from app.ai.enhanced_script_generator import enhanced_script_generator
from app.utils.ai_models import deepseek_client
from app.core.config import settings


async def get_analyzed_screenshots(project_id: int, screenshot_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """
    获取已分析完成的截图数据

    Args:
        project_id: 项目ID
        screenshot_ids: 可选的截图ID列表，如果提供则只获取这些截图

    Returns:
        已分析截图数据列表
    """
    async with AsyncSessionLocal() as db:
        try:
            # 构建查询条件
            query = select(Screenshot).where(Screenshot.project_id == project_id)
            if screenshot_ids:
                query = query.where(Screenshot.id.in_(screenshot_ids))

            query = query.order_by(Screenshot.created_at)
            result = await db.execute(query)
            screenshots = result.scalars().all()

            analyzed_screenshots = []
            for screenshot in screenshots:
                meta_data = screenshot.meta_data or {}

                # 检查是否已完成分析
                analysis_status = meta_data.get("analysis_status")
                if analysis_status != "completed":
                    continue

                # 获取分析结果
                analysis_result = meta_data.get("analysis_result")
                if not analysis_result:
                    continue

                # 获取OCR结果
                ocr_result = analysis_result.get("ocr_result", {})
                vision_result = analysis_result.get("vision_result", {})

                # 构建截图数据
                screenshot_data = {
                    "screenshot_id": screenshot.id,
                    "screenshot_name": screenshot.page_title or Path(screenshot.file_path).stem,
                    "screenshot_path": screenshot.file_path,
                    "minio_path": screenshot.minio_path,
                    "platform": screenshot.platform.value if hasattr(screenshot.platform, "value") else str(screenshot.platform),
                    "page_title": screenshot.page_title,
                    "ocr_text": ocr_result.get("full_text", ""),
                    "elements": vision_result.get("components", []),
                    "interactions": vision_result.get("interactions", []),
                    "layout_structure": vision_result.get("layout_structure", {}),
                    "business_context": meta_data.get("business_context"),
                    "analysis_timestamp": meta_data.get("analysis_timestamp"),
                    "is_duplicate": meta_data.get("is_duplicate", False)
                }

                analyzed_screenshots.append(screenshot_data)

            logger.info(f"Found {len(analyzed_screenshots)} analyzed screenshots for project {project_id}")
            return analyzed_screenshots

        except Exception as e:
            logger.error(f"Error getting analyzed screenshots for project {project_id}: {e}")
            return []


async def generate_script_from_analyzed_data(
    project_id: int,
    platform: str,
    screenshot_data: List[Dict[str, Any]],
    project_config: Optional[Dict[str, Any]] = None,
    use_deepseek: bool = False  # 改为默认不使用DeepSeek
) -> str:
    """
    从已分析的截图数据生成测试脚本

    Args:
        project_id: 项目ID
        platform: 平台类型 (web, android, ios)
        screenshot_data: 截图分析数据列表
        project_config: 项目配置
        use_deepseek: 是否使用DeepSeek生成

    Returns:
        生成的测试脚本代码
    """
    try:
        logger.info(f"Generating script for {len(screenshot_data)} analyzed screenshots on {platform}")

        if not screenshot_data:
            return "# No analyzed screenshots found for script generation"

        # 详细记录截图数据
        for i, screenshot in enumerate(screenshot_data):
            logger.info(f"Screenshot {i+1}: {screenshot.get('screenshot_name', 'Unknown')}")
            logger.info(f"  Platform: {screenshot.get('platform')}")
            logger.info(f"  OCR Text Length: {len(screenshot.get('ocr_text', ''))}")
            logger.info(f"  Elements Count: {len(screenshot.get('elements', []))}")
            logger.info(f"  Interactions Count: {len(screenshot.get('interactions', []))}")

        # 使用 MidsceneScriptGenerator 直接生成脚本（不依赖 AI）
        logger.info("Using MidsceneScriptGenerator for direct script generation")

        from app.tasks.midscene_script_generator import MidsceneScriptGenerator

        generator = MidsceneScriptGenerator()

        # 转换截图数据格式为 MidsceneScriptGenerator 期望的格式
        converted_screenshots = []
        for screenshot in screenshot_data:
            # 构建元素列表
            elements = []
            for component in screenshot.get("elements", []):
                elements.append({
                    "text": component.get("text", ""),
                    "type": component.get("type", "unknown"),
                    "id": component.get("selector", ""),
                    "description": component.get("description", "")
                })

            converted_screenshots.append({
                "page_title": screenshot.get("page_title", screenshot.get("screenshot_name", "Unknown")),
                "elements": elements
            })

        # 获取项目名称
        project_name = f"Project_{project_id}"
        if project_config:
            project_name = project_config.get("name", project_name)

        # 生成测试目的描述
        test_purpose = f"{platform.upper()} UI自动化测试 - {len(converted_screenshots)}个页面"

        # 使用 MidsceneScriptGenerator 生成脚本
        script = generator.generate_script(
            screenshot_data=converted_screenshots,
            platform=platform,
            test_purpose=test_purpose,
            project_name=project_name
        )

        logger.info(f"Generated script length: {len(script)}")
        logger.info(f"Script preview: {script[:500]}...")

        logger.info(f"Successfully generated test script for project {project_id}")
        return script

    except Exception as e:
        logger.error(f"Error generating script from analyzed data for project {project_id}: {e}", exc_info=True)
        return f"# Error generating script: {str(e)}"


async def _generate_script_with_fixed_format(
    project_id: int,
    platform: str,
    screenshot_data: List[Dict[str, Any]],
    project_config: Optional[Dict[str, Any]] = None
) -> str:
    """
    使用修复后的格式生成脚本

    Args:
        project_id: 项目ID
        platform: 平台类型
        screenshot_data: 截图数据
        project_config: 项目配置

    Returns:
        生成的测试脚本
    """
    try:
        logger.info(f"Generating {platform} script with fixed format for {len(screenshot_data)} screenshots")

        if not screenshot_data:
            return "# No screenshot data available for script generation"

        # 转换数据格式
        formatted_data = []
        for screenshot in screenshot_data:
            formatted_screenshot = {
                "screenshot_id": screenshot.get("screenshot_id"),
                "screenshot_path": screenshot.get("screenshot_path"),
                "page_title": screenshot.get("page_title", f"页面_{screenshot.get('screenshot_id', 'Unknown')}"),
                "platform": platform,
                "ocr_result": {
                    "full_text": screenshot.get("ocr_text", "")
                },
                "vision_result": {
                    "components": screenshot.get("elements", []),
                    "interactions": screenshot.get("interactions", []),
                    "layout_structure": screenshot.get("layout_structure", {})
                },
                "screenshot_name": screenshot.get("screenshot_name", f"截图_{screenshot.get('screenshot_id', 'Unknown')}")
            }
            formatted_data.append(formatted_screenshot)

        # 构建详细的提示词
        prompt = _build_comprehensive_midscene_prompt(
            screenshot_data=formatted_data,
            platform=platform,
            project_config=project_config
        )

        logger.info(f"Generated prompt length: {len(prompt)}")
        logger.info(f"Prompt contains specific data: {any('标签' in str(screen) for screen in formatted_data)}")

        # 调用 DeepSeek 生成脚本
        script = await deepseek_client.generate(
            prompt=prompt,
            max_tokens=4000,
            temperature=0.1
        )

        logger.info(f"Generated script length: {len(script) if script else 0}")

        if script and len(script) > 300:
            # 验证脚本质量
            has_imports = "import" in script
            has_agent = "Agent" in script or "agent" in script
            has_actions = "ai_" in script or "agent." in script
            has_specific_elements = any(
                word in script
                for word in ["跳绳", "标签", "管理", "添加", "编辑", "删除"]
            )
            is_not_placeholder = "TODO" not in script and "占位断言" not in script

            logger.info(f"Script validation: imports={has_imports}, agent={has_agent}, actions={has_actions}, elements={has_specific_elements}, not_placeholder={is_not_placeholder}")

            if has_imports and has_agent and has_actions and has_specific_elements and is_not_placeholder:
                logger.info("✅ Generated meaningful test script!")
                return script
            else:
                logger.warning("⚠️ Generated script has quality issues, but returning anyway")
                return script
        else:
            logger.error("Generated script is too short or empty")
            return f"# Error: Generated script is too short (length: {len(script) if script else 0})"

    except Exception as e:
        logger.error(f"Error generating script with fixed format: {e}")
        return f"# Error generating script: {str(e)}"


def _build_comprehensive_midscene_prompt(
    screenshot_data: List[Dict[str, Any]],
    platform: str,
    project_config: Optional[Dict[str, Any]] = None
) -> str:
    """
    构建全面的 Midscene 脚本生成提示词
    """
    prompt_parts = [
        "你是一个专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python 的自动化测试脚本。\n"
    ]

    # 添加项目配置
    prompt_parts.append("## 项目配置")
    prompt_parts.append(f"- 平台: {platform}")

    # 添加平台特定的导入示例
    if platform == "web":
        prompt_parts.append("- 使用框架: midscene-python with PlaywrightWebPage")
        prompt_parts.append("- 导入示例: from midscene import Agent")
        prompt_parts.append("from midscene.web import PlaywrightWebPage")
    elif platform == "android":
        prompt_parts.append("- 使用框架: midscene-python with AndroidAgent")
        prompt_parts.append("- 导入示例: from midscene.android import AndroidAgent")
    elif platform == "ios":
        prompt_parts.append("- 使用框架: midscene-python-ios")
        prompt_parts.append("- 导入示例: from midscene_ios.agent import IOSAgent")

    prompt_parts.append("\n## 测试场景（按页面标题组织）\n")

    # 为每个截图生成场景描述
    for i, screenshot in enumerate(screenshot_data, 1):
        page_title = screenshot.get("page_title", f"页面_{i}")
        ocr_text = screenshot.get("ocr_result", {}).get("full_text", "")
        components = screenshot.get("vision_result", {}).get("components", [])
        interactions = screenshot.get("vision_result", {}).get("interactions", [])

        # 构建元素描述
        element_descriptions = []
        for component in components:
            element_type = component.get("type", "unknown")
            text = component.get("text", "")
            description = component.get("description", "")
            actions = component.get("possible_actions", [])
            selector = component.get("selector", "")

            element_desc = f"- {element_type}: 文本=\"{text}\" [selector:{selector}] (可操作: {', '.join(actions)})"
            element_descriptions.append(element_desc)

        # 添加交互描述
        for interaction in interactions:
            action_type = interaction.get("type", "unknown")
            target = interaction.get("target", "")
            description = interaction.get("description", "")
            interaction_desc = f"- {action_type}: 目标=\"{target}\" (描述: {description})"
            element_descriptions.append(interaction_desc)

        # 构建场景描述
        scenario_text = f"""
场景 {i}: {page_title}
- 页面标题: {page_title}
- OCR识别文本: {ocr_text[:200]}{"..." if len(ocr_text) > 200 else ""}
- UI元素数量: {len(components) + len(interactions)}
- OCR文本摘要: {ocr_text[:100]}{"..." if len(ocr_text) > 100 else ""}
- 关键元素（包含唯一标识和可操作类型）:
{chr(10).join(element_descriptions)}
"""
        prompt_parts.append(scenario_text)

    # 添加核心要求
    requirements = """

## 核心要求（必须严格遵守）

### 1. 基本结构和导入（必须使用 midscene）

"""
    if platform == "web":
        requirements += """**Web 平台：**
```python
import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage
```

### 2. 函数结构（必须使用 midscene 格式）
- 使用 async def 定义异步测试函数，函数名必须以 `test_` 开头
- 每个场景一个函数
- 函数体内至少包含一条断言（如 `await agent.ai_assert("...")`），否则视为无效
- 使用 PlaywrightWebPage 创建页面和 Agent

**Web 平台（Playwright）：**
- **必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- **所有操作必须使用** agent 的方法，禁止直接使用 page 的原生方法

### 3. Midscene 核心 API（必须使用）
- **`async with await PlaywrightWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await agent.ai_action("操作描述")`** - 执行操作（点击、输入等）
- **`await agent.ai_assert("断言描述")`** - 智能断言"""
    elif platform == "android":
        requirements += """**Android 平台：**
```python
import asyncio
import pytest
import allure
from midscene.android import AndroidAgent

# 创建 AndroidAgent 实例
agent = await AndroidAgent.create()
```

### 2. 函数结构（必须使用 midscene 格式）
- 使用 async def 定义异步测试函数
- 每个场景一个函数
- 使用 AndroidAgent 进行操作

### 3. Android 核心 API（必须使用）
- **`await agent.ai_action("操作描述")`** - 执行操作
- **`await agent.ai_assert("断言描述")`** - 智能断言"""
    elif platform == "ios":
        requirements += """**iOS 平台：**
```python
import asyncio
import pytest
import allure
from midscene_ios.agent import IOSAgent
from midscene_ios.device import IOSDevice

# 创建 iOSAgent 实例
device = await IOSDevice.create()
agent = IOSAgent(device, your_llm_client)
```

### 2. 函数结构（必须使用 midscene 格式）
- 使用 async def 定义异步测试函数
- 每个场景一个函数
- 使用 IOSAgent 进行操作

### 3. iOS 核心 API（必须使用）
- **`agent.ai_tap("操作描述")`** - 执行点击操作
- **`agent.ai_input("元素描述", "输入内容")`** - 执行输入操作
- **`agent.ai_query("查询内容")`** - 查询元素状态"""

    requirements += """

### 4. 关键要求
- **严格按照解析数据生成**：只能使用场景描述中明确列出的元素和文本
- **操作描述必须与OCR文本和元素描述完全匹配**
- **禁止生成诸如"点击按钮""输入内容"这类与截图无关的通用描述**
- **每个函数只测试一个页面，不要添加页面间的跳转**

## 输出要求
1. **直接输出完整的 Python 代码，不要包含 markdown 代码块标记**
2. **必须导入** `import asyncio` 和 `from midscene import Agent`
3. **Web 平台必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
4. **Android 平台必须使用** `await AndroidAgent.create()` 创建代理
5. **iOS 平台必须使用** `await IOSDevice.create()` 创建设备
6. **所有操作必须使用** `await agent.ai_action()`, `await agent.ai_assert()`, `agent.ai_tap()`, `agent.ai_input()`
7. **每个场景生成可直接执行的测试函数，函数名以 `test_` 开头，且函数体内至少包含一条断言**
8. **代码结构清晰，易于维护**

请严格按照以上要求生成 midscene 格式的测试脚本："""

    prompt_parts.append(requirements)
    return "".join(prompt_parts)


async def save_generated_script(
    project_id: int,
    script_content: str,
    platform: str,
    generation_config: Optional[Dict[str, Any]] = None
) -> int:
    """
    保存生成的测试脚本

    Args:
        project_id: 项目ID
        script_content: 脚本内容
        platform: 平台类型
        generation_config: 生成配置

    Returns:
        脚本记录ID
    """
    from app.models.test_script import TestScript

    async with AsyncSessionLocal() as db:
        try:
            # 创建测试脚本记录
            script = TestScript(
                project_id=project_id,
                platform=platform,
                script_content=script_content,
                script_name=f"auto_generated_{platform}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py",
                generation_config=generation_config or {},
                created_at=datetime.utcnow()
            )

            db.add(script)
            await db.commit()
            await db.refresh(script)

            logger.info(f"Saved generated script {script.id} for project {project_id}")
            return script.id

        except Exception as e:
            logger.error(f"Error saving generated script for project {project_id}: {e}")
            await db.rollback()
            raise


@celery_app.task(
    name="generate_test_scripts_from_analyzed_screenshots",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    soft_time_limit=600,  # 10分钟软超时
    time_limit=720,      # 12分钟硬超时
    priority=GENERATION_TASK_PRIORITY
)
def generate_test_scripts_task(
    self,
    project_id: int,
    platform: str,
    screenshot_ids: Optional[List[int]] = None,
    generation_config: Optional[Dict[str, Any]] = None
):
    """
    Celery任务：从已分析的截图生成测试脚本

    Args:
        project_id: 项目ID
        platform: 平台类型 (web, android, ios)
        screenshot_ids: 可选的截图ID列表
        generation_config: 生成配置

    Returns:
        生成结果字典
    """
    try:
        logger.info(f"Starting script generation task for project {project_id} on {platform}")

        # 确保当前线程有独立的事件循环
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        # 1. 获取项目配置
        project_config = None
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(Project).where(Project.id == project_id))
                project = result.scalar_one_or_none()
                if project:
                    project_config = project.config or {}
        except Exception as e:
            logger.warning(f"Failed to get project config: {e}")

        # 2. 获取已分析的截图数据
        analyzed_screenshots = loop.run_until_complete(
            get_analyzed_screenshots(project_id, screenshot_ids)
        )

        if not analyzed_screenshots:
            logger.warning(f"No analyzed screenshots found for project {project_id}")
            return {
                "success": False,
                "error": "No analyzed screenshots found",
                "project_id": project_id,
                "platform": platform
            }

        # 3. 生成测试脚本 - 使用修复后的方法
        script_content = loop.run_until_complete(
            _generate_script_with_fixed_format(
                project_id=project_id,
                platform=platform,
                screenshot_data=analyzed_screenshots,
                project_config=project_config
            )
        )

        if not script_content or script_content.startswith("# Error"):
            error_msg = script_content if script_content.startswith("# Error") else "Unknown generation error"
            logger.error(f"Script generation failed: {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "project_id": project_id,
                "platform": platform
            }

        # 4. 保存生成的脚本
        script_id = loop.run_until_complete(
            save_generated_script(
                project_id=project_id,
                script_content=script_content,
                platform=platform,
                generation_config=generation_config
            )
        )

        # 5. 更新项目状态
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(Project).where(Project.id == project_id))
                project = result.scalar_one_or_none()
                if project:
                    if not project.meta_data:
                        project.meta_data = {}
                    script_generations = project.meta_data.get("script_generations", [])
                    script_generations.append({
                        "script_id": script_id,
                        "platform": platform,
                        "screenshot_count": len(analyzed_screenshots),
                        "generated_at": datetime.utcnow().isoformat(),
                        "config": generation_config
                    })
                    project.meta_data["script_generations"] = script_generations
                    await db.commit()
        except Exception as e:
            logger.warning(f"Failed to update project script generation info: {e}")

        logger.info(f"Successfully generated script {script_id} for project {project_id}")
        return {
            "success": True,
            "project_id": project_id,
            "script_id": script_id,
            "platform": platform,
            "screenshot_count": len(analyzed_screenshots),
            "script_content": script_content
        }

    except Exception as e:
        logger.error(f"Error in script generation task for project {project_id}: {e}", exc_info=True)
        # 重试逻辑
        try:
            raise self.retry(exc=e, countdown=60)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for script generation task")
            return {
                "success": False,
                "error": str(e),
                "max_retries_exceeded": True,
                "project_id": project_id,
                "platform": platform
            }


@celery_app.task(
    name="generate_comprehensive_test_suite",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
    soft_time_limit=900,  # 15分钟软超时
    time_limit=1080,     # 18分钟硬超时
    priority=GENERATION_TASK_PRIORITY
)
def generate_comprehensive_test_suite_task(
    self,
    project_id: int,
    screenshot_ids: Optional[List[int]] = None,
    generation_config: Optional[Dict[str, Any]] = None
):
    """
    Celery任务：为项目生成全面的测试套件（多平台）

    Args:
        project_id: 项目ID
        screenshot_ids: 可选的截图ID列表
        generation_config: 生成配置

    Returns:
        生成结果字典
    """
    try:
        logger.info(f"Starting comprehensive test suite generation for project {project_id}")

        # 确保当前线程有独立的事件循环
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        # 1. 获取项目信息
        platforms = []
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(Project).where(Project.id == project_id))
                project = result.scalar_one_or_none()
                if project:
                    project_config = project.config or {}
                    # 从项目配置中确定需要生成的平台
                    platforms_config = project_config.get("platforms", ["web", "android", "ios"])
                    if isinstance(platforms_config, list):
                        platforms = platforms_config
                    else:
                        # 如果没有配置，检查截图数据中的平台
                        analyzed_screenshots = loop.run_until_complete(
                            get_analyzed_screenshots(project_id, screenshot_ids)
                        )
                        platforms = list(set(s["platform"] for s in analyzed_screenshots))
        except Exception as e:
            logger.warning(f"Failed to get project platforms: {e}")
            platforms = ["web", "android", "ios"]

        # 2. 为每个平台生成测试脚本
        results = []
        for platform in platforms:
            logger.info(f"Generating test script for platform: {platform}")

            platform_result = generate_test_scripts_task(
                project_id=project_id,
                platform=platform,
                screenshot_ids=screenshot_ids,
                generation_config=generation_config
            )

            if platform_result and platform_result.get("success"):
                results.append(platform_result)
            else:
                logger.warning(f"Failed to generate script for platform {platform}")

        if not results:
            logger.error(f"No test scripts generated for project {project_id}")
            return {
                "success": False,
                "error": "No test scripts generated",
                "project_id": project_id
            }

        # 3. 生成测试套件总结
        suite_summary = {
            "project_id": project_id,
            "total_platforms": len(platforms),
            "generated_platforms": len(results),
            "platforms": [r.get("platform") for r in results],
            "total_scripts": len(results),
            "generated_at": datetime.utcnow().isoformat(),
            "scripts": [
                {
                    "script_id": r.get("script_id"),
                    "platform": r.get("platform"),
                    "screenshot_count": r.get("screenshot_count")
                }
                for r in results
            ]
        }

        logger.info(f"Successfully generated comprehensive test suite for project {project_id}")
        return {
            "success": True,
            "project_id": project_id,
            "suite_summary": suite_summary,
            "results": results
        }

    except Exception as e:
        logger.error(f"Error in comprehensive test suite generation for project {project_id}: {e}", exc_info=True)
        # 重试逻辑
        try:
            raise self.retry(exc=e, countdown=120)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for comprehensive test suite generation")
            return {
                "success": False,
                "error": str(e),
                "max_retries_exceeded": True,
                "project_id": project_id
            }