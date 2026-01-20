"""
AI 自动化测试用例
"""
import pytest
import allure

# 导入 Midscene（支持本地和标准导入）
try:
    # 尝试从项目内的 midscene 导入
    import sys
    import os
    backend_path = os.path.join(os.path.dirname(__file__), '..', 'backend')
    backend_path = os.path.abspath(backend_path)
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    from app.midscene.android import AndroidAgent
except ImportError:
    try:
        # 尝试从标准 midscene 包导入
        from midscene.android import AndroidAgent
    except ImportError:
        AndroidAgent = None


@allure.epic("AI 自动化测试")
@allure.feature("Midscene Android 功能")
class TestAIAutomation:
    """Midscene AI 自动化测试用例"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, appium_driver):
        """测试前置条件"""
        self.driver = appium_driver
        # 注意：AndroidAgent 基于 ADB，不直接使用 Appium driver
        # 这里尝试从 driver 获取设备信息来创建 Agent
        device_id = None
        try:
            capabilities = appium_driver.capabilities
            if 'udid' in capabilities:
                device_id = capabilities['udid']
            elif 'deviceName' in capabilities:
                device_id = capabilities['deviceName']
        except Exception:
            pass
        
        if AndroidAgent:
            try:
                self.agent = await AndroidAgent.create(device_id=device_id)
            except Exception as e:
                allure.attach(
                    f"Failed to create AndroidAgent: {str(e)}\n"
                    f"Note: AndroidAgent requires ADB connection.",
                    name="agent_initialization_warning",
                    attachment_type=allure.attachment_type.TEXT
                )
                self.agent = None
        else:
            self.agent = None
        
        yield
        
        if self.agent:
            try:
                await self.agent.back()
            except Exception:
                pass
    
    @allure.story("复杂导航测试")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.android
    @pytest.mark.smoke
    async def test_complex_navigation_with_ai(self):
        """测试 AI 复杂导航能力"""
        if not self.agent:
            pytest.skip("AndroidAgent is not available. Requires ADB connection.")
        
        with allure.step("启动应用"):
            await self.agent.launch_app("com.example.demoapp")
        
        with allure.step("执行复杂导航序列"):
            await self.agent.ai_action("点击用户个人资料")
            await self.agent.ai_action("滑动到页面底部")
            await self.agent.ai_action("点击编辑资料按钮")
            await self.agent.ai_action("在姓名输入框输入 '测试用户'")
            await self.agent.ai_action("点击保存按钮")
        
        with allure.step("验证导航结果"):
            await self.agent.ai_assert("页面显示保存成功消息")
            
            result = await self.agent.ai_extract({
                "success_message": "成功消息",
                "current_profile_name": "当前显示的用户名"
            })
            
            assert "成功" in result.get("success_message", ""), "未显示成功消息"
            assert "测试用户" in result.get("current_profile_name", ""), "用户名未更新"
    
    @allure.story("数据提取准确性测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.android
    @pytest.mark.regression
    async def test_data_extraction_accuracy(self):
        """测试 AI 数据提取准确性"""
        if not self.agent:
            pytest.skip("AndroidAgent is not available. Requires ADB connection.")
        
        await self.agent.launch_app("com.android.settings")
        
        with allure.step("提取设置页面信息"):
            settings_data = await self.agent.ai_extract({
                "page_title": "页面标题",
                "main_sections": ["主要设置章节列表"],
                "current_section": "当前所在章节"
            })
            
            # 验证提取的数据结构
            assert settings_data.get("page_title") is not None, "页面标题不能为空"
            assert isinstance(settings_data.get("main_sections", []), list), "章节列表应为数组"
            
            allure.attach(
                f"提取的设置数据: {settings_data}",
                name="extracted_settings_data",
                attachment_type=allure.attachment_type.JSON
            )

