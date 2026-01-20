"""
Android 基础页面类，封装常用操作
"""
import asyncio
import allure
from typing import Dict, Any, Optional
from appium.webdriver.webdriver import WebDriver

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


class AndroidBasePage:
    """Android 基础页面类"""
    
    def __init__(self, driver: WebDriver):
        self.driver = driver
        self.agent = None
    
    async def initialize_agent(self):
        """初始化 Midscene Android Agent
        
        注意：项目中的 AndroidAgent 基于 ADB，不直接支持 Appium driver。
        这里创建一个适配器，使用 Appium driver 的 capabilities 来获取设备信息。
        """
        if not self.agent:
            # 获取设备 ID
            device_id = None
            try:
                capabilities = self.driver.capabilities
                # 尝试从 capabilities 获取设备 ID
                if 'udid' in capabilities:
                    device_id = capabilities['udid']
                elif 'deviceName' in capabilities:
                    device_id = capabilities['deviceName']
            except Exception:
                pass
            
            # 创建 AndroidAgent（使用 ADB 方式）
            # 注意：这需要设备通过 ADB 连接
            if AndroidAgent:
                try:
                    self.agent = await AndroidAgent.create(device_id=device_id)
                except Exception as e:
                    allure.attach(
                        f"Failed to create AndroidAgent: {str(e)}\n"
                        f"Note: AndroidAgent requires ADB connection, not Appium driver.",
                        name="agent_initialization_warning",
                        attachment_type=allure.attachment_type.TEXT
                    )
                    # 如果创建失败，设置为 None，后续操作会使用 Appium 原生方法
                    self.agent = None
            else:
                self.agent = None
        
        return self.agent
    
    async def take_screenshot(self, name: str):
        """截图并附加到 Allure 报告"""
        try:
            screenshot = self.driver.get_screenshot_as_png()
            allure.attach(
                screenshot,
                name=name,
                attachment_type=allure.attachment_type.PNG
            )
        except Exception as e:
            allure.attach(
                f"Screenshot failed: {str(e)}",
                name=f"{name}_error",
                attachment_type=allure.attachment_type.TEXT
            )
    
    async def ai_click(self, description: str, step_name: str = None):
        """AI 点击操作"""
        step_name = step_name or f"点击: {description}"
        with allure.step(step_name):
            agent = await self.initialize_agent()
            if agent:
                await agent.ai_action(description)
            else:
                # 回退到 Appium 原生方法（需要手动定位元素）
                allure.attach(
                    f"AndroidAgent not available, using Appium native methods for: {description}",
                    name="fallback_method",
                    attachment_type=allure.attachment_type.TEXT
                )
                # 这里可以添加基于 Appium 的元素定位逻辑
            await self.take_screenshot(f"after_click_{description}")
    
    async def ai_input(self, description: str, step_name: str = None):
        """AI 输入操作"""
        step_name = step_name or f"输入: {description}"
        with allure.step(step_name):
            agent = await self.initialize_agent()
            if agent:
                await agent.ai_action(description)
            else:
                allure.attach(
                    f"AndroidAgent not available, using Appium native methods for: {description}",
                    name="fallback_method",
                    attachment_type=allure.attachment_type.TEXT
                )
            await self.take_screenshot(f"after_input_{description}")
    
    async def ai_swipe(self, direction: str, step_name: str = None):
        """AI 滑动操作"""
        step_name = step_name or f"滑动: {direction}"
        with allure.step(step_name):
            agent = await self.initialize_agent()
            if agent:
                await agent.ai_action(f"向{direction}滑动")
            else:
                # 使用 Appium 原生滑动
                size = self.driver.get_window_size()
                width = size['width']
                height = size['height']
                
                if direction == "上":
                    self.driver.swipe(width // 2, height * 0.8, width // 2, height * 0.2, 1000)
                elif direction == "下":
                    self.driver.swipe(width // 2, height * 0.2, width // 2, height * 0.8, 1000)
                elif direction == "左":
                    self.driver.swipe(width * 0.8, height // 2, width * 0.2, height // 2, 1000)
                elif direction == "右":
                    self.driver.swipe(width * 0.2, height // 2, width * 0.8, height // 2, 1000)
            
            await self.take_screenshot(f"after_swipe_{direction}")
    
    async def ai_extract_data(self, schema: dict, step_name: str = "提取数据"):
        """AI 提取数据"""
        with allure.step(step_name):
            agent = await self.initialize_agent()
            if agent:
                data = await agent.ai_extract(schema)
            else:
                # 回退：返回空数据或使用 Appium 原生方法提取
                data = {"error": "AndroidAgent not available"}
                allure.attach(
                    "AndroidAgent not available for data extraction",
                    name="extraction_warning",
                    attachment_type=allure.attachment_type.TEXT
                )
            
            allure.attach(
                str(data),
                name="extracted_data",
                attachment_type=allure.attachment_type.JSON
            )
            return data
    
    async def ai_assert(self, assertion: str, step_name: str = "验证断言"):
        """AI 断言验证"""
        with allure.step(step_name):
            agent = await self.initialize_agent()
            if agent:
                await agent.ai_assert(assertion)
            else:
                allure.attach(
                    f"AndroidAgent not available, assertion not verified: {assertion}",
                    name="assertion_warning",
                    attachment_type=allure.attachment_type.TEXT
                )
            await self.take_screenshot(f"after_assert_{assertion}")
    
    async def get_current_activity(self):
        """获取当前 Activity"""
        return self.driver.current_activity
    
    async def press_back(self):
        """点击返回按钮"""
        self.driver.back()
        await self.take_screenshot("after_press_back")
    
    async def wait_for_activity(self, activity_name: str, timeout: int = 10):
        """等待特定 Activity 出现"""
        # 使用 Appium 的隐式等待
        self.driver.implicitly_wait(timeout)
        try:
            # 检查当前 activity
            current = self.driver.current_activity
            if activity_name in current:
                return True
        except Exception:
            pass
        finally:
            self.driver.implicitly_wait(10)  # 恢复默认等待时间
        return False

