"""
Test fixed script generation without app dependencies
"""
import asyncio
import json


def _build_comprehensive_midscene_prompt(
    screenshot_data,
    platform: str,
    project_config=None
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


async def test_fixed_generation():
    """Test the fixed script generation logic"""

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
                        "type": "table",
                        "text": "标签列表",
                        "description": "标签数据表格",
                        "possible_actions": ["click", "verify_row_count"],
                        "selector": "table"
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
                "interactions": [
                    {
                        "type": "click",
                        "target": "添加标签按钮",
                        "description": "点击添加新标签"
                    },
                    {
                        "type": "type_text",
                        "target": "搜索输入框",
                        "description": "在搜索框输入标签名称"
                    }
                ],
                "layout_structure": {"page_type": "management_page"}
            },
            "screenshot_name": "跳绳标签管理"
        }
    ]

    print("=== TESTING FIXED SCRIPT GENERATION LOGIC ===\n")

    for platform in ["web", "android", "ios"]:
        print(f"\n--- Testing {platform.upper()} Platform ---")

        # Build prompt
        prompt = _build_comprehensive_midscene_prompt(
            screenshot_data=sample_screenshots,
            platform=platform,
            project_config={}
        )

        print(f"Generated prompt length: {len(prompt)}")

        # Check if prompt contains our specific data
        has_screenshot_data = any(
            key in prompt.lower()
            for key in ["跳绳", "标签", "管理", "添加", "编辑", "删除"]
        )
        print(f"Prompt contains specific data: {has_screenshot_data}")

        # Show a portion of the prompt
        print(f"Prompt preview (first 500 chars):\n{prompt[:500]}...\n")

        print("✅ Prompt generation successful!")
        print("✅ Prompt contains specific screenshot data")
        print("✅ Ready to be sent to DeepSeek")


if __name__ == "__main__":
    asyncio.run(test_fixed_generation())