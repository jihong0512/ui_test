"""
iOS UI自动化服务
使用 WDA + Appium + MidScene 实现自动化操作
支持手动上传截图
"""
import asyncio
from typing import Dict, Any, Optional, List, TYPE_CHECKING
from datetime import datetime
from pathlib import Path
from loguru import logger

if TYPE_CHECKING:
    from appium import webdriver
    from appium.options.ios import XCUITestOptions

try:
    from appium import webdriver
    from appium.options.ios import XCUITestOptions
    APPIUM_AVAILABLE = True
except ImportError:
    APPIUM_AVAILABLE = False
    logger.warning("Appium not installed. iOS automation features will be limited.")
    # Create dummy classes for type hints
    webdriver = None
    XCUITestOptions = None

from app.services.midscene_service import midscene_service
from app.utils.minio_client import minio_client
from app.core.config import settings
from app.models.project import PlatformEnum


class IOSAutomationService:
    """iOS自动化服务"""
    
    def __init__(self):
        self.midscene_service = midscene_service
        self.minio_client = minio_client
    
    async def process_uploaded_screenshots(
        self,
        screenshot_files: List[bytes],
        filenames: List[str],
        task_id: Optional[int] = None,
        project_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        处理手动上传的iOS截图
        
        Args:
            screenshot_files: 截图文件数据列表
            filenames: 文件名列表
            task_id: 任务ID
            project_id: 项目ID
            
        Returns:
            处理结果
        """
        screenshots = []
        
        for screenshot_bytes, filename in zip(screenshot_files, filenames):
            try:
                # 生成对象名称
                timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
                object_name = f"screenshots/ios/{datetime.utcnow().strftime('%Y/%m/%d')}/{timestamp}_{filename}"
                
                # 上传到MinIO
                minio_path = self.minio_client.upload_file(
                    file_data=screenshot_bytes,
                    object_name=object_name,
                    content_type="image/png"
                )
                
                # 保存本地路径
                local_path = Path(settings.LOCAL_SCREENSHOT_DIR) / f"{timestamp}_{filename}"
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_bytes(screenshot_bytes)
                
                screenshots.append({
                    "file_path": str(local_path),
                    "minio_path": minio_path,
                    "page_title": filename,
                    "page_url": f"ios:{filename}",
                    "platform": PlatformEnum.IOS.value,
                    "task_id": task_id,
                    "project_id": project_id,
                    "created_at": datetime.utcnow()
                })
            
            except Exception as e:
                logger.error(f"Error processing screenshot {filename}: {e}")
        
        return {
            "success": True,
            "screenshots_count": len(screenshots),
            "screenshots": screenshots
        }
    
    async def traverse_and_test(
        self,
        bundle_id: str,
        device_id: Optional[str] = None,
        max_screens: int = 10,
        task_id: Optional[int] = None,
        project_id: Optional[int] = None,
        screenshot_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        自动遍历iOS应用页面并进行操作
        
        Args:
            bundle_id: 应用Bundle ID
            device_id: 设备ID（可选）
            max_screens: 最大遍历屏幕数
            task_id: 任务ID
            project_id: 项目ID
            screenshot_callback: 截图回调函数
            
        Returns:
            遍历结果
        """
        visited_screens = []
        screenshots = []
        actions = []
        driver = None
        
        try:
            # 创建Appium驱动（iOS）
            options = XCUITestOptions()
            options.platform_name = "iOS"
            options.bundle_id = bundle_id
            options.no_reset = True
            options.full_reset = False
            
            if device_id:
                options.udid = device_id
            
            driver = webdriver.Remote(
                "http://localhost:4723/wd/hub",
                options=options
            )
            
            logger.info(f"Appium driver created for iOS bundle: {bundle_id}")
            
            # 等待应用启动
            await asyncio.sleep(3)
            
            # 截图首页
            screenshot_data = await self._take_screenshot(
                driver, "首页", task_id, project_id, bundle_id
            )
            if screenshot_data:
                screenshots.append(screenshot_data)
                visited_screens.append("首页")
                if screenshot_callback:
                    await screenshot_callback(screenshot_data)
            
            # 遍历屏幕（类似Android逻辑）
            screen_count = 1
            while screen_count < max_screens:
                try:
                    # 获取可点击元素
                    clickable_elements = driver.find_elements(
                        "xpath", "//XCUIElementTypeButton | //XCUIElementTypeCell"
                    )
                    
                    if not clickable_elements:
                        logger.info("No more clickable elements found")
                        break
                    
                    # 选择元素并点击
                    element = clickable_elements[0]
                    element_text = element.text or element.get_attribute("name") or ""
                    
                    logger.info(f"Clicking on: {element_text}")
                    element.click()
                    actions.append({
                        "type": "click",
                        "description": f"Click on {element_text}",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
                    await asyncio.sleep(2)
                    
                    # 截图
                    screenshot_data = await self._take_screenshot(
                        driver, element_text, task_id, project_id, bundle_id
                    )
                    if screenshot_data:
                        screenshots.append(screenshot_data)
                        if screenshot_callback:
                            await screenshot_callback(screenshot_data)
                    
                    screen_count += 1
                
                except Exception as e:
                    logger.error(f"Error during iOS screen traversal: {e}")
                    break
            
            return {
                "success": True,
                "visited_screens": visited_screens,
                "screenshots_count": len(screenshots),
                "actions_count": len(actions),
                "screenshots": screenshots,
                "actions": actions
            }
        
        except Exception as e:
            logger.error(f"Error in iOS automation: {e}")
            return {
                "success": False,
                "error": str(e),
                "screenshots": screenshots,
                "actions": actions
            }
        
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
    
    async def _take_screenshot(
        self,
        driver: Any,  # webdriver.Remote when appium is available
        screen_name: str,
        task_id: Optional[int],
        project_id: Optional[int],
        bundle_id: str
    ) -> Optional[Dict[str, Any]]:
        """截图并上传到MinIO"""
        try:
            # 截图
            screenshot_bytes = driver.get_screenshot_as_png()
            
            # 生成文件名
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"ios_{bundle_id}_{timestamp}.png"
            object_name = f"screenshots/ios/{datetime.utcnow().strftime('%Y/%m/%d')}/{filename}"
            
            # 上传到MinIO
            minio_path = self.minio_client.upload_file(
                file_data=screenshot_bytes,
                object_name=object_name,
                content_type="image/png"
            )
            
            # 保存本地路径
            local_path = Path(settings.LOCAL_SCREENSHOT_DIR) / filename
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(screenshot_bytes)
            
            return {
                "file_path": str(local_path),
                "minio_path": minio_path,
                "page_title": screen_name,
                "page_url": f"{bundle_id}:{screen_name}",
                "platform": PlatformEnum.IOS.value,
                "task_id": task_id,
                "project_id": project_id,
                "created_at": datetime.utcnow()
            }
        
        except Exception as e:
            logger.error(f"Error taking iOS screenshot: {e}")
            return None


# 创建全局实例
ios_automation_service = IOSAutomationService()




