"""
测试脚本模板库
提供各种场景的测试脚本模板
"""
from typing import Optional


# Web登录测试模板
WEB_LOGIN_TEMPLATE = '''
import pytest
import allure
from playwright.sync_api import Page, expect

class TestLogin:
    """登录功能测试"""
    
    @allure.story("用户登录")
    @pytest.mark.parametrize("username,password,expected", [
        ("{username}", "{password}", True),
        ("wrong_user", "wrong_pass", False)
    ])
    def test_login(self, page: Page, username, password, expected):
        """测试登录功能"""
        with allure.step("访问登录页面"):
            page.goto("{login_url}")
            
        with allure.step("输入用户名"):
            page.fill("{username_selector}", username)
            
        with allure.step("输入密码"):
            page.fill("{password_selector}", password)
            
        with allure.step("点击登录按钮"):
            page.click("{login_button_selector}")
            page.wait_for_load_state("networkidle")
            
        with allure.step("验证登录结果"):
            if expected:
                expect(page.locator("{success_selector}")).to_be_visible()
            else:
                expect(page.locator("{error_selector}")).to_be_visible()
                
        with allure.step("截图保存"):
            allure.attach(
                page.screenshot(),
                name=f"login_{{username}}",
                attachment_type=allure.attachment_type.PNG
            )
'''

# Web表单测试模板
WEB_FORM_TEMPLATE = '''
import pytest
import allure
from playwright.sync_api import Page, expect

class TestForm:
    """表单功能测试"""
    
    @allure.story("表单提交")
    def test_form_submission(self, page: Page):
        """测试表单提交功能"""
        with allure.step("访问表单页面"):
            page.goto("{form_url}")
            
        with allure.step("填写表单"):
            {form_fill_steps}
            
        with allure.step("提交表单"):
            page.click("{submit_button_selector}")
            page.wait_for_load_state("networkidle")
            
        with allure.step("验证提交结果"):
            expect(page.locator("{success_message_selector}")).to_be_visible()
            
        with allure.step("截图保存"):
            allure.attach(
                page.screenshot(),
                name="form_submission",
                attachment_type=allure.attachment_type.PNG
            )
'''

# Android登录测试模板
ANDROID_LOGIN_TEMPLATE = '''
import pytest
import allure
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestAndroidLogin:
    """Android登录功能测试"""
    
    @pytest.fixture(scope="class")
    def driver(self):
        """初始化Appium driver"""
        desired_caps = {{
            'platformName': 'Android',
            'deviceName': 'Android Emulator',
            'appPackage': '{app_package}',
            'appActivity': '{app_activity}',
            'automationName': 'UiAutomator2',
            'noReset': False
        }}
        
        driver = webdriver.Remote('http://localhost:4723/wd/hub', desired_caps)
        yield driver
        driver.quit()
    
    @allure.story("用户登录")
    @pytest.mark.parametrize("username,password,expected", [
        ("{username}", "{password}", True),
        ("wrong_user", "wrong_pass", False)
    ])
    def test_login(self, driver, username, password, expected):
        """测试登录功能"""
        with allure.step("等待登录页面加载"):
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((AppiumBy.ID, "{username_id}"))
            )
            
        with allure.step("输入用户名"):
            username_field = driver.find_element(AppiumBy.ID, "{username_id}")
            username_field.send_keys(username)
            
        with allure.step("输入密码"):
            password_field = driver.find_element(AppiumBy.ID, "{password_id}")
            password_field.send_keys(password)
            
        with allure.step("点击登录按钮"):
            login_button = driver.find_element(AppiumBy.ID, "{login_button_id}")
            login_button.click()
            
        with allure.step("验证登录结果"):
            if expected:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((AppiumBy.ID, "{success_element_id}"))
                )
            else:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((AppiumBy.ID, "{error_element_id}"))
                )
                
        with allure.step("截图保存"):
            screenshot = driver.get_screenshot_as_png()
            allure.attach(
                screenshot,
                name=f"login_{{username}}",
                attachment_type=allure.attachment_type.PNG
            )
'''

# Web搜索测试模板
WEB_SEARCH_TEMPLATE = '''
import pytest
import allure
from playwright.sync_api import Page, expect

class TestSearch:
    """搜索功能测试"""
    
    @allure.story("搜索功能")
    @pytest.mark.parametrize("keyword,expected_results", [
        ("测试关键词", True),
        ("不存在的关键词", False)
    ])
    def test_search(self, page: Page, keyword, expected_results):
        """测试搜索功能"""
        with allure.step("访问搜索页面"):
            page.goto("{search_url}")
            
        with allure.step("输入搜索关键词"):
            page.fill("{search_input_selector}", keyword)
            
        with allure.step("点击搜索按钮"):
            page.click("{search_button_selector}")
            page.wait_for_load_state("networkidle")
            
        with allure.step("验证搜索结果"):
            if expected_results:
                expect(page.locator("{results_selector}")).to_be_visible()
            else:
                expect(page.locator("{no_results_selector}")).to_be_visible()
                
        with allure.step("截图保存"):
            allure.attach(
                page.screenshot(),
                name=f"search_{{keyword}}",
                attachment_type=allure.attachment_type.PNG
            )
'''

# Android列表测试模板
ANDROID_LIST_TEMPLATE = '''
import pytest
import allure
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestAndroidList:
    """Android列表功能测试"""
    
    @pytest.fixture(scope="class")
    def driver(self):
        """初始化Appium driver"""
        desired_caps = {{
            'platformName': 'Android',
            'deviceName': 'Android Emulator',
            'appPackage': '{app_package}',
            'appActivity': '{app_activity}',
            'automationName': 'UiAutomator2'
        }}
        
        driver = webdriver.Remote('http://localhost:4723/wd/hub', desired_caps)
        yield driver
        driver.quit()
    
    @allure.story("列表滚动")
    def test_list_scroll(self, driver):
        """测试列表滚动功能"""
        with allure.step("等待列表加载"):
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((AppiumBy.ID, "{list_id}"))
            )
            
        with allure.step("滚动列表"):
            # 获取屏幕尺寸
            size = driver.get_window_size()
            start_x = size['width'] // 2
            start_y = size['height'] * 0.8
            end_y = size['height'] * 0.2
            
            # 滑动
            driver.swipe(start_x, start_y, start_x, end_y, 1000)
            
        with allure.step("验证滚动结果"):
            # 检查新元素是否可见
            assert driver.find_elements(AppiumBy.ID, "{list_item_id}")
            
        with allure.step("截图保存"):
            screenshot = driver.get_screenshot_as_png()
            allure.attach(
                screenshot,
                name="list_scroll",
                attachment_type=allure.attachment_type.PNG
            )
'''

# 通用Web测试模板
WEB_GENERAL_TEMPLATE = '''
import pytest
import allure
from playwright.sync_api import Page, expect

class TestGeneral:
    """通用功能测试"""
    
    @allure.story("页面访问")
    def test_page_access(self, page: Page):
        """测试页面访问"""
        with allure.step("访问页面"):
            page.goto("{page_url}")
            
        with allure.step("验证页面加载"):
            expect(page).to_have_url("{page_url}")
            expect(page).to_have_title(/{page_title}/)
            
        with allure.step("截图保存"):
            allure.attach(
                page.screenshot(full_page=True),
                name="page_access",
                attachment_type=allure.attachment_type.PNG
            )
'''


def get_test_template(scenario: str, platform: str) -> Optional[str]:
    """
    获取测试模板
    
    Args:
        scenario: 测试场景 (login/register/search/form/list/general)
        platform: 平台类型 (web/android/ios)
        
    Returns:
        模板字符串
    """
    template_map = {
        ('login', 'web'): WEB_LOGIN_TEMPLATE,
        ('form', 'web'): WEB_FORM_TEMPLATE,
        ('search', 'web'): WEB_SEARCH_TEMPLATE,
        ('general', 'web'): WEB_GENERAL_TEMPLATE,
        ('login', 'android'): ANDROID_LOGIN_TEMPLATE,
        ('list', 'android'): ANDROID_LIST_TEMPLATE,
    }
    
    return template_map.get((scenario, platform))


def get_available_templates() -> dict:
    """
    获取所有可用的模板
    
    Returns:
        模板字典
    """
    return {
        'web': {
            'login': 'Web登录测试',
            'form': 'Web表单测试',
            'search': 'Web搜索测试',
            'general': 'Web通用测试'
        },
        'android': {
            'login': 'Android登录测试',
            'list': 'Android列表测试'
        },
        'ios': {
            'login': 'iOS登录测试'
        }
    }

