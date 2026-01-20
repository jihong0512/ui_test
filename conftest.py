"""
pytest 配置和共享 fixtures
"""
import pytest
import asyncio
import allure
from typing import AsyncGenerator
from appium.webdriver.webdriver import WebDriver

# 导入 Midscene（支持本地和标准导入）
try:
    # 尝试从项目内的 midscene 导入
    import sys
    import os
    backend_path = os.path.join(os.path.dirname(__file__), 'backend')
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    from app.midscene.web import PlaywrightWebPage
except ImportError:
    try:
        # 尝试从标准 midscene 包导入
        from midscene.web import PlaywrightWebPage
    except ImportError:
        PlaywrightWebPage = None

# 导入 Appium 配置
try:
    from config.appium_config import AppiumConfig
except ImportError:
    AppiumConfig = None


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def playwright_page() -> AsyncGenerator:
    """创建 Playwright 页面实例"""
    if not PlaywrightWebPage:
        pytest.skip("PlaywrightWebPage is not available. Please install midscene-python.")
    
    page = None
    try:
        page = await PlaywrightWebPage.create(
            headless=True,
            viewport_size=(1920, 1080)
        )
        yield page
    finally:
        # 在测试结束后附加最终截图并清理资源
        if page:
            try:
                screenshot_bytes = await page.page.screenshot(type="png")
                allure.attach(
                    screenshot_bytes,
                    name="final_page_state",
                    attachment_type=allure.attachment_type.PNG
                )
            except Exception:
                pass  # 忽略截图失败
            
            # 清理资源
            try:
                await page.close()
            except Exception:
                pass  # 忽略清理失败


@pytest.fixture(scope="function")
def appium_driver():
    """创建应用测试的 Appium 驱动"""
    if not AppiumConfig:
        pytest.skip("AppiumConfig is not available. Please check config/appium_config.py")
    
    driver = None
    try:
        driver = AppiumConfig.get_appium_driver('demo_app')
        yield driver
    finally:
        if driver:
            driver.quit()


@pytest.fixture(scope="function")
def settings_driver():
    """创建系统设置测试的 Appium 驱动"""
    if not AppiumConfig:
        pytest.skip("AppiumConfig is not available. Please check config/appium_config.py")
    
    driver = None
    try:
        driver = AppiumConfig.get_appium_driver('settings')
        yield driver
    finally:
        if driver:
            driver.quit()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """处理测试报告"""
    outcome = yield
    report = outcome.get_result()
    
    if report.when == "call":
        # 为所有测试添加设备信息
        if hasattr(item, 'funcargs') and 'appium_driver' in item.funcargs:
            driver = item.funcargs['appium_driver']
            if isinstance(driver, WebDriver):
                try:
                    # 获取设备信息
                    capabilities = driver.capabilities
                    device_info = {
                        'platform': capabilities.get('platformName'),
                        'version': capabilities.get('platformVersion'),
                        'device': capabilities.get('deviceName'),
                        'app': capabilities.get('app')
                    }
                    
                    allure.attach(
                        str(device_info),
                        name="device_configuration",
                        attachment_type=allure.attachment_type.JSON
                    )
                except Exception:
                    pass
        
        if report.failed:
            # 测试失败时附加额外信息
            allure.attach(
                f"测试失败: {report.longreprtext}",
                name="test_failure_details",
                attachment_type=allure.attachment_type.TEXT
            )

