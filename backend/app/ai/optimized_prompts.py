"""
优化的DeepSeek提示词模板
精简化提示词，提供精炼的混合上下文
融合最佳实践案例的设计模式
"""
from typing import Dict, List, Any


def build_best_practice_prompt(
    scenario_name: str,
    scenario_description: str,
    platform: str,
    components: Dict[str, Any],
    page_flow: List[Dict],
    navigation_tree: str = None
) -> str:
    """
    构建基于最佳实践的脚本生成提示词

    Args:
        scenario_name: 场景名称
        scenario_description: 场景描述
        platform: 平台
        components: 组件分析结果（包含可操作组件、操作类型、唯一标识）
        page_flow: 页面流程
        navigation_tree: 导航树结构

    Returns:
        优化的提示词
    """

    framework = "playwright" if platform == "web" else "appium"

    # 提取关键组件信息
    interactive_components = components.get("可操作组件", {})
    operation_types = components.get("操作类型", {})
    unique_locators = components.get("唯一标识", {})
    data_regions = components.get("数据区域", [])

    # 构建组件摘要
    components_summary = _build_components_summary(
        interactive_components, operation_types, unique_locators
    )

    # 构建数据区域摘要
    data_regions_summary = _build_data_regions_summary(data_regions)

    # 构建页面流程
    flow_summary = " → ".join([p.get('title', 'Page') for p in page_flow[:5]])

    prompt = f"""生成{platform}平台自动化测试脚本（基于最佳实践）。

**场景**: {scenario_name}
**描述**: {scenario_description}
**页面流程**: {flow_summary}

{components_summary}

{data_regions_summary}

**架构要求**:
1. **页面对象模式 (POM)**:
   - 创建BasePage基类（包含通用功能）
   - 为每个页面创建独立的Page类
   - 定位器作为类属性定义

2. **智能元素定位**:
   - 优先使用XPath文本定位: `//span[text()='{{text}}']`
   - 备用contains定位: `//span[contains(text(),'{{text}}')]`
   - 使用Midscene AI定位: `await page.ai_action("点击{{element}}")`

3. **自动弹窗处理**:
   ```python
   async def handle_alert_if_present(self):
       self.page.on("dialog", lambda dialog: dialog.accept())
   ```

4. **智能断言**:
   - 基于页面状态验证
   - 基于业务逻辑验证
   - 失败时自动截图

5. **完整日志**:
   - 每个操作记录日志
   - 错误时记录详细信息

6. **Setup/Teardown**:
   - 每个测试从首页开始
   - 测试结束回到首页

**代码结构**:

```python
# ==================== pages/base_page.py ====================
import logging
from playwright.async_api import Page, expect
import allure

class BasePage:
    def __init__(self, page: Page):
        self.page = page
        self.logger = logging.getLogger(__name__)

    async def take_screenshot(self, name: str):
        screenshot = await self.page.screenshot()
        allure.attach(screenshot, name=name, attachment_type=allure.attachment_type.PNG)

    async def smart_wait_for_selector(self, selector: str, timeout: int = 10000) -> bool:
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception as e:
            self.logger.error(f"等待元素超时: {{selector}}, 错误: {{e}}")
            await self.take_screenshot(f"timeout_{{selector}}")
            return False

    async def navigate_to_homepage(self):
        await self.page.goto("/")
        await expect(self.page.locator("text=首页")).to_be_visible()

# ==================== pages/{scenario_name.lower()}_page.py ====================
from pages.base_page import BasePage
from playwright.async_api import expect
import allure

class {scenario_name.replace(' ', '')}Page(BasePage):
    # 定位器
{_generate_locators_code(unique_locators)}

    # 页面操作
{_generate_page_actions(interactive_components, operation_types)}

    # 页面验证
    @allure.step("验证页面加载成功")
    async def verify_page_loaded(self):
        await expect(self.page.locator(self.PAGE_TITLE)).to_be_visible()

# ==================== tests/test_{scenario_name.lower()}.py ====================
import pytest
import allure
from playwright.async_api import Page
from pages.{scenario_name.lower()}_page import {scenario_name.replace(' ', '')}Page

@allure.suite("{scenario_name}测试套件")
@allure.feature("{scenario_name}")
class Test{scenario_name.replace(' ', '')}:

    @pytest.fixture(autouse=True)
    async def setup(self, page: Page):
        self.page_obj = {scenario_name.replace(' ', '')}Page(page)
        await self.page_obj.navigate_to_homepage()
        yield
        await self.page_obj.navigate_to_homepage()

    @allure.story("{scenario_name}主流程")
    @allure.title("验证{scenario_name}功能")
    async def test_{scenario_name.lower().replace(' ', '_')}_flow(self):
        # TODO: 根据页面流程生成测试步骤
        pass
```

**特殊处理**:
- 表格操作: 使用智能滚动查找行
- 列表操作: 支持分页和滚动加载
- 弹窗处理: 自动接受/拒绝对话框
- 错误恢复: 失败时截图并记录详细日志

生成完整、可执行的测试脚本。
"""

    return prompt


def _build_components_summary(
    interactive_components: Dict,
    operation_types: Dict,
    unique_locators: Dict
) -> str:
    """构建组件摘要"""
    lines = ["**可操作组件分析**:"]

    for comp_type, items in interactive_components.items():
        if items:
            lines.append(f"\n{comp_type}:")
            for item in items[:5]:  # 只取前5个
                op_type = operation_types.get(comp_type, "interact")
                locator = unique_locators.get(item, {})
                if isinstance(locator, dict):
                    locator_str = locator.get("xpath", locator.get("text", item))
                else:
                    locator_str = item
                lines.append(f"  - {item} (操作: {op_type}, 定位: {locator_str})")

    return "\n".join(lines)


def _build_data_regions_summary(data_regions: List[Dict]) -> str:
    """构建数据区域摘要"""
    if not data_regions:
        return ""

    lines = ["**数据区域**:"]
    for region in data_regions:
        region_type = region.get("type", "unknown")
        scrollable = region.get("scrollable", False)
        lines.append(f"- {region_type}: 可滚动={scrollable}")

        if region_type == "table" and region.get("columns"):
            lines.append(f"  列: {', '.join(region['columns'][:5])}")

    return "\n".join(lines)


def _generate_locators_code(unique_locators: Dict) -> str:
    """生成定位器代码"""
    lines = []
    for name, locator_info in list(unique_locators.items())[:10]:  # 只取前10个
        if isinstance(locator_info, dict):
            locator = locator_info.get("xpath") or locator_info.get("text", name)
        else:
            locator = name

        var_name = name.upper().replace(" ", "_").replace("（", "_").replace("）", "")
        lines.append(f'    {var_name} = "{locator}"')

    return "\n".join(lines) if lines else "    # TODO: 添加定位器"


def _generate_page_actions(
    interactive_components: Dict,
    operation_types: Dict
) -> str:
    """生成页面操作方法"""
    lines = []

    for comp_type, items in interactive_components.items():
        op_type = operation_types.get(comp_type, "interact")

        for item in items[:3]:  # 每种类型只生成前3个
            method_name = item.lower().replace(" ", "_").replace("（", "_").replace("）", "")
            var_name = item.upper().replace(" ", "_").replace("（", "_").replace("）", "")

            if op_type == "click":
                lines.append(f'''    @allure.step("点击{item}")
    async def click_{method_name}(self):
        await self.smart_wait_for_selector(self.{var_name})
        await self.page.click(self.{var_name})
        await self.handle_alert_if_present()
''')
            elif op_type == "input":
                lines.append(f'''    @allure.step("输入{item}")
    async def input_{method_name}(self, text: str):
        await self.smart_wait_for_selector(self.{var_name})
        await self.page.fill(self.{var_name}, text)
''')

    return "\n".join(lines) if lines else "    # TODO: 添加页面操作方法"


def build_hybrid_midscene_prompt(
    scenario_name: str,
    scenario_description: str,
    platform: str,
    hybrid_locators: List[Any],
    page_transitions: List[Any],
    navigation_tree: str,
    components: Dict[str, Any]
) -> str:
    """
    构建混合Midscene提示词（传统定位 + AI定位 + Pytest + Allure）

    Args:
        scenario_name: 场景名称
        scenario_description: 场景描述
        platform: 平台
        hybrid_locators: 混合定位器列表
        page_transitions: 页面跳转列表
        navigation_tree: 导航树
        components: 组件分析结果

    Returns:
        完整的提示词
    """

    framework = "playwright" if platform == "web" else "appium"

    # 构建定位器摘要
    locators_summary = _build_locators_summary(hybrid_locators)

    # 构建导航流程
    navigation_summary = _build_navigation_summary(page_transitions)

    prompt = f"""生成{platform}平台自动化测试脚本（Pytest + Allure + Playwright + Midscene混合框架）。

**场景**: {scenario_name}
**描述**: {scenario_description}

**导航流程**:
{navigation_tree}

**混合定位策略**:
{locators_summary}

**页面跳转关系**:
{navigation_summary}

**框架要求**:

1. **测试框架**: Pytest + Allure + Playwright + Midscene
2. **定位策略**: 混合定位（传统定位器 + Midscene AI fallback）
3. **页面对象模式**: 清晰的POM结构
4. **完整的断言**: 每个步骤都有明确的验证点

**代码结构**:

```python
# ==================== conftest.py ====================
import pytest
import allure
from playwright.async_api import async_playwright
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

@pytest.fixture(scope="session")
async def browser():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=50)
        yield browser
        await browser.close()

@pytest.fixture(scope="function")
async def page(browser):
    context = await browser.new_context(
        viewport={{"width": 1920, "height": 1080}},
        locale="zh-CN"
    )
    page = await context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    yield page
    await context.close()

# ==================== pages/base_page.py ====================
import logging
from playwright.async_api import Page, expect
import allure

class BasePage:
    def __init__(self, page: Page, midscene_agent=None):
        self.page = page
        self.midscene_agent = midscene_agent
        self.logger = logging.getLogger(__name__)

    async def locate_element(self, primary_locator: str, fallback_locators: list = None,
                            midscene_description: str = None, timeout: int = 10000):
        \"\"\"混合定位策略\"\"\"
        # 1. 尝试主定位器
        try:
            element = self.page.locator(primary_locator)
            await element.wait_for(state="visible", timeout=timeout)
            self.logger.info(f"✅ 主定位器成功: {{primary_locator}}")
            return element
        except Exception as e:
            self.logger.warning(f"⚠️ 主定位器失败: {{primary_locator}}")

        # 2. 尝试备用定位器
        if fallback_locators:
            for fallback in fallback_locators:
                try:
                    element = self.page.locator(fallback)
                    await element.wait_for(state="visible", timeout=timeout // 2)
                    self.logger.info(f"✅ 备用定位器成功: {{fallback}}")
                    return element
                except:
                    continue

        # 3. 使用Midscene AI定位
        if midscene_description and self.midscene_agent:
            self.logger.info(f"🤖 使用Midscene AI: {{midscene_description}}")
            await self.midscene_agent.aiAction(midscene_description)
            return True

        raise Exception(f"无法定位元素: {{primary_locator}}")

    @allure.step("截图: {{name}}")
    async def take_screenshot(self, name: str):
        screenshot = await self.page.screenshot()
        allure.attach(screenshot, name=name, attachment_type=allure.attachment_type.PNG)

    @allure.step("导航到首页")
    async def navigate_to_homepage(self):
        await self.page.goto("{homepage_url}")
        await self.page.wait_for_load_state("networkidle")

# ==================== pages/{scenario_name.lower()}_page.py ====================
from pages.base_page import BasePage
import allure

class {scenario_name.replace(' ', '')}Page(BasePage):
    def __init__(self, page, midscene_agent=None):
        super().__init__(page, midscene_agent)

        # 定位器定义（混合策略）
{_generate_hybrid_locators_code(hybrid_locators)}

    # 页面操作
{_generate_hybrid_page_actions(page_transitions)}

    # 页面验证
{_generate_verification_methods(page_transitions)}

# ==================== tests/test_{scenario_name.lower()}.py ====================
import pytest
import allure
from playwright.async_api import Page
from pages.{scenario_name.lower()}_page import {scenario_name.replace(' ', '')}Page

@allure.suite("{scenario_name}测试套件")
@allure.feature("{scenario_name}")
class Test{scenario_name.replace(' ', '')}:

    @pytest.fixture(scope="function")
    async def setup(self, page: Page):
        # 初始化Midscene Agent（可选）
        midscene_agent = None
        try:
            from midscene import MidsceneAgent
        except ImportError:
            try:
                # 尝试从本地app.midscene导入
                from app.midscene import MidsceneAgent
            except ImportError:
                MidsceneAgent = None
        
        if MidsceneAgent:
            midscene_agent = MidsceneAgent(page, context="{scenario_description}")

        self.page_obj = {scenario_name.replace(' ', '')}Page(page, midscene_agent)
        await self.page_obj.navigate_to_homepage()
        yield self.page_obj
        await self.page_obj.navigate_to_homepage()

    @allure.story("{scenario_name}主流程")
    @allure.title("验证{scenario_name}完整流程")
    @allure.severity(allure.severity_level.CRITICAL)
    async def test_{scenario_name.lower().replace(' ', '_')}_flow(self, setup):
        \"\"\"
        测试{scenario_name}完整流程

        导航路径:
{navigation_tree}
        \"\"\"
        page_obj = setup

{_generate_test_steps(page_transitions)}
```

**关键特性**:
1. ✅ **混合定位**: 主定位器 → 备用定位器 → Midscene AI
2. ✅ **完整断言**: 每个步骤都有明确的验证点
3. ✅ **错误处理**: 失败时自动截图和日志
4. ✅ **Allure报告**: 详细的测试步骤和截图
5. ✅ **Setup/Teardown**: 首页开始和结束

生成完整、可执行的测试脚本。
"""

    return prompt


def _build_locators_summary(hybrid_locators: List) -> str:
    """构建定位器摘要"""
    lines = []
    for locator in hybrid_locators[:10]:  # 只取前10个
        lines.append(f"- {locator.element_name}:")
        lines.append(f"  主定位器: {locator.primary_value}")
        lines.append(f"  备用定位器: {len(locator.fallback_strategies)}个")
        lines.append(f"  Midscene AI: {locator.midscene_description}")
    return "\n".join(lines)


def _build_navigation_summary(page_transitions: List) -> str:
    """构建导航摘要"""
    lines = []
    for i, transition in enumerate(page_transitions, 1):
        lines.append(f"{i}. {transition.from_page} → {transition.to_page}")
        lines.append(f"   触发: {transition.trigger_action}")
        lines.append(f"   验证: {', '.join(transition.verification_points[:2])}")
    return "\n".join(lines)


def _generate_hybrid_locators_code(hybrid_locators: List) -> str:
    """生成混合定位器代码"""
    lines = []
    for locator in hybrid_locators[:10]:
        var_name = locator.element_name.upper().replace(" ", "_")
        fallback_list = [f'"{fb["value"]}"' for fb in locator.fallback_strategies[:-1]]

        lines.append(f"        # {locator.element_name}")
        lines.append(f"        self.{var_name}_PRIMARY = \"{locator.primary_value}\"")
        lines.append(f"        self.{var_name}_FALLBACKS = [{', '.join(fallback_list)}]")
        lines.append(f"        self.{var_name}_MIDSCENE = \"{locator.midscene_description}\"")
        lines.append("")

    return "\n".join(lines)


def _generate_hybrid_page_actions(page_transitions: List) -> str:
    """生成混合页面操作方法"""
    lines = []
    for transition in page_transitions:
        method_name = transition.trigger_action.replace("点击", "click_").replace("'", "").replace(" ", "_").lower()

        lines.append(f"    @allure.step(\"{transition.trigger_action}\")")
        lines.append(f"    async def {method_name}(self):")
        lines.append(f"        \"\"\"")
        lines.append(f"        {transition.trigger_action}")
        lines.append(f"        预期结果: {transition.expected_result}")
        lines.append(f"        \"\"\"")
        lines.append(f"        # TODO: 实现具体操作")
        lines.append(f"        await self.take_screenshot('{method_name}')")
        lines.append("")

    return "\n".join(lines)


def _generate_verification_methods(page_transitions: List) -> str:
    """生成验证方法"""
    lines = []
    for transition in page_transitions:
        method_name = f"verify_{transition.to_page.lower().replace(' ', '_')}_loaded"

        lines.append(f"    @allure.step(\"验证{transition.to_page}页面加载\")")
        lines.append(f"    async def {method_name}(self):")
        lines.append(f"        \"\"\"验证{transition.to_page}页面加载成功\"\"\"")
        for verification in transition.verification_points[:3]:
            lines.append(f"        # TODO: 验证 - {verification}")
        lines.append("")

    return "\n".join(lines)


def _generate_test_steps(page_transitions: List) -> str:
    """生成测试步骤代码"""
    lines = []
    for i, transition in enumerate(page_transitions, 1):
        lines.append(f"        # 步骤{i}: {transition.trigger_action}")
        lines.append(f"        with allure.step(\"{transition.trigger_action}\"):")
        lines.append(f"            # TODO: 执行操作")
        lines.append(f"            await page_obj.take_screenshot('step_{i}')")
        lines.append("")

        lines.append(f"        # 验证步骤{i}结果")
        lines.append(f"        with allure.step(\"验证{transition.expected_result}\"):")
        for verification in transition.verification_points[:2]:
            lines.append(f"            # TODO: 验证 - {verification}")
        lines.append("")

    return "\n".join(lines)


def build_optimized_script_prompt(
    scenario_name: str,
    scenario_description: str,
    platform: str,
    key_elements: list,
    page_flow: list,
    max_elements: int = 10
) -> str:
    """
    构建优化的脚本生成提示词
    
    Args:
        scenario_name: 场景名称
        scenario_description: 场景描述
        platform: 平台（web/android/ios）
        key_elements: 关键元素列表
        page_flow: 页面流程
        max_elements: 最多包含的元素数量
    
    Returns:
        优化的提示词
    """
    
    # 确定测试框架
    framework = "playwright" if platform == "web" else "appium"
    
    # 精简元素列表（只取最重要的）
    elements_str = "\n".join([
        f"- {elem.get('type', 'element')}: {elem.get('text', elem.get('description', 'N/A'))}"
        for elem in key_elements[:max_elements]
    ])
    
    # 精简页面流程
    flow_str = " → ".join([page.get('title', 'Page') for page in page_flow[:5]])
    
    prompt = f"""生成{platform}平台自动化测试脚本。

**场景**: {scenario_name}
**描述**: {scenario_description}
**流程**: {flow_str}

**关键元素**:
{elements_str}

**要求**:
1. 使用pytest + allure + {framework}
2. 使用Midscene进行元素定位: `await page.ai_action("点击登录按钮")`
3. 每个场景从首页开始，首页结束
4. 包含智能等待和错误处理
5. 添加智能断言和出错截图
6. 支持列表滚动和无文本界面操作

**模板结构**:
```python
import pytest
import allure
from playwright.async_api import async_playwright  # or appium

@pytest.fixture(autouse=True)
async def setup_teardown(page):
    # 返回首页
    await page.goto("首页URL")
    yield
    # 测试后返回首页
    await page.goto("首页URL")

@allure.feature("{scenario_name}")
@allure.story("场景测试")
async def test_{scenario_name.lower().replace(' ', '_')}(page):
    try:
        # 步骤1: ...
        await page.ai_action("操作描述")
        allure.attach(await page.screenshot(), name="step1", attachment_type=allure.attachment_type.PNG)
        
        # 智能断言
        assert await page.ai_query("是否显示预期内容")
        
    except Exception as e:
        allure.attach(await page.screenshot(), name="error", attachment_type=allure.attachment_type.PNG)
        raise
```

生成简洁、可执行的测试脚本。
"""
    
    return prompt


def build_enhanced_script_prompt_with_patterns(
    scenario_name: str,
    scenario_description: str,
    platform: str,
    key_elements: list,
    page_flow: list,
    include_patterns: dict = None
) -> str:
    """
    构建包含项目已有模式的增强提示词
    
    Args:
        scenario_name: 场景名称
        scenario_description: 场景描述
        platform: 平台
        key_elements: 关键元素
        page_flow: 页面流程
        include_patterns: 要包含的模式（智能断言、滚动、错误处理等）
    
    Returns:
        增强的提示词
    """
    
    include_patterns = include_patterns or {}
    
    base_prompt = build_optimized_script_prompt(
        scenario_name, scenario_description, platform, key_elements, page_flow
    )
    
    # 添加智能断言模式
    if include_patterns.get('intelligent_assertion'):
        base_prompt += """

**智能断言模式**:
```python
from app.core.intelligent_assertion import intelligent_assertion_engine

# 文本存在断言
result = await intelligent_assertion_engine.smart_assert(
    context={'platform': platform, 'page': page},
    expected_outcome='显示登录成功',
    actual_state={'screenshot': screenshot_path}
)
assert result['passed'], result['message']
```
"""
    
    # 添加智能滚动模式
    if include_patterns.get('smart_scroll'):
        base_prompt += """

**智能滚动模式**:
```python
from app.core.smart_scroll_handler import smart_scroll_handler

# 滚动查找元素
found = await smart_scroll_handler.intelligent_scroll(
    platform_handler=page,
    target_element="目标元素描述",
    scroll_direction="down",
    max_attempts=10
)
```
"""
    
    # 添加错误处理模式
    if include_patterns.get('exception_handling'):
        base_prompt += """

**错误处理模式**:
```python
from app.core.exception_handler import exception_handler

# 监控和处理异常
result = await exception_handler.monitor_and_handle_exceptions(
    platform_handler=page,
    current_operation=lambda: page.click("button")
)
```
"""
    
    # 添加首页恢复模式
    if include_patterns.get('home_recovery'):
        base_prompt += """

**首页恢复模式**:
```python
from app.core.home_page_recovery import home_page_recovery

# 确保在首页
await home_page_recovery.ensure_at_homepage(page, platform)

# 测试后恢复
await home_page_recovery.recover_to_homepage(page, platform)
```
"""
    
    return base_prompt


def build_minimal_context_prompt(
    scenario_name: str,
    platform: str,
    action_sequence: list
) -> str:
    """
    构建最小化上下文提示词（用于快速生成）
    
    Args:
        scenario_name: 场景名称
        platform: 平台
        action_sequence: 操作序列
    
    Returns:
        最小化提示词
    """
    
    actions_str = "\n".join([
        f"{i+1}. {action}" for i, action in enumerate(action_sequence[:8])
    ])
    
    framework = "playwright" if platform == "web" else "appium"
    
    prompt = f"""生成{platform}测试脚本（pytest+allure+{framework}）。

场景: {scenario_name}

操作:
{actions_str}

要求: Midscene定位、智能等待、错误截图、首页开始结束。

生成简洁代码。
"""
    
    return prompt

