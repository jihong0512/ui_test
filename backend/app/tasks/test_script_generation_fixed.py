"""
Fixed script generation with proper data formatting
"""
import asyncio
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.screenshot import Screenshot
from app.models.project import Project
from app.utils.ai_models import deepseek_client


async def get_screenshots_for_script_generation(project_id: int, screenshot_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """
    获取用于脚本生成的截图数据 - 修正版本

    Args:
        project_id: 项目ID
        screenshot_ids: 可选的截图ID列表

    Returns:
        修正格式的截图数据列表
    """
    async with AsyncSessionLocal() as db:
        try:
            # 构建查询条件
            from sqlalchemy import select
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
                    logger.warning(f"Screenshot {screenshot.id} not completed analysis: {analysis_status}")
                    continue

                # 获取分析结果
                analysis_result = meta_data.get("analysis_result")
                if not analysis_result:
                    logger.warning(f"Screenshot {screenshot.id} no analysis_result found")
                    continue

                # 解析OCR和Vision结果
                ocr_result = analysis_result.get("ocr_result", {})
                vision_result = analysis_result.get("vision_result", {})

                # 获取组件和交互数据
                components = vision_result.get("components", [])
                interactions = vision_result.get("interactions", [])

                # 确保有实际数据
                if not components and not interactions:
                    logger.warning(f"Screenshot {screenshot.id} has no components or interactions")
                    continue

                # 构建符合期望格式的数据
                screenshot_data = {
                    "screenshot_id": screenshot.id,
                    "screenshot_path": screenshot.file_path,
                    "page_title": screenshot.page_title or f"页面_{screenshot.id}",
                    "platform": screenshot.platform.value if hasattr(screenshot.platform, "value") else str(screenshot.platform),
                    "ocr_result": {
                        "full_text": ocr_result.get("full_text", "")
                    },
                    "vision_result": {
                        "components": components,
                        "interactions": interactions,
                        "layout_structure": vision_result.get("layout_structure", {})
                    },
                    "screenshot_name": screenshot.page_title or f"截图_{screenshot.id}",
                    "is_duplicate": meta_data.get("is_duplicate", False)
                }

                analyzed_screenshots.append(screenshot_data)
                logger.info(f"Processed screenshot {screenshot.id}: {screenshot_data['screenshot_name']}")

            logger.info(f"Successfully processed {len(analyzed_screenshots)} screenshots for project {project_id}")
            return analyzed_screenshots

        except Exception as e:
            logger.error(f"Error getting screenshots for script generation: {e}")
            return []


async def generate_midscene_script_direct(
    project_id: int,
    platform: str,
    screenshot_data: List[Dict[str, Any]],
    project_config: Optional[Dict[str, Any]] = None
) -> str:
    """
    直接生成 Midscene 脚本，绕过有问题的 _generate_with_deepseek_from_analysis 方法

    Args:
        project_id: 项目ID
        platform: 平台类型
        screenshot_data: 截图数据
        project_config: 项目配置

    Returns:
        生成的测试脚本
    """
    try:
        logger.info(f"Generating {platform} script for {len(screenshot_data)} screenshots")

        if not screenshot_data:
            return "# No screenshot data available for script generation"

        # 构建详细的提示词
        prompt = _build_comprehensive_midscene_prompt(
            screenshot_data=screenshot_data,
            platform=platform,
            project_config=project_config
        )

        logger.info(f"Generated prompt length: {len(prompt)}")
        logger.info(f"Prompt contains specific data: {any('标签' in str(screen) for screen in screenshot_data)}")

        # 调用 DeepSeek 生成脚本
        script = await deepseek_client.generate(
            prompt=prompt,
            max_tokens=4000,
            temperature=0.1
        )

        logger.info(f"Generated script length: {len(script) if script else 0}")

        if script and len(script) > 200:
            logger.info("Script appears to have meaningful content")
            return script
        else:
            logger.error("Generated script is too short or empty")
            return "# Error: Generated script is empty or too short"

    except Exception as e:
        logger.error(f"Error generating Midscene script: {e}")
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


# Test function
async def test_fixed_generation():
    """Test the fixed script generation"""

    # Sample data matching the "跳绳标签管理" scenario
    sample_screenshots = [
        {
            "screenshot_id": 1,
            "screenshot_path": "/tmp/test.png",
            "page_title": "跳绳标签管理",
            "platform": "web",
            "ocr_result": {
                "full_text": "跳绳标签管理 添加标签 编辑 删除 搜索 标签名称 创建时间 标签类型 运动类型 训练目标"
            },
            "vision_result": {
                "components": [
                    {
                        "type": "button",
                        "text": "添加标签",
                        "description": "添加新标签按钮",
                        "possible_actions": ["click"],
                        "selector": "button:has-text('添加标签')"
                    },
                    {
                        "type": "input",
                        "text": "搜索",
                        "description": "搜索输入框",
                        "possible_actions": ["type_text", "fill"],
                        "selector": "input[placeholder='搜索']"
                    },
                    {
                        "type": "button",
                        "text": "编辑",
                        "description": "编辑标签按钮",
                        "possible_actions": ["click"],
                        "selector": "button:has-text('编辑')"
                    },
                    {
                        "type": "button",
                        "text": "删除",
                        "description": "删除标签按钮",
                        "possible_actions": ["click"],
                        "selector": "button:has-text('删除')"
                    }
                ],
                "interactions": [],
                "layout_structure": {"page_type": "management_page"}
            },
            "screenshot_name": "跳绳标签管理"
        }
    ]

    print("=== TESTING FIXED SCRIPT GENERATION ===\n")

    for platform in ["web", "android", "ios"]:
        print(f"\n--- Testing {platform.upper()} ---")

        script = await generate_midscene_script_direct(
            project_id=1,
            platform=platform,
            screenshot_data=sample_screenshots
        )

        print(f"Script length: {len(script)}")
        print("=== GENERATED SCRIPT ===")
        print(script)
        print("=== END SCRIPT ===\n")

        # Validate
        if script and len(script) > 300 and "TODO" not in script:
            print("✅ Script generation successful!")
        else:
            print("❌ Script generation failed")


if __name__ == "__main__":
    asyncio.run(test_fixed_generation())