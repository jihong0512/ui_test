"""
基于最佳实践的测试脚本模板
融合示例案例的优秀设计模式
"""

# ==================== 基础页面类模板 ====================
BASE_PAGE_TEMPLATE = '''"""
基础页面类 - 包含所有页面的通用功能
"""
import logging
from playwright.async_api import Page, expect
import allure
from typing import Optional

class BasePage:
    """基础页面类"""
    
    def __init__(self, page: Page):
        self.page = page
        self.logger = logging.getLogger(__name__)
    
    async def take_screenshot(self, name: str):
        """截图并附加到Allure报告"""
        screenshot = await self.page.screenshot()
        allure.attach(
            screenshot, 
            name=name, 
            attachment_type=allure.attachment_type.PNG
        )
        self.logger.info(f"截图已保存: {name}")
    
    async def smart_wait_for_selector(
        self, 
        selector: str, 
        timeout: int = 10000
    ) -> bool:
        """智能等待元素"""
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            self.logger.info(f"元素已找到: {selector}")
            return True
        except Exception as e:
            self.logger.error(f"等待元素超时: {selector}, 错误: {e}")
            await self.take_screenshot(f"timeout_{selector.replace('/', '_')}")
            return False
    
    async def handle_alert_if_present(self):
        """自动处理弹窗"""
        try:
            self.page.on("dialog", lambda dialog: dialog.accept())
            self.logger.info("弹窗处理器已设置")
        except Exception as e:
            self.logger.debug(f"无弹窗出现: {e}")
    
    async def navigate_to_homepage(self):
        """回到首页"""
        await self.page.goto("{homepage_url}")
        await expect(self.page.locator("{homepage_identifier}")).to_be_visible()
        self.logger.info("已返回首页")
    
    async def smart_scroll_to_element(self, selector: str, max_attempts: int = 10):
        """智能滚动查找元素"""
        for attempt in range(max_attempts):
            try:
                element = self.page.locator(selector)
                if await element.is_visible():
                    await element.scroll_into_view_if_needed()
                    self.logger.info(f"元素已滚动到视图: {selector}")
                    return True
                
                # 向下滚动
                await self.page.evaluate("window.scrollBy(0, 300)")
                await self.page.wait_for_timeout(500)
            except Exception as e:
                self.logger.warning(f"滚动尝试 {attempt + 1}/{max_attempts} 失败: {e}")
        
        self.logger.error(f"滚动查找元素失败: {selector}")
        await self.take_screenshot(f"scroll_failed_{selector.replace('/', '_')}")
        return False
    
    async def smart_assert(
        self, 
        condition: bool, 
        message: str, 
        screenshot_name: Optional[str] = None
    ):
        """智能断言 - 失败时自动截图"""
        if not condition:
            if screenshot_name:
                await self.take_screenshot(screenshot_name)
            self.logger.error(f"断言失败: {message}")
            raise AssertionError(message)
        self.logger.info(f"断言通过: {message}")
'''

# ==================== 页面对象模板 ====================
PAGE_OBJECT_TEMPLATE = '''"""
{page_name}页面对象
"""
from pages.base_page import BasePage
from playwright.async_api import expect
import allure

class {page_class_name}(BasePage):
    """
    {page_description}
    """
    
    # ==================== 定位器 ====================
{locators}
    
    # ==================== 页面操作 ====================
{page_actions}
    
    # ==================== 页面验证 ====================
{page_verifications}
'''

# ==================== 测试用例模板 ====================
TEST_CASE_TEMPLATE = '''"""
{test_suite_name}测试套件
"""
import pytest
import allure
from playwright.async_api import Page
from pages.{page_module} import {page_class}

@allure.suite("{test_suite_name}")
@allure.feature("{feature_name}")
class Test{test_class_name}:
    """
    {test_description}
    """
    
    @pytest.fixture(autouse=True)
    async def setup(self, page: Page):
        """测试前置 - 初始化页面对象并回到首页"""
        self.page_obj = {page_class}(page)
        await self.page_obj.navigate_to_homepage()
        yield
        # 测试后置 - 回到首页
        await self.page_obj.navigate_to_homepage()
    
{test_methods}
'''

# ==================== 单个测试方法模板 ====================
TEST_METHOD_TEMPLATE = '''    @allure.story("{story_name}")
    @allure.title("{test_title}")
    async def test_{test_method_name}(self):
        """
        {test_description}
        """
{test_steps}
'''

# ==================== 测试步骤模板 ====================
TEST_STEP_TEMPLATE = '''        with allure.step("{step_description}"):
            {step_code}
            await self.page_obj.take_screenshot("{screenshot_name}")
'''

# ==================== Conftest配置模板 ====================
CONFTEST_TEMPLATE = '''"""
Pytest配置文件
"""
import pytest
import allure
from playwright.async_api import async_playwright
import logging
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('test_execution.log'),
        logging.StreamHandler()
    ]
)

@pytest.fixture(scope="session")
async def browser():
    """浏览器会话级fixture"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless={headless},  # CI/CD环境设置为True
            slow_mo=50  # 放慢操作速度，便于观察
        )
        yield browser
        await browser.close()

@pytest.fixture(scope="function")
async def page(browser):
    """页面函数级fixture - 每个测试独立的页面"""
    context = await browser.new_context(
        viewport={"width": 1920, "height": 1080},
        locale="zh-CN",
        timezone_id="Asia/Shanghai"
    )
    
    page = await context.new_page()
    
    # 设置失败自动截图
    async def save_screenshot_on_failure(error):
        try:
            screenshot = await page.screenshot()
            allure.attach(
                screenshot,
                name=f"failure_{page.url.split('/')[-1]}",
                attachment_type=allure.attachment_type.PNG
            )
        except Exception as e:
            logging.error(f"截图失败: {e}")
    
    page.on("pageerror", save_screenshot_on_failure)
    
    # 自动处理弹窗
    page.on("dialog", lambda dialog: dialog.accept())
    
    yield page
    
    await context.close()

@pytest.fixture(scope="session", autouse=True)
def test_environment():
    """设置测试环境信息"""
    allure.environment(
        platform="{platform}",
        browser="Chromium",
        base_url="{base_url}"
    )
'''

# ==================== 完整流程测试模板 ====================
COMPLETE_FLOW_TEMPLATE = '''"""
{flow_name}完整流程测试
从首页开始，经过多个页面，最后回到首页
"""
import pytest
import allure
from playwright.async_api import Page
{page_imports}

@allure.suite("{flow_name}测试套件")
@allure.feature("{flow_name}完整流程")
class Test{flow_class_name}:
    """
    {flow_description}
    """
    
    @pytest.fixture(autouse=True)
    async def setup(self, page: Page):
        """初始化所有页面对象"""
{page_initializations}
        # 回到首页
        await self.homepage.navigate_to_homepage()
        yield
        # 测试结束后回到首页
        await self.homepage.navigate_to_homepage()
    
    @allure.story("{flow_name}导航流程")
    @allure.title("验证{flow_name}的完整导航路径")
    async def test_{flow_method_name}_navigation(self):
        """
        测试完整的导航流程：
{flow_steps_description}
        """
{flow_test_steps}
'''


def generate_locator_code(locators: dict, platform: str) -> str:
    """生成定位器代码"""
    lines = []
    for name, locator_info in locators.items():
        if isinstance(locator_info, dict):
            # 使用最优定位策略
            if platform == "web":
                locator = locator_info.get("xpath") or locator_info.get("css") or locator_info.get("text")
            else:
                locator = locator_info.get("text") or locator_info.get("accessibility_id")
            
            var_name = name.upper().replace(" ", "_").replace("（", "_").replace("）", "")
            lines.append(f'    {var_name} = "{locator}"')
    
    return "\n".join(lines)


def generate_page_action(action_name: str, locator_var: str, action_type: str) -> str:
    """生成页面操作方法"""
    method_name = action_name.lower().replace(" ", "_")
    
    if action_type == "click":
        return f'''    @allure.step("{action_name}")
    async def {method_name}(self):
        """点击{action_name}"""
        await self.smart_wait_for_selector(self.{locator_var})
        await self.page.click(self.{locator_var})
        await self.handle_alert_if_present()
        self.logger.info("已点击: {action_name}")
'''
    elif action_type == "input":
        return f'''    @allure.step("输入{action_name}")
    async def input_{method_name}(self, text: str):
        """在{action_name}中输入文本"""
        await self.smart_wait_for_selector(self.{locator_var})
        await self.page.fill(self.{locator_var}, text)
        self.logger.info(f"已输入: {{text}} 到 {action_name}")
'''
    else:
        return f'''    @allure.step("{action_name}")
    async def {method_name}(self):
        """操作{action_name}"""
        await self.smart_wait_for_selector(self.{locator_var})
        # TODO: 实现具体操作
        self.logger.info("已操作: {action_name}")
'''

