"""
登录页面
"""
import allure
from .android_base_page import AndroidBasePage


class LoginPage(AndroidBasePage):
    """登录页面"""
    
    async def login_with_ai(self, username: str, password: str):
        """使用 AI 进行登录操作"""
        with allure.step("执行登录操作"):
            await self.ai_input(f"在用户名输入框输入 '{username}'")
            await self.ai_input(f"在密码输入框输入 '{password}'")
            await self.ai_click("点击登录按钮")
    
    async def verify_login_success(self):
        """验证登录成功"""
        with allure.step("验证登录成功"):
            await self.ai_assert("页面显示登录成功或进入主页面")
            
            user_info = await self.ai_extract_data({
                "welcome_message": "欢迎信息",
                "username": "用户名",
                "user_role": "用户角色"
            })
            
            return user_info
    
    async def verify_login_failure(self):
        """验证登录失败"""
        with allure.step("验证登录失败"):
            await self.ai_assert("页面显示错误消息")
            
            error_info = await self.ai_extract_data({
                "error_message": "错误消息",
                "error_type": "错误类型"
            })
            
            return error_info

