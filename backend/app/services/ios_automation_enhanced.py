"""
增强的iOS UI自动化测试服务
集成tidevice (跨平台iOS设备管理，支持Windows 10/11)
集成WDA、Appium和AI分析
"""
import os
import time
import json
import subprocess
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
from loguru import logger

from app.core.config import settings
from app.utils.minio_client import minio_client
from app.utils.ai_models import qwen_vl_client

# 尝试导入tidevice
try:
    import tidevice
    TIDEVICE_AVAILABLE = True
    logger.info("tidevice is available")
except ImportError:
    TIDEVICE_AVAILABLE = False
    logger.warning("tidevice not installed. Install with: pip install -U tidevice")


class IOSAutomationEnhancedService:
    """增强的iOS自动化测试服务（支持Windows）"""
    
    def __init__(self):
        """初始化服务"""
        self.screenshots_dir = Path("./screenshots/ios")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.wda_client = None
        self.current_device = None
    
    def check_ios_device(self) -> bool:
        """
        检查是否有iOS设备连接（使用tidevice，跨平台）
        
        Returns:
            是否有设备连接
        """
        if not TIDEVICE_AVAILABLE:
            logger.error("tidevice not available")
            return False
        
        try:
            devices = tidevice.Device.list()
            if devices:
                logger.info(f"Found {len(devices)} iOS device(s)")
                return True
            else:
                logger.warning("No iOS devices found")
                return False
        except Exception as e:
            logger.error(f"Failed to check iOS devices: {e}")
            return False
    
    def get_device_info(self) -> Optional[Dict[str, Any]]:
        """
        获取iOS设备信息
        
        Returns:
            设备信息字典
        """
        if not TIDEVICE_AVAILABLE:
            return None
        
        try:
            devices = tidevice.Device.list()
            if not devices:
                return None
            
            # 使用第一个设备
            device_udid = devices[0]
            device = tidevice.Device(device_udid)
            
            # 获取设备信息
            device_info = {
                'udid': device_udid,
                'name': device.name,
                'product_version': device.product_version,
                'product_type': device.product_type,
                'model_name': device.model_name,
                'battery_level': self._get_battery_level(device),
                'screen_size': self._get_screen_size(device)
            }
            
            self.current_device = device
            logger.info(f"Device info: {device_info}")
            return device_info
            
        except Exception as e:
            logger.error(f"Failed to get device info: {e}")
            return None
    
    def _get_battery_level(self, device: 'tidevice.Device') -> Optional[int]:
        """获取电池电量"""
        try:
            # tidevice可能没有直接的电池API，这里返回None
            return None
        except Exception:
            return None
    
    def _get_screen_size(self, device: 'tidevice.Device') -> Dict[str, int]:
        """获取屏幕尺寸"""
        try:
            # 常见iOS设备屏幕尺寸
            screen_sizes = {
                'iPhone14,2': {'width': 1170, 'height': 2532},  # iPhone 13 Pro
                'iPhone14,3': {'width': 1284, 'height': 2778},  # iPhone 13 Pro Max
                'iPhone13,2': {'width': 1170, 'height': 2532},  # iPhone 12 Pro
                'iPad13,1': {'width': 2048, 'height': 2732},    # iPad Pro 12.9
            }
            
            product_type = device.product_type
            return screen_sizes.get(product_type, {'width': 1170, 'height': 2532})
            
        except Exception:
            return {'width': 1170, 'height': 2532}
    
    def take_screenshot(self, filename: Optional[str] = None) -> Optional[str]:
        """
        截取iOS设备屏幕（使用tidevice）
        
        Args:
            filename: 文件名
            
        Returns:
            截图文件路径
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            logger.error("Device not available")
            return None
        
        try:
            if not filename:
                filename = f"ios_screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            
            screenshot_path = self.screenshots_dir / filename
            
            # 使用tidevice截图
            png_data = self.current_device.screenshot()
            
            # 保存截图
            with open(screenshot_path, 'wb') as f:
                f.write(png_data)
            
            logger.info(f"Screenshot saved: {screenshot_path}")
            return str(screenshot_path)
            
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            return None
    
    def install_app(self, ipa_path: str) -> bool:
        """
        安装iOS应用（使用tidevice）
        
        Args:
            ipa_path: IPA文件路径
            
        Returns:
            是否安装成功
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            logger.error("Device not available")
            return False
        
        try:
            logger.info(f"Installing app: {ipa_path}")
            self.current_device.app_install(ipa_path)
            logger.info("App installed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to install app: {e}")
            return False
    
    def launch_app(self, bundle_id: str) -> bool:
        """
        启动iOS应用
        
        Args:
            bundle_id: 应用Bundle ID
            
        Returns:
            是否启动成功
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            logger.error("Device not available")
            return False
        
        try:
            logger.info(f"Launching app: {bundle_id}")
            self.current_device.app_start(bundle_id)
            time.sleep(2)  # 等待应用启动
            logger.info("App launched successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to launch app: {e}")
            return False
    
    def stop_app(self, bundle_id: str) -> bool:
        """
        停止iOS应用
        
        Args:
            bundle_id: 应用Bundle ID
            
        Returns:
            是否停止成功
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            return False
        
        try:
            logger.info(f"Stopping app: {bundle_id}")
            self.current_device.app_stop(bundle_id)
            logger.info("App stopped successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to stop app: {e}")
            return False
    
    def get_app_list(self) -> List[Dict[str, str]]:
        """
        获取已安装应用列表
        
        Returns:
            应用列表
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            return []
        
        try:
            apps = self.current_device.installation.list_apps()
            app_list = []
            
            for app in apps:
                app_info = {
                    'bundle_id': app.get('CFBundleIdentifier', ''),
                    'name': app.get('CFBundleDisplayName', ''),
                    'version': app.get('CFBundleShortVersionString', ''),
                }
                app_list.append(app_info)
            
            logger.info(f"Found {len(app_list)} installed apps")
            return app_list
            
        except Exception as e:
            logger.error(f"Failed to get app list: {e}")
            return []
    
    async def start_wda(self) -> bool:
        """
        启动WebDriverAgent（使用tidevice）
        
        Returns:
            是否启动成功
        """
        if not TIDEVICE_AVAILABLE or not self.current_device:
            logger.error("Device not available")
            return False
        
        try:
            logger.info("Starting WebDriverAgent...")
            
            # 使用tidevice启动WDA
            # 注意：需要先在设备上安装WDA
            wda_bundle_id = "com.facebook.WebDriverAgentRunner.xctrunner"
            
            # 启动WDA
            self.current_device.app_start(wda_bundle_id)
            
            # 等待WDA启动
            time.sleep(5)
            
            logger.info("WebDriverAgent started")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start WDA: {e}")
            return False
    
    async def crawl_ios_app(
        self,
        bundle_id: str,
        project_id: int,
        max_depth: int = 3,
        max_pages: int = 20
    ) -> List[Dict[str, Any]]:
        """
        爬取iOS应用界面
        
        Args:
            bundle_id: 应用Bundle ID
            project_id: 项目ID
            max_depth: 最大深度
            max_pages: 最大页面数
            
        Returns:
            截图数据列表
        """
        logger.info(f"Starting iOS app crawl: {bundle_id}")
        
        screenshots_data = []
        
        try:
            # 1. 检查设备
            if not self.check_ios_device():
                raise Exception("No iOS device connected")
            
            # 2. 获取设备信息
            device_info = self.get_device_info()
            if not device_info:
                raise Exception("Failed to get device info")
            
            # 3. 启动应用
            if not self.launch_app(bundle_id):
                raise Exception(f"Failed to launch app: {bundle_id}")
            
            # 4. 等待应用加载
            time.sleep(3)
            
            # 5. 开始爬取
            for i in range(max_pages):
                logger.info(f"Capturing page {i+1}/{max_pages}")
                
                # 截图
                screenshot_path = self.take_screenshot(
                    f"ios_{bundle_id}_{i+1}.png"
                )
                
                if not screenshot_path:
                    continue
                
                # 上传到MinIO
                object_name = f"ios/{project_id}/{Path(screenshot_path).name}"
                file_url = await minio_client.upload_file(
                    screenshot_path,
                    object_name
                )
                
                # AI分析
                elements = qwen_vl_client.extract_elements(screenshot_path)
                
                screenshot_data = {
                    'file_path': screenshot_path,
                    'file_url': file_url,
                    'page_index': i + 1,
                    'elements': elements,
                    'device_info': device_info,
                    'bundle_id': bundle_id,
                    'timestamp': datetime.now().isoformat()
                }
                
                screenshots_data.append(screenshot_data)
                
                # 简单的页面交互（点击第一个可交互元素）
                if i < max_pages - 1:
                    time.sleep(2)
                    # TODO: 实现智能交互逻辑
            
            logger.info(f"iOS crawl completed: {len(screenshots_data)} screenshots")
            
        except Exception as e:
            logger.error(f"iOS crawl failed: {e}")
        
        finally:
            # 停止应用
            if bundle_id:
                self.stop_app(bundle_id)
        
        return screenshots_data


# 创建全局实例
ios_automation_enhanced = IOSAutomationEnhancedService()

