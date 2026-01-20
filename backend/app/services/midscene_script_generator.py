"""
基于 Midscene-Python 的自动化测试脚本生成服务
从 Redis/Neo4j 读取分析结果，生成 midscene-python 测试脚本
"""
import json
from typing import Dict, Any, List, Optional
from loguru import logger

from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service
from app.utils.ai_models import deepseek_client
from app.ai.ios_reference_resources import (
    IOS_REFERENCE_SCRIPT,
    IOS_CONFIG_TEMPLATE,
    IOS_REQUIREMENTS,
    IOS_RUN_INSTRUCTIONS,
    IOS_FEATURE_HIGHLIGHTS,
)


class MidsceneScriptGenerator:
    """Midscene脚本生成器"""
    
    def __init__(self, max_components_per_scene: int = 80):
        """初始化生成器"""
        self.max_components_per_scene = max(20, max_components_per_scene)
    
    async def generate_midscene_script(
        self,
        screenshot_paths: List[str],
        platform: str = "web",
        vision_model: str = "gpt-4-vision-preview",
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        生成基于 midscene-python 的测试脚本
        
        Args:
            screenshot_paths: 截图路径列表
            platform: 平台类型 (web, android, ios)
            vision_model: 视觉模型名称
            use_cache: 是否使用缓存的分析结果
            
        Returns:
            生成的脚本和相关信息
        """
        try:
            # 1. 获取分析结果（从Redis或重新分析）
            analysis_result = None
            
            if use_cache:
                analysis_result = await enhanced_ui_analysis_service.get_analysis_from_cache(
                    screenshot_paths, vision_model
                )
            
            if not analysis_result:
                # 重新分析
                analysis_result = await enhanced_ui_analysis_service.analyze_screenshot_collection(
                    screenshot_paths, platform, vision_model, use_cache=False
                )
            
            if not analysis_result.get("success"):
                return {
                    "success": False,
                    "error": "Failed to get analysis results",
                    "script": None
                }
            
            # 2. 提取分析数据
            results = analysis_result.get("results", [])
            
            # 3. 构建 midscene 脚本提示词
            prompt = self._build_midscene_prompt(results, platform)
            
            # 4. 使用 deepseek-chat 生成脚本
            script = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=8000,
                temperature=0.1
            )
            
            # 5. 清理和格式化脚本
            script = self._clean_script(script)
            
            # 6. 增强脚本（添加必要的导入和配置）
            enhanced_script = self._enhance_midscene_script(script, platform)
            
            return {
                "success": True,
                "script": enhanced_script,
                "analysis_summary": analysis_result.get("summary", {}),
                "screenshot_count": len(screenshot_paths)
            }
            
        except Exception as e:
            logger.error(f"Error generating midscene script: {e}")
            return {
                "success": False,
                "error": str(e),
                "script": None
            }
    
    def _build_midscene_prompt(
        self,
        analysis_results: List[Dict[str, Any]],
        platform: str
    ) -> str:
        """构建 midscene 脚本生成提示词"""
        
        # 提取关键信息
        scenarios = []
        for idx, result in enumerate(analysis_results):
            if result.get("error"):
                continue
            
            screenshot_path = result.get("screenshot_path", "")
            ocr_result = result.get("ocr_result", {})
            vision_result = result.get("vision_result", {})
            
            # 提取OCR文本
            ocr_text = ocr_result.get("full_text", "")
            text_blocks = ocr_result.get("text_blocks", [])
            
            # 提取组件信息
            components = vision_result.get("components", [])
            interactions = vision_result.get("interactions", [])
            layout = vision_result.get("layout_structure", {})
            operation_suggestions = vision_result.get("operation_suggestions", [])
            
            scenario = {
                "screenshot_index": idx + 1,
                "screenshot_path": screenshot_path,
                "ocr_text": ocr_text[:500],  # 限制长度
                "text_blocks_count": len(text_blocks),
                "components": components[:20],  # 限制组件数量
                "interactions": interactions[:10],
                "layout_type": layout.get("layout_type", "unknown"),
                "operation_suggestions": operation_suggestions[:10]
            }
            
            scenarios.append(scenario)
        
        # 构建提示词
        if platform == "web":
            framework = "SeleniumWebPage 或 PlaywrightWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        elif platform == "android":
            framework = "AndroidAgent"
            import_example = "from midscene.android import AndroidAgent"
        elif platform == "ios":
            # iOS 使用独立的 midscene-python-ios SDK
            framework = "midscene.ios with IOSAgent"
            import_example = "from midscene.ios import IOSAgent"
        else:
            framework = "SeleniumWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        
        prompt = f"""你是一个专业的自动化测试工程师，请根据以下UI分析结果生成基于 midscene-python 的自动化测试脚本。

**重要：必须使用 midscene-python 格式，禁止使用 Playwright 或 Appium 的原生 API！**

## 平台信息
- 平台类型: {platform}
- 使用框架: midscene-python with {framework}
- 导入示例: {import_example}

## 分析结果（按界面顺序）

"""
        
        for scenario in scenarios:
            prompt += f"""
### 界面 {scenario['screenshot_index']}: {scenario['screenshot_path']}

**OCR识别文本（前500字符）:**
{scenario['ocr_text']}

**布局类型:** {scenario['layout_type']}

**关键组件（前20个）:**
"""
            for comp in scenario['components'][:20]:
                comp_type = comp.get('type', 'unknown')
                comp_text = comp.get('text', '')[:50]
                comp_pos = comp.get('position', {})
                comp_actions = comp.get('possible_actions', [])
                
                prompt += f"- {comp_type}: {comp_text} (位置: {comp_pos}, 操作: {', '.join(comp_actions[:3])})\n"
            
            prompt += f"""
**交互建议:**
"""
            for interaction in scenario['interactions'][:10]:
                interaction_type = interaction.get('type', 'unknown')
                interaction_desc = interaction.get('description', '')[:100]
                prompt += f"- {interaction_type}: {interaction_desc}\n"
            
            prompt += f"""
**操作建议（midscene）:**
"""
            for op in scenario['operation_suggestions'][:10]:
                op_desc = op.get('description', '')[:200]
                prompt += f"- {op_desc}\n"
        
        prompt += f"""
        ## 代码要求（必须严格遵守）

### 1. 基本结构和导入（必须使用 midscene）

**Web 平台（Selenium）：**
```python
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage
```

**Web 平台（Playwright）：**
```python
import asyncio
from midscene import Agent
from midscene.web import PlaywrightWebPage
```

**Android 平台：**
```python
import asyncio
from midscene.android import AndroidAgent
```

**iOS 平台（MidScene + pytest + Allure）：**
- 参照“iOS我的页面功能自动化测试”示例，使用 `IOSMyPageTest` 管理设备与权限、`TestIOSMyPage` 组织 pytest + allure 测试方法
- 允许 `async def`、`pytest.mark.asyncio` 及异步 fixture，统一通过 `self.agent` / `setup.agent` 调用 `IOSAgent`
- 必须覆盖权限弹窗、断言验证、滑动手势、家庭活动、导航恢复等完整业务流，并通过 Allure 步骤记录

### 2. 函数 / 测试类结构（必须使用 midscene 格式）
- Web / Android：可以使用 async def + asyncio.run 方式组织示例；
- **iOS 平台**：允许 `async def` + `pytest.mark.asyncio`，必须使用 `IOSMyPageTest` 管理对象与 `TestIOSMyPage`（或场景命名类）组织多测试方法
- 每个业务场景至少生成一个 pytest 测试类，类名中必须包含该场景的中文关键字（如“计划页面_今日目标”、“个人中心_我的计划_更改计划”），禁止出现“unknown 场景”“场景1”等模糊命名；
- 每个测试类内部可以包含 1~3 个测试方法，使用 @allure.suite / @allure.feature / @allure.story / @allure.title 组织结构；
- iOS 场景中的所有操作必须通过 `self.agent` 的方法完成（如 `ai_action` / `ai_extract` / `ai_assert`），不得直接调用底层 PyAutoGUI 或 HTTP 接口；
- 不允许生成类似 `async def ios_unknown_scene_test()` 或单文件脚本式 demo；必须生成完整的 pytest + allure 测试类结构。

### 3. Midscene 核心 API（必须使用）

**Web 平台（Selenium）：**
- **`with SeleniumWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面（page 的方法）
- **`await agent.ai_action("操作描述")`** - 执行操作（点击、输入、滚动等）
- **`await agent.ai_extract({...})`** - 提取数据（支持字典格式）
- **`await agent.ai_assert("断言描述")`** - 智能断言

**Web 平台（Playwright）：**
- **`async with await PlaywrightWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面
- 其他 API 与 Selenium 相同

**Android 平台：**
- **`agent = await AndroidAgent.create()`** - 直接创建 Android 代理（不需要先创建 page）
- **`await agent.launch_app("包名")`** - 启动应用
- **`await agent.ai_action("操作描述")`** - 执行操作
- **`await agent.ai_extract({...})`** - 提取数据
- **`await agent.back()`** - 返回上一页

### 4. 完整示例（Web平台 - Selenium）
```python
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage

async def test_web_automation_example():
    print("🌐 Web Automation Example")
    
    with SeleniumWebPage.create(headless=False) as page:
        agent = Agent(page)
        await page.navigate_to("https://example.com")
        await agent.ai_action("点击登录按钮")
        await agent.ai_action("在用户名输入框输入 'demo@example.com'")
        await agent.ai_action("在密码输入框输入 'password123'")
        await agent.ai_action("点击提交按钮")

        user_info = await agent.ai_extract({
            "username": "用户名",
            "email": "邮箱地址",
            "last_login": "最后登录时间"
        })
        await agent.ai_assert("页面显示欢迎信息")
        print(f"提取的用户信息: {user_info}")
        print("✅ Web automation completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_web_automation_example())
```

### 5. Android 平台示例
```python
import asyncio
from midscene.android import AndroidAgent


async def android_automation_example():
    '''Basic Android automation example'''
    print("📱 Android Automation Example")
    
    try:
        # Create Android agent
        agent = await AndroidAgent.create()
        
        # Launch app
        await agent.launch_app("com.android.settings")
        
        # Use AI to navigate
        await agent.ai_action("点击WLAN设置")
        await agent.ai_action("滑动到底部")
        
        # Extract information
        wifi_list = await agent.ai_extract({
            "available_networks": [
                {"name": "网络名称", "security": "安全类型", "signal": "信号强度"}
            ]
        })
        print(f"可用WiFi网络: {wifi_list}")
        
        # Go back
        await agent.back()
        
        print("✅ Android automation completed successfully!")
        
    except Exception as e:
        print(f"❌ Android automation failed: {e}")


if __name__ == "__main__":
    asyncio.run(android_automation_example())
```

### 6. Playwright 平台示例
```python
import asyncio
from midscene import Agent
from midscene.web import PlaywrightWebPage


async def playwright_example():
    '''Playwright integration example'''
    print("🎭 Playwright Example")
    
    # Create Playwright page
    async with await PlaywrightWebPage.create(headless=False) as page:
        agent = Agent(page)
        
        # Navigate and interact
        await page.navigate_to("https://playwright.dev")
        
        # Use AI for navigation
        await agent.ai_action("点击文档链接")
        await agent.ai_action("搜索 'getting started'")
        
        # Extract page information
        page_info = await agent.ai_extract({
            "title": "页面标题",
            "description": "页面描述",
            "sections": ["主要章节列表"]
        })
        print(f"页面信息: {page_info}")
        
        print("✅ Playwright example completed!")


if __name__ == "__main__":
    asyncio.run(playwright_example())
```

### 7. iOS 平台示例（请严格参考以下结构与风格）
```python
{IOS_REFERENCE_SCRIPT}
```

### 8. iOS 专属配置文件（ios_config.py）
```python
{IOS_CONFIG_TEMPLATE}
```

### 9. requirements_ios.txt
```
{IOS_REQUIREMENTS}
```

### 10. iOS 运行说明
```bash
{IOS_RUN_INSTRUCTIONS}
```

### 11. iOS 主要特性
{IOS_FEATURE_HIGHLIGHTS}

### 12. 关键要求
- **禁止使用** `page.click()`, `page.fill()`, `page.locator()` 等 Playwright 原生 API
- **禁止使用** `driver.find_element()`, `driver.tap()` 等 Appium 原生 API
- **必须使用** `await agent.ai_action("操作描述")` 替代所有操作
- **必须使用** `await agent.ai_extract({...})` 进行数据提取（支持字典格式）
- **必须使用** `await agent.ai_assert("断言描述")` 进行断言验证
- **注意**：导航使用 `await page.navigate_to("URL")`（page 的方法），其他操作使用 agent 的方法

### 13. 错误处理
- 使用 try-except 捕获异常
- 失败时截图并保存到 allure 报告
- 记录详细日志

### 14. 智能等待
- Midscene 会自动处理等待，无需手动添加等待逻辑

### 15. 代码质量
- 代码结构清晰，易于维护
- 添加详细的中文注释（使用 `#` 注释）
- 使用 `print()` 输出关键步骤信息，如 `print("🌐 Web Automation Example")`
- 函数末尾使用 `print("✅ ... completed successfully!")` 表示成功完成

## 输出要求
1. **直接输出完整的 Python 代码，不要包含 markdown 代码块标记**
2. **所有平台**：必须导入 `import asyncio` 并使用 `async/await` 管理步骤；iOS 场景允许 `pytest.mark.asyncio` 与异步测试方法。
3. **所有平台**：每个测试用例函数名必须以 `test_` 开头且至少包含一条断言（如 `await agent.ai_assert("...")`），否则视为无效脚本。
4. **Web 平台必须包含** `from midscene import Agent` 和 `from midscene.web import SeleniumWebPage`（或 `PlaywrightWebPage`）
5. **Android 平台必须包含** `from midscene.android import AndroidAgent`
6. **iOS 平台必须包含** `from midscene.ios import IOSAgent`（以及示例中的辅助导入），并显式初始化 `IOSMyPageTest` 管理对象。
7. **Web 平台（Selenium）必须使用** `with SeleniumWebPage.create(headless=False) as page:` 创建页面
8. **Web 平台（Playwright）必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
9. **Android 平台必须使用** `agent = await AndroidAgent.create()` 创建代理
10. **iOS 平台必须使用** 示例中的 `pytest.fixture` 生命周期（`setup`）来管理设备连接，并通过 `setup.agent` 调用 `IOSAgent`
11. **导航使用** `await page.navigate_to("URL")`（Web）/ `await agent.launch_app("包名")`（Android）/ `await setup.agent.ai_action("点击某入口")`（iOS）
12. **所有操作必须使用** `await agent.ai_action()`, `await agent.ai_extract({...})`, `await agent.ai_assert()`（iOS 对应 `setup.agent`）
13. **Web/Android 平台**：每个场景一个 `async def` 函数，只包含与当前截图页面相关的操作，并在文件底部使用 `if __name__ == "__main__": asyncio.run(...)`；  
    **iOS 平台**：每个场景生成 `pytest` 测试类方法（参考 `TestIOSMyPage`），可结合 `pytest.mark.asyncio`，并保留 `test_run_all_ios_tests()` + `asyncio.run(main())` 总控示例。
14. **所有平台**：可使用 `print("✅ ... completed successfully!")` 输出执行状态，确保 Allure 步骤覆盖关键节点。
15. 所有平台代码都要可以在相应测试框架中直接运行，并严格依据场景/元素数据生成，不得杜撰 UI 或流程。
16. 所有平台禁止在类名、函数名或场景名中使用 `"unknown"` 或 `"场景1"` 等模糊命名：
    - 如果解析到的场景名为 `unknown` 或为空，必须根据页面标题 / OCR 文本生成有业务含义的名称，
      如 `"计划页面-今日目标"`、`"个人中心-我的计划-更改计划"` 等。
17. **必须严格按照** deepseek-ocr 和 gpt-4-vision-preview 解析并存储到 Neo4j、Redis、MySQL 的数据生成脚本，禁止自己猜想或添加不存在的元素。

请严格按照以上要求生成 midscene 格式的测试脚本："""
        
        return prompt
    
    def _clean_script(self, script: str) -> str:
        """清理脚本代码"""
        # 移除 markdown 代码块标记
        if script.startswith("```python"):
            script = script[9:]
        elif script.startswith("```"):
            script = script[3:]
        
        if script.endswith("```"):
            script = script[:-3]
        
        return script.strip()
    
    def _enhance_midscene_script(self, script: str, platform: str) -> str:
        """增强 midscene 脚本"""
        lines = script.splitlines()
        
        # 检查是否已包含 midscene 导入
        has_midscene_import = any("from midscene" in line or "import midscene" in line for line in lines)
        
        if not has_midscene_import:
            # 添加 midscene 导入
            import_block = ["try:"]
            
            if platform == "web":
                import_block.extend([
                    "    from midscene import Agent",
                    "    from midscene.web import SeleniumWebPage",
                ])
            elif platform == "android":
                import_block.extend([
                    "    from midscene.android import AndroidAgent",
                ])
            elif platform == "ios":
                # iOS 使用 midscene.ios SDK
                import_block.extend([
                    "    from midscene.ios import IOSAgent",
                ])
            else:
                # 默认使用 web
                import_block.extend([
                    "    from midscene import Agent",
                    "    from midscene.web import SeleniumWebPage",
                ])
            
            import_block.extend([
                "except ImportError:",
                "    import logging",
                "    logger = logging.getLogger(__name__)",
                "    logger.warning('midscene SDK not installed, please install: pip install midscene-python (and midscene-python-ios for iOS)')",
                "    Agent = None",
                "    SeleniumWebPage = None",
                "    AndroidAgent = None",
                "    IOSAgent = None",
                "    IOSDevice = None",
                ""
            ])
            
            # 找到最后一个 import 的位置
            last_import_idx = -1
            for idx, line in enumerate(lines):
                if line.strip().startswith("import ") or line.strip().startswith("from "):
                    last_import_idx = idx
            
            # 插入导入
            if last_import_idx >= 0:
                new_lines = lines[:last_import_idx + 1] + import_block + lines[last_import_idx + 1:]
            else:
                new_lines = import_block + [""] + lines
            
            script = "\n".join(new_lines)
        
        return script
    
    async def generate_by_interface(
        self,
        interface_analysis: Dict[str, Any],
        platform: str = "web"
    ) -> str:
        """
        以界面为单位生成测试脚本
        
        Args:
            interface_analysis: 单个界面的分析结果
            platform: 平台类型
            
        Returns:
            生成的测试脚本
        """
        try:
            # 构建单个界面的提示词
            prompt = self._build_single_interface_prompt(interface_analysis, platform)
            
            # 生成脚本
            script = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=4000,
                temperature=0.1
            )
            
            # 清理和增强
            script = self._clean_script(script)
            script = self._enhance_midscene_script(script, platform)
            
            return script
            
        except Exception as e:
            logger.error(f"Error generating interface script: {e}")
            return f"# Error generating script: {str(e)}"
    
    def _build_single_interface_prompt(
        self,
        interface_analysis: Dict[str, Any],
        platform: str
    ) -> str:
        """构建单个界面的提示词"""
        ocr_result = interface_analysis.get("ocr_result", {})
        vision_result = interface_analysis.get("vision_result", {})
        
        components = vision_result.get("components", [])
        interactions = vision_result.get("interactions", [])
        
        prompt = f"""请为以下{platform}界面生成基于 midscene-python 的自动化测试脚本。

**重要：必须使用 midscene-python 格式，禁止使用 Playwright 或 Appium 的原生 API！**

## 界面信息

**OCR文本:**
{ocr_result.get('full_text', '')[:500]}

**关键组件:**
"""
        for comp in components[:15]:
            prompt += f"- {comp.get('type')}: {comp.get('text', '')[:50]} (操作: {', '.join(comp.get('possible_actions', [])[:3])})\n"
        
        prompt += f"""
**交互建议:**
"""
        for interaction in interactions[:10]:
            prompt += f"- {interaction.get('type')}: {interaction.get('description', '')[:100]}\n"
        
        framework = "SeleniumWebPage" if platform == "web" else "AppiumPage"
        
        prompt += f"""
## 代码要求（必须严格遵守）

### 1. 必须使用的导入

**Web 平台（Selenium）：**
```python
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage
```

**Web 平台（Playwright）：**
```python
import asyncio
from midscene import Agent
from midscene.web import PlaywrightWebPage
```

**Android 平台：**
```python
import asyncio
from midscene.android import AndroidAgent
```

### 2. 必须使用的结构

**Web 平台（Selenium）：**
- **必须使用** `with SeleniumWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- **所有操作必须使用** `await agent.ai_action("操作描述")`
- **数据提取必须使用** `await agent.ai_extract({...})`（支持字典格式）
- **断言必须使用** `await agent.ai_assert("断言描述")`

**Web 平台（Playwright）：**
- **必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- 其他 API 与 Selenium 相同

**Android 平台：**
- **必须使用** `agent = await AndroidAgent.create()` 直接创建代理
- **启动应用使用** `await agent.launch_app("包名")`
- **所有操作必须使用** `await agent.ai_action("操作描述")`
- **数据提取必须使用** `await agent.ai_extract({...})`
- **返回使用** `await agent.back()`

### 3. 界面覆盖要求（单个截图）
- 本次只针对**当前这一张界面截图**生成脚本，脚本必须可以独立运行
- 必须覆盖该界面上所有可操作的UI组件：按钮、菜单、Tab、输入框、复选框、开关、列表项、分页控件等
- 对于支持多种交互方式的组件（点击、长按、左滑/右滑、滑动滚动、缩放等），需要使用多条 `await agent.ai_action("...")` 分别覆盖这些操作
- 对于列表/表格等可滚动区域，至少包含一次向下滚动操作（必要时包含向上滚动），例如：`await agent.ai_action("在道具列表中向下滑动")`
- 对于 Tab / 分页 / 轮播组件，需要依次切换并验证所有可见选项（例如“进行中/未开始/已结束”三个 Tab）
- 操作描述必须与 OCR 文本或组件描述保持一致，例如：OCR 文本为“Tag name”，则应写 `await agent.ai_action("在 Tag name 输入框中输入 '测试标签'")`

### 3. 完整示例（Web平台 - Selenium）
```python
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage

async def test_web_automation_example():
    print("🌐 Web Automation Example")
    
    with SeleniumWebPage.create(headless=False) as page:
        agent = Agent(page)
        await page.navigate_to("https://example.com")
        await agent.ai_action("点击登录按钮")
        await agent.ai_action("在用户名输入框输入 'demo@example.com'")
        await agent.ai_action("在密码输入框输入 'password123'")
        await agent.ai_action("点击提交按钮")
        user_info = await agent.ai_extract({
            "username": "用户名",
            "email": "邮箱地址",
            "last_login": "最后登录时间"
        })
        await agent.ai_assert("页面显示欢迎信息")
        print(f"提取的用户信息: {user_info}")
        print("✅ Web automation completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_web_automation_example())
```

### 4. Android 平台示例
```python
import asyncio
from midscene.android import AndroidAgent


async def test_android_automation_example():
    print("📱 Android Automation Example")
    
    try:
        # Create Android agent
        agent = await AndroidAgent.create()
        
        # Launch app
        await agent.launch_app("com.android.settings")
        
        # Use AI to navigate
        await agent.ai_action("点击WLAN设置")
        await agent.ai_action("滑动到底部")
        
        # Extract information
        wifi_list = await agent.ai_extract({
            "available_networks": [
                {"name": "网络名称", "security": "安全类型", "signal": "信号强度"}
            ]
        })
        print(f"可用WiFi网络: {wifi_list}")
        
        # Go back
        await agent.back()
        
        print("✅ Android automation completed successfully!")
        
    except Exception as e:
        print(f"❌ Android automation failed: {e}")


if __name__ == "__main__":
    asyncio.run(test_android_automation_example())
```

### 5. 禁止使用的 API
- **禁止使用** `page.click()`, `page.fill()`, `page.locator()` 等 Playwright 原生 API
- **禁止使用** `driver.find_element()`, `driver.tap()` 等 Appium 原生 API

## 输出要求（简洁高可靠）
1. 直接输出 Python 代码（无 Markdown），导入 `asyncio`。
2. Web 用 Playwright：`from midscene import Agent`，`from midscene.web import PlaywrightWebPage`，`async with await PlaywrightWebPage.create(headless=False) as page:`
3. Android：`from midscene.android import AndroidAgent`，`agent = await AndroidAgent.create()`；导航/启动 app 使用 `await agent.launch_app("包名")`。
4. 所有操作/断言仅用 `await agent.ai_action/ai_extract/ai_assert`。
5. 每个场景 = 一个 `test_...` 异步函数，至少一条断言；末尾 `if __name__ == "__main__": asyncio.run(...)`。
6. pytest+allure：`@pytest.mark.asyncio` + `@allure.suite/feature/story/title`，步骤用 `with allure.step("..."):`。
7. 场景命名基于截图/页面标题（`test_<screenshot_slug>`），禁止 `unknown/scene1`。
8. 数据驱动：`pytest.mark.parametrize` 或循环，当前参数写入 Allure。
9. 自动滚动/重试：未找到元素时上下/左右滚动 1~2 次再操作/断言。
10. 失败处理：try/except；失败截屏(`page.screenshot`或 midscene 截图) + `allure.attach`；必要时继续后续步骤。
11. 分布式：无全局可变状态，用例独立创建/销毁 agent/page，兼容 `pytest -n auto`/CI。
12. 轻量封装可内联：
```python
async def safe_action(agent, desc, retry=2, page=None):
    for i in range(retry):
        try: return await agent.ai_action(desc)
        except Exception:
            if page: await page.screenshot(path=f"fail_{i}.png")
            if i==retry-1: raise
            await asyncio.sleep(1)
async def safe_assert(agent, desc, retry=2, page=None):
    for i in range(retry):
        try: return await agent.ai_assert(desc)
        except Exception:
            if page: await page.screenshot(path=f"assert_fail_{i}.png")
            if i==retry-1: raise
            await asyncio.sleep(1)
```
13. 页面校验与自动跳转：用例开头可校验标题/关键元素；若不匹配，先用 `agent.ai_action` 组合“返回/关闭弹窗/点击入口/滚动查找”进入目标页面；仍失败时从首页开始遍历入口（通过 `agent.ai_action("返回首页")` + 逐项点击/滚动搜索）直至定位目标，再执行步骤。
14. 代码可直接运行。

### 示例模板（pytest + allure + midscene）
**Web (Playwright) 示例：**
```python
import asyncio, pytest, allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

@allure.suite("登录页")
@allure.feature("登录")
@allure.title("使用有效账号登录")
@pytest.mark.asyncio
async def test_login_page_valid():
    async with await PlaywrightWebPage.create(headless=False) as page:
        agent = Agent(page)
        await page.navigate_to("https://example.com/login")
        with allure.step("输入账号密码"):
            await agent.ai_action("在用户名输入框输入 'demo@example.com'")
            await agent.ai_action("在密码输入框输入 'password123'")
        with allure.step("点击登录并校验首页"):
            await agent.ai_action("点击登录按钮；如未看到按钮则向下滚动查找后再点击")
            await agent.ai_assert("页面显示欢迎信息")
        print("✅ Web login completed successfully!")

if __name__ == "__main__":
    asyncio.run(test_login_page_valid())
```

**Android 示例（含弹窗/滑动/断言）：**
```python
import asyncio, pytest, allure
from midscene.android import AndroidAgent

@allure.suite("首页")
@allure.feature("首屏操作")
@pytest.mark.asyncio
async def test_home_screen():
    agent = await AndroidAgent.create()
    await agent.launch_app("com.demo.app")
    with allure.step("处理权限和广告弹窗"):
        await agent.ai_action("点击允许按钮")
        await agent.ai_action("关闭广告弹窗")
    with allure.step("下滑到商品列表底部并断言展示"):
        await agent.ai_action("在商品列表向下滑动")
        await agent.ai_assert("列表显示商品卡片")
    with allure.step("左右滑动轮播图"):
        await agent.ai_action("在轮播区域向左滑动")
        await agent.ai_action("在轮播区域向右滑动")
    print("✅ Android home screen passed")

if __name__ == "__main__":
    asyncio.run(test_home_screen())
```

**数据驱动示例：**
```python
@pytest.mark.parametrize("username,password", [("user1","pwd1"), ("user2","pwd2")])
@pytest.mark.asyncio
async def test_login_ddt(username, password):
    with SeleniumWebPage.create(headless=False) as page:
        agent = Agent(page)
        await page.navigate_to("https://example.com/login")
        await agent.ai_action(f"在用户名输入框输入 '{username}'")
        await agent.ai_action(f"在密码输入框输入 '{password}'")
        await agent.ai_action("点击登录按钮")
        await agent.ai_assert("登录成功或出现错误提示")
        allure.attach(str({"username": username}), "params", allure.attachment_type.TEXT)
```

**iOS (IOSAgent) 关键能力参考：**
- 设备封装：`IOSDevice` 支持 `tap/long_press/drag/type_text/key_press/hotkey`
- 滚动与手势：`scroll_up/scroll_down/scroll_left/scroll_right`，`pull_down`（下拉刷新）、`pull_up`（上拉加载），`scroll_until_top/bottom/left/right`
- AI 操作：`IOSAgent.ai_tap("点击返回按钮")`、`ai_input("在手机号输入框输入", "138****8888")`、`ai_query("页面的主标题是什么")`
- 断言：使用 `await setup.agent.ai_assert("页面显示订单列表")`（或在同级封装中使用 ai_query/ai_action + assert 逻辑）
- 异常/弹窗处理：在用例步骤中显式添加 `ai_tap("点击允许")`、`ai_tap("关闭广告弹窗")`、`ai_tap("关闭崩溃提示")`

请严格按照以上要求生成 midscene 格式的测试脚本："""
        
        return prompt


# 创建全局实例
midscene_script_generator = MidsceneScriptGenerator()
