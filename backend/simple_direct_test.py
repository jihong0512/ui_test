"""
Direct test without module dependencies
"""
import asyncio
import json
from app.utils.ai_models import deepseek_client


async def test_direct_prompt():
    """Test direct DeepSeek prompt with our data"""

    # Build prompt manually
    prompt = """你是一个专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python 的自动化测试脚本。

## 项目配置
- 平台: web
- 使用框架: midscene-python with SeleniumWebPage 或 PlaywrightWebPage
- 导入示例: from midscene import Agent
from midscene.web import SeleniumWebPage

## 测试场景（按页面标题组织）

场景 1: 跳绳标签管理
- 页面标题: 跳绳标签管理
- OCR识别文本: 跳绳标签管理 添加标签 编辑 删除 搜索 标签名称 创建时间 标签类型 运动类型 训练目标
- UI元素数量: 5
- OCR文本摘要: 跳绳标签管理 添加标签 编辑 删除 搜索 标签名称 创建时间 标签类型 运动类型 训练目标
- 关键元素（包含唯一标识和可操作类型）:
  - button: 文本="添加标签" [selector:button:text("添加标签")] (可操作: click)
  - input: 文本="搜索" [selector:input:placeholder("搜索")] (可操作: type_text, fill)
  - table: 文本="标签列表" [selector:table] (可操作: click, verify_row_count)
  - button: 文本="编辑" [selector:button:text("编辑")] (可操作: click)
  - button: 文本="删除" [selector:button:text("删除")] (可操作: click)

## 核心要求（必须严格遵守）

### 1. 基本结构和导入（必须使用 midscene）

**Web 平台：**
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
- **`await agent.ai_assert("断言描述")`** - 智能断言

### 4. 关键要求
- **严格按照解析数据生成**：只能使用场景描述中明确列出的元素和文本
- **操作描述必须与OCR文本和元素描述完全匹配**
- **禁止生成诸如"点击按钮""输入内容"这类与截图无关的通用描述**
- **每个函数只测试一个页面，不要添加页面间的跳转**

## 输出要求
1. **直接输出完整的 Python 代码，不要包含 markdown 代码块标记**
2. **必须导入** `import asyncio` 和 `from midscene import Agent`、`from midscene.web import PlaywrightWebPage`
3. **Web 平台必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
4. **所有操作必须使用** `await agent.ai_action()`, `await agent.ai_assert()`
5. **每个场景生成可直接执行的测试函数，函数名以 `test_` 开头，且函数体内至少包含一条断言**
6. **代码结构清晰，易于维护**

请严格按照以上要求生成 midscene 格式的测试脚本："""

    print("Testing DeepSeek with detailed prompt...")
    print("Prompt length:", len(prompt))
    print("Contains screenshot data:", "跳绳" in prompt and "标签" in prompt)

    try:
        script = await deepseek_client.generate(
            prompt=prompt,
            max_tokens=3000,
            temperature=0.1
        )

        print("=== DEEPSEEK RESPONSE ===")
        print(script)
        print("=== END RESPONSE ===\n")

        # Validate the response
        validations = {
            "has_imports": "import" in script,
            "has_midscene": "from midscene" in script or "PlaywrightWebPage" in script,
            "has_async_function": "async def" in script or "def test_" in script,
            "has_agent_actions": "ai_action" in script or "agent." in script,
            "has_assertions": "ai_assert" in script,
            "has_specific_elements": any(word in script for word in ["跳绳", "标签", "添加", "编辑", "删除"]),
            "is_not_placeholder": len(script) > 200 and "TODO" not in script,
            "has_page_creation": "PlaywrightWebPage.create" in script
        }

        print("=== VALIDATION RESULTS ===")
        all_good = True
        for key, result in validations.items():
            status = "✅" if result else "❌"
            print(f"{status} {key}: {result}")
            if not result:
                all_good = False

        if all_good:
            print("\n🎉 SUCCESS: Generated meaningful test script!")
        else:
            print("\n⚠️  PARTIAL: Script has some issues")

        return all_good

    except Exception as e:
        print(f"❌ Error calling DeepSeek: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Main test function"""
    success = await test_direct_prompt()

    if success:
        print("\n=== CONCLUSION ===")
        print("✅ DeepSeek can generate meaningful test scripts")
        print("✅ The issue is likely in data formatting or transfer")
        print("✅ Fix the data format in script generation tasks")
    else:
        print("\n=== CONCLUSION ===")
        print("❌ DeepSeek is not working correctly")
        print("❌ Check API configuration and connectivity")


if __name__ == "__main__":
    asyncio.run(main())