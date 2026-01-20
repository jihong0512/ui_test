"""
Appium 配置类
"""
import os
from appium import webdriver
from appium.options.android import UiAutomator2Options


class AppiumConfig:
    """Appium 配置类"""
    
    # 基础配置
    APPIUM_SERVER = 'http://localhost:4723'
    
    # 设备配置
    DEVICE_CONFIG = {
        'platformName': 'Android',
        'platformVersion': '13.0',
        'deviceName': 'Android Emulator',
        'automationName': 'UiAutomator2',
        'newCommandTimeout': 300,
        'adbExecTimeout': 30000
    }
    
    # 应用配置
    APP_CONFIG = {
        'demo_app': {
            'appPackage': 'com.example.demoapp',
            'appActivity': 'com.example.demoapp.MainActivity',
            'app': os.path.join(os.path.dirname(__file__), '../apps/demo_app.apk')
        },
        'settings': {
            'appPackage': 'com.android.settings',
            'appActivity': '.Settings'
        }
    }
    
    @classmethod
    def get_driver_options(cls, app_key='demo_app'):
        """获取驱动配置选项"""
        options = UiAutomator2Options()
        
        # 基础设备配置
        for key, value in cls.DEVICE_CONFIG.items():
            options.set_capability(key, value)
        
        # 应用特定配置
        app_config = cls.APP_CONFIG.get(app_key, {})
        for key, value in app_config.items():
            if key == 'app' and not os.path.exists(value):
                # 如果 APK 文件不存在，跳过 app 配置
                continue
            options.set_capability(key, value)
        
        # 其他配置
        options.set_capability('autoGrantPermissions', True)
        options.set_capability('noReset', False)
        options.set_capability('fullReset', False)
        
        return options
    
    @classmethod
    def get_appium_driver(cls, app_key='demo_app'):
        """创建 Appium 驱动实例"""
        options = cls.get_driver_options(app_key)
        driver = webdriver.Remote(
            command_executor=cls.APPIUM_SERVER,
            options=options
        )
        return driver

