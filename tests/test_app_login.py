"""
应用登录测试用例
"""
import pytest
import allure
from pages.login_page import LoginPage


@allure.epic("Android 应用测试")
@allure.feature("用户登录功能")
class TestAppLogin:
    """应用登录测试用例"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, appium_driver):
        """测试前置条件"""
        self.driver = appium_driver
        self.login_page = LoginPage(appium_driver)
        # 确保应用已启动
        await self.login_page.initialize_agent()
        yield
        # 清理操作
        await self.login_page.press_back()
    
    @allure.story("成功登录测试")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.android
    @pytest.mark.login
    @pytest.mark.smoke
    async def test_successful_login(self):
        """测试成功登录场景"""
        with allure.step("准备测试数据"):
            test_username = "testuser@example.com"
            test_password = "password123"
        
        with allure.step("执行登录流程"):
            await self.login_page.login_with_ai(test_username, test_password)
        
        with allure.step("验证登录结果"):
            user_info = await self.login_page.verify_login_success()
            
            # 断言验证
            assert user_info.get("username") is not None, "用户名未正确显示"
            assert "欢迎" in user_info.get("welcome_message", "") or user_info.get("welcome_message"), "欢迎消息未显示"
            
            allure.attach(
                f"登录成功，用户信息: {user_info}",
                name="login_success_details",
                attachment_type=allure.attachment_type.TEXT
            )
    
    @allure.story("登录失败测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.android
    @pytest.mark.login
    @pytest.mark.regression
    async def test_failed_login(self):
        """测试登录失败场景"""
        with allure.step("使用错误凭据登录"):
            await self.login_page.login_with_ai("wronguser", "wrongpassword")
        
        with allure.step("验证登录失败"):
            error_info = await self.login_page.verify_login_failure()
            
            # 断言验证
            assert error_info.get("error_message") is not None, "错误消息未显示"
            assert len(str(error_info.get("error_message", ""))) > 0, "错误消息为空"
            
            allure.attach(
                f"登录失败，错误信息: {error_info}",
                name="login_failure_details",
                attachment_type=allure.attachment_type.TEXT
            )

