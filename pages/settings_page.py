"""
设置页面
"""
import allure
from .android_base_page import AndroidBasePage


class SettingsPage(AndroidBasePage):
    """设置页面"""
    
    async def navigate_to_wifi_settings(self):
        """导航到 WiFi 设置"""
        with allure.step("导航到 WiFi 设置"):
            await self.ai_click("点击网络和互联网设置")
            await self.ai_click("点击WLAN设置")
            await self.ai_assert("页面显示可用WiFi网络列表")
    
    async def get_wifi_networks(self):
        """获取 WiFi 网络列表"""
        with allure.step("获取 WiFi 网络信息"):
            wifi_data = await self.ai_extract_data({
                "available_networks": [
                    {
                        "name": "网络名称",
                        "security": "安全类型",
                        "signal_strength": "信号强度",
                        "status": "连接状态"
                    }
                ]
            })
            return wifi_data
    
    async def navigate_to_about_phone(self):
        """导航到关于手机"""
        with allure.step("导航到关于手机"):
            await self.ai_swipe("上")
            await self.ai_click("点击关于手机")
            await self.ai_assert("页面显示设备信息")
    
    async def get_device_info(self):
        """获取设备信息"""
        with allure.step("提取设备信息"):
            device_info = await self.ai_extract_data({
                "model": "手机型号",
                "android_version": "Android版本",
                "build_number": "构建版本",
                "imei": "IMEI号码"
            })
            return device_info

