"""
Pytest + Allure + Midscene 测试模板
结合传统定位和AI定位的完整测试框架
"""

# ==================== 基础页面类模板（混合定位） ====================
HYBRID_BASE_PAGE_TEMPLATE = '''"""
基础页面类 - 混合定位策略（传统定位 + Midscene AI）
"""
import logging
from playwright.async_api import Page, expect
import allure
from typing import Optional, Dict, Any
import asyncio

class BasePage:
    """基础页面类 - 支持混合定位策略"""
    
    def __init__(self, page: Page, midscene_agent=None):
        self.page = page
        self.midscene_agent = midscene_agent
        self.logger = logging.getLogger(__name__)
        self.screenshot_count = 0
    
    async def locate_element(
        self, 
        primary_locator: str,
        fallback_locators: list = None,
        midscene_description: str = None,
        timeout: int = 10000
    ):
        """
        混合定位策略：先尝试传统定位，失败后使用Midscene AI
        
        Args:
            primary_locator: 主定位器（XPath、CSS、Text等）
            fallback_locators: 备用定位器列表
            midscene_description: Midscene AI描述
            timeout: 超时时间
        
        Returns:
            定位到的元素
        """
        # 1. 尝试主定位器
        try:
            element = self.page.locator(primary_locator)
            await element.wait_for(state="visible", timeout=timeout)
            self.logger.info(f"✅ 主定位器成功: {primary_locator}")
            return element
        except Exception as e:
            self.logger.warning(f"⚠️ 主定位器失败: {primary_locator}, 错误: {e}")
        
        # 2. 尝试备用定位器
        if fallback_locators:
            for fallback in fallback_locators:
                try:
                    element = self.page.locator(fallback)
                    await element.wait_for(state="visible", timeout=timeout // 2)
                    self.logger.info(f"✅ 备用定位器成功: {fallback}")
                    return element
                except Exception as e:
                    self.logger.warning(f"⚠️ 备用定位器失败: {fallback}")
                    continue
        
        # 3. 最后尝试Midscene AI定位
        if midscene_description and self.midscene_agent:
            try:
                self.logger.info(f"🤖 使用Midscene AI定位: {midscene_description}")
                await self.midscene_agent.aiAction(midscene_description)
                return True
            except Exception as e:
                self.logger.error(f"❌ Midscene AI定位失败: {e}")
        
        # 4. 所有策略都失败
        await self.take_screenshot(f"locate_failed_{primary_locator}")
        raise Exception(f"无法定位元素: {primary_locator}")
    
    @allure.step("截图: {name}")
    async def take_screenshot(self, name: str):
        """截图并附加到Allure报告"""
        self.screenshot_count += 1
        screenshot = await self.page.screenshot()
        allure.attach(
            screenshot,
            name=f"{name}_{self.screenshot_count}",
            attachment_type=allure.attachment_type.PNG
        )
        self.logger.info(f"📸 截图已保存: {name}")
    
    @allure.step("智能等待: {condition}")
    async def smart_wait(self, condition: str, timeout: int = 30000):
        """智能等待 - 结合传统等待和AI等待"""
        try:
            # 先尝试传统等待
            if "visible" in condition.lower():
                locator = condition.split("visible")[0].strip()
                await self.page.wait_for_selector(locator, state="visible", timeout=timeout)
            else:
                # 使用Midscene AI等待
                if self.midscene_agent:
                    await self.midscene_agent.aiWaitFor(condition, timeout=timeout)
            
            self.logger.info(f"✅ 等待成功: {condition}")
        except Exception as e:
            self.logger.error(f"❌ 等待失败: {condition}, 错误: {e}")
            await self.take_screenshot(f"wait_failed_{condition}")
            raise
    
    @allure.step("智能断言: {assertion}")
    async def smart_assert(self, assertion: str, expected_value: Any = None):
        """智能断言 - 结合传统断言和AI断言"""
        try:
            if expected_value is not None:
                # 传统断言
                assert expected_value, assertion
                self.logger.info(f"✅ 断言通过: {assertion}")
            else:
                # 使用Midscene AI断言
                if self.midscene_agent:
                    result = await self.midscene_agent.aiAssert(assertion)
                    assert result, f"AI断言失败: {assertion}"
                    self.logger.info(f"✅ AI断言通过: {assertion}")
        except AssertionError as e:
            self.logger.error(f"❌ 断言失败: {assertion}")
            await self.take_screenshot(f"assert_failed_{assertion}")
            raise
    
    @allure.step("导航到首页")
    async def navigate_to_homepage(self):
        """导航回首页"""
        try:
            # 先尝试传统方式
            await self.page.goto("{homepage_url}")
            await self.page.wait_for_load_state("networkidle")
        except Exception as e:
            # 使用Midscene AI导航
            if self.midscene_agent:
                await self.midscene_agent.aiAction("返回首页或仪表板")
        
        await self.smart_wait("首页元素可见")
        self.logger.info("🏠 已返回首页")
    
    @allure.step("处理弹窗")
    async def handle_popups(self):
        """自动处理弹窗"""
        # 设置对话框处理器
        self.page.on("dialog", lambda dialog: dialog.accept())
        
        # 使用Midscene处理其他类型的弹窗
        if self.midscene_agent:
            await self.midscene_agent.aiAction("如果有弹窗、确认框或权限请求，自动处理它们")
'''

# ==================== 页面对象模板（混合定位） ====================
HYBRID_PAGE_OBJECT_TEMPLATE = '''"""
{page_name}页面对象 - 混合定位策略
"""
from pages.base_page import BasePage
from playwright.async_api import expect
import allure

class {page_class_name}(BasePage):
    """
    {page_description}
    
    定位策略：
    1. 优先使用传统定位器（XPath、CSS、Text）
    2. 备用定位器作为fallback
    3. Midscene AI作为最后的fallback
    """
    
    def __init__(self, page, midscene_agent=None):
        super().__init__(page, midscene_agent)
        
        # ==================== 定位器定义 ====================
{locator_definitions}
    
    # ==================== 页面操作 ====================
{page_actions}
    
    # ==================== 页面验证 ====================
{page_verifications}
'''

# ==================== 定位器定义模板 ====================
LOCATOR_DEFINITION_TEMPLATE = '''        # {element_name}
        self.{var_name}_primary = "{primary_locator}"
        self.{var_name}_fallbacks = {fallback_locators}
        self.{var_name}_midscene = "{midscene_description}"
'''

# ==================== 页面操作模板 ====================
PAGE_ACTION_TEMPLATE = '''    @allure.step("{action_description}")
    async def {method_name}(self{params}):
        """
        {action_description}
        
        定位策略：
        1. 主定位器: {primary_locator}
        2. 备用定位器: {fallback_count}个
        3. Midscene AI: {midscene_description}
        """
        element = await self.locate_element(
            primary_locator=self.{var_name}_primary,
            fallback_locators=self.{var_name}_fallbacks,
            midscene_description=self.{var_name}_midscene
        )
        
{action_code}
        
        await self.take_screenshot("{screenshot_name}")
        self.logger.info("✅ {action_description}完成")
'''

# ==================== Pytest测试用例模板 ====================
PYTEST_TEST_CASE_TEMPLATE = '''"""
{test_suite_name}测试套件
"""
import pytest
import allure
from playwright.async_api import Page, async_playwright
from pages.{page_module} import {page_class}
import asyncio

@allure.suite("{test_suite_name}")
@allure.feature("{feature_name}")
class Test{test_class_name}:
    """
    {test_description}
    
    测试框架：Pytest + Allure + Playwright + Midscene
    定位策略：混合定位（传统 + AI）
    """
    
    @pytest.fixture(scope="function")
    async def setup(self, page: Page):
        """测试前置 - 初始化页面对象和Midscene Agent"""
        # 初始化Midscene Agent（如果可用）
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
            midscene_agent = MidsceneAgent(page, context="{midscene_context}")
        
        # 初始化页面对象
        self.page_obj = {page_class}(page, midscene_agent)
        
        # 导航到首页
        await self.page_obj.navigate_to_homepage()
        
        yield self.page_obj
        
        # 测试后置 - 回到首页
        await self.page_obj.navigate_to_homepage()
    
{test_methods}
'''

# ==================== 单个测试方法模板 ====================
PYTEST_TEST_METHOD_TEMPLATE = '''    @allure.story("{story_name}")
    @allure.title("{test_title}")
    @allure.description("{test_description}")
    @allure.severity(allure.severity_level.{severity})
    async def test_{test_method_name}(self, setup):
        """
        {test_description}
        
        测试步骤：
{test_steps_description}
        """
        page_obj = setup
        
{test_steps_code}
'''

# ==================== Conftest配置模板 ====================
PYTEST_CONFTEST_TEMPLATE = '''"""
Pytest配置文件 - 支持Playwright和Midscene
"""
import pytest
import allure
from playwright.async_api import async_playwright
import logging
import os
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
def event_loop():
    """创建事件循环"""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def browser():
    """浏览器会话级fixture"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless={headless},
            slow_mo=50,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        yield browser
        await browser.close()

@pytest.fixture(scope="function")
async def page(browser):
    """页面函数级fixture"""
    context = await browser.new_context(
        viewport={{"width": 1920, "height": 1080}},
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
                name=f"failure_{{page.url.split('/')[-1]}}",
                attachment_type=allure.attachment_type.PNG
            )
        except Exception as e:
            logging.error(f"截图失败: {{e}}")
    
    page.on("pageerror", save_screenshot_on_failure)
    page.on("dialog", lambda dialog: dialog.accept())
    
    yield page
    
    await context.close()

@pytest.fixture(scope="session", autouse=True)
def configure_allure():
    """配置Allure环境信息"""
    allure.environment(
        platform="{platform}",
        browser="Chromium",
        base_url="{base_url}",
        framework="Pytest + Playwright + Midscene"
    )
'''


def generate_hybrid_locator_code(hybrid_locator) -> str:
    """生成混合定位器代码"""
    var_name = hybrid_locator.element_name.upper().replace(" ", "_")
    
    fallback_list = [f'"{fb["value"]}"' for fb in hybrid_locator.fallback_strategies[:-1]]  # 排除Midscene
    
    return LOCATOR_DEFINITION_TEMPLATE.format(
        element_name=hybrid_locator.element_name,
        var_name=var_name,
        primary_locator=hybrid_locator.primary_value,
        fallback_locators=f"[{', '.join(fallback_list)}]",
        midscene_description=hybrid_locator.midscene_description
    )

