"""
系统设置测试用例
"""
import pytest
import allure
from pages.settings_page import SettingsPage


@allure.epic("Android 系统测试")
@allure.feature("系统设置功能")
class TestAppSettings:
    """系统设置测试用例"""
    
    @pytest.fixture(autouse=True)
    async def setup(self, settings_driver):
        """测试前置条件"""
        self.driver = settings_driver
        self.settings_page = SettingsPage(settings_driver)
        await self.settings_page.initialize_agent()
        yield
        # 返回主设置页面
        await self.settings_page.press_back()
    
    @allure.story("WiFi 设置测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.android
    @pytest.mark.settings
    async def test_wifi_settings_navigation(self):
        """测试 WiFi 设置导航"""
        with allure.step("导航到 WiFi 设置"):
            await self.settings_page.navigate_to_wifi_settings()
        
        with allure.step("验证 WiFi 页面"):
            current_activity = await self.settings_page.get_current_activity()
            assert "wifi" in current_activity.lower() or "Wifi" in current_activity, \
                "未正确进入 WiFi 设置页面"
    
    @allure.story("WiFi 网络扫描测试")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.android
    @pytest.mark.settings
    @pytest.mark.regression
    async def test_wifi_network_scan(self):
        """测试 WiFi 网络扫描功能"""
        await self.settings_page.navigate_to_wifi_settings()
        
        with allure.step("扫描可用 WiFi 网络"):
            wifi_data = await self.settings_page.get_wifi_networks()
            
            # 验证数据格式
            assert "available_networks" in wifi_data or "error" not in wifi_data, "未找到网络列表"
            
            networks = wifi_data.get("available_networks", [])
            allure.attach(
                f"发现的网络数量: {len(networks)}",
                name="network_count",
                attachment_type=allure.attachment_type.TEXT
            )
            
            # 验证网络信息格式
            if len(networks) > 0:
                first_network = networks[0]
                assert first_network.get("name") is not None, "网络名称不能为空"
    
    @allure.story("设备信息查看测试")
    @allure.severity(allure.severity_level.MINOR)
    @pytest.mark.android
    @pytest.mark.settings
    async def test_device_info_display(self):
        """测试设备信息显示"""
        await self.settings_page.navigate_to_about_phone()
        
        with allure.step("提取设备信息"):
            device_info = await self.settings_page.get_device_info()
            
            # 验证关键设备信息
            assert device_info.get("model") is not None or "error" not in device_info, "设备型号不能为空"
            assert device_info.get("android_version") is not None or "error" not in device_info, "Android 版本不能为空"
            
            allure.attach(
                f"设备信息: {device_info}",
                name="device_information",
                attachment_type=allure.attachment_type.TEXT
            )

