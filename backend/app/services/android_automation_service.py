"""
Android UI自动化服务
使用 Appium + MidScene + ADB 实现自动遍历和操作
"""
import asyncio
from typing import Dict, Any, Optional, List, TYPE_CHECKING
from datetime import datetime
from pathlib import Path
from loguru import logger

if TYPE_CHECKING:
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    from appium.webdriver.common.appiumby import AppiumBy

try:
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    from appium.webdriver.common.appiumby import AppiumBy
    APPIUM_AVAILABLE = True
except ImportError:
    APPIUM_AVAILABLE = False
    logger.warning("Appium not installed. Android automation features will be limited.")
    # Create dummy classes for type hints
    webdriver = None
    UiAutomator2Options = None
    AppiumBy = None

from app.services.midscene_service import midscene_service
from app.utils.minio_client import minio_client
from app.core.config import settings
from app.models.project import PlatformEnum


class AndroidAutomationService:
    """Android自动化服务"""
    
    def __init__(self):
        self.midscene_service = midscene_service
        self.minio_client = minio_client
    
    async def traverse_and_test(
        self,
        app_package: str,
        main_activity: str,
        device_id: Optional[str] = None,
        max_screens: int = 10,
        task_id: Optional[int] = None,
        project_id: Optional[int] = None,
        screenshot_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        自动遍历Android应用页面并进行操作
        
        Args:
            app_package: 应用包名
            main_activity: 主Activity名称
            device_id: 设备ID（可选）
            max_screens: 最大遍历屏幕数
            task_id: 任务ID
            project_id: 项目ID
            screenshot_callback: 截图回调函数
            
        Returns:
            遍历结果
        """
        if not APPIUM_AVAILABLE:
            return {
                "success": False,
                "error": "Appium is not installed. Please install Appium-Python-Client to use Android automation features.",
                "screenshots": [],
                "actions": []
            }
        
        visited_screens = []
        screenshots = []
        actions = []
        driver = None
        
        try:
            # 创建Appium驱动
            options = UiAutomator2Options()
            options.platform_name = "Android"
            options.app_package = app_package
            options.app_activity = main_activity
            options.no_reset = True
            options.full_reset = False
            options.auto_grant_permissions = True
            
            if device_id:
                options.udid = device_id
            
            driver = webdriver.Remote(
                "http://localhost:4723/wd/hub",
                options=options
            )
            
            logger.info(f"Appium driver created for {app_package}/{main_activity}")
            
            # 创建Midscene Android Agent
            agent = await midscene_service.create_android_agent(device_id=device_id)
            
            # 等待应用启动
            await asyncio.sleep(3)
            
            # 截图首页
            screenshot_data = await self._take_screenshot(
                driver, "首页", task_id, project_id, app_package
            )
            if screenshot_data:
                screenshots.append(screenshot_data)
                visited_screens.append("首页")
                if screenshot_callback:
                    await screenshot_callback(screenshot_data)
            
            # 遍历屏幕
            screen_count = 1
            while screen_count < max_screens:
                try:
                    # 使用Midscene发现可点击的元素
                    logger.info(f"Discovering clickable elements on screen {screen_count}...")
                    
                    # 获取当前页面的可点击元素
                    clickable_elements = driver.find_elements(
                        AppiumBy.XPATH,
                        "//*[@clickable='true' or @focusable='true']"
                    )
                    
                    if not clickable_elements:
                        logger.info("No more clickable elements found")
                        break
                    
                    # 过滤已访问的元素
                    unvisited_elements = []
                    for element in clickable_elements[:20]:  # 限制检查数量
                        try:
                            element_text = element.text or element.get_attribute("content-desc") or ""
                            if element_text and element_text not in visited_screens:
                                unvisited_elements.append((element, element_text))
                        except:
                            continue
                    
                    if not unvisited_elements:
                        logger.info("No unvisited elements found, trying back button")
                        # 尝试返回
                        try:
                            driver.back()
                            await asyncio.sleep(1)
                            continue
                        except:
                            break
                    
                    # 选择第一个未访问的元素
                    element, element_text = unvisited_elements[0]
                    
                    # 使用Midscene点击
                    logger.info(f"Clicking on: {element_text}")
                    try:
                        await agent.ai_action(f"点击 '{element_text}' 按钮或元素")
                        actions.append({
                            "type": "click",
                            "description": f"Click on {element_text}",
                            "timestamp": datetime.utcnow().isoformat()
                        })
                        
                        # 等待页面加载
                        await asyncio.sleep(2)
                        
                        # 获取当前页面标识
                        current_screen = element_text
                        if current_screen not in visited_screens:
                            visited_screens.append(current_screen)
                            
                            # 截图
                            screenshot_data = await self._take_screenshot(
                                driver, current_screen, task_id, project_id, app_package
                            )
                            if screenshot_data:
                                screenshots.append(screenshot_data)
                                if screenshot_callback:
                                    await screenshot_callback(screenshot_data)
                            
                            screen_count += 1
                    except Exception as e:
                        logger.warning(f"Failed to click element: {e}")
                        continue
                
                except Exception as e:
                    logger.error(f"Error during screen traversal: {e}")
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
            logger.error(f"Error in Android automation: {e}")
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
        app_package: str
    ) -> Optional[Dict[str, Any]]:
        """截图并上传到MinIO"""
        try:
            # 截图
            screenshot_bytes = driver.get_screenshot_as_png()
            
            # 生成文件名
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"android_{app_package}_{timestamp}.png"
            object_name = f"screenshots/android/{datetime.utcnow().strftime('%Y/%m/%d')}/{filename}"
            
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
                "page_url": f"{app_package}:{screen_name}",
                "platform": PlatformEnum.ANDROID.value,
                "task_id": task_id,
                "project_id": project_id,
                "created_at": datetime.utcnow()
            }
        
        except Exception as e:
            logger.error(f"Error taking Android screenshot: {e}")
            return None


# 创建全局实例
android_automation_service = AndroidAutomationService()




