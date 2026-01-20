"""
基础页面类，封装常用操作
"""
import allure
from typing import Dict, Any, Optional

# 导入 Midscene（支持本地和标准导入）
try:
    # 尝试从项目内的 midscene 导入
    import sys
    import os
    backend_path = os.path.join(os.path.dirname(__file__), '..', 'backend')
    backend_path = os.path.abspath(backend_path)
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    from app.midscene import Agent
    from app.midscene.web import PlaywrightWebPage
except ImportError:
    try:
        # 尝试从标准 midscene 包导入
        from midscene import Agent
        from midscene.web import PlaywrightWebPage
    except ImportError:
        Agent = None
        PlaywrightWebPage = None


class BasePage:
    """基础页面类，封装常用操作"""
    
    def __init__(self, page: PlaywrightWebPage):
        self.page = page
        self.agent = Agent(page) if Agent else None
    
    async def take_screenshot(self, name: str):
        """截图并附加到 Allure 报告"""
        try:
            # PlaywrightWebPage 内部有 page 属性，使用 Playwright 的截图方法
            screenshot_bytes = await self.page.page.screenshot(type="png")
            allure.attach(
                screenshot_bytes,
                name=name,
                attachment_type=allure.attachment_type.PNG
            )
        except Exception as e:
            # 如果截图失败，记录但不中断测试
            allure.attach(
                f"Screenshot failed: {str(e)}",
                name=f"{name}_error",
                attachment_type=allure.attachment_type.TEXT
            )
    
    async def ai_click(self, description: str, step_name: str = None):
        """AI 点击操作"""
        if not self.agent:
            raise RuntimeError("Midscene Agent is not available. Please install midscene-python.")
        
        step_name = step_name or f"点击: {description}"
        with allure.step(step_name):
            await self.agent.ai_action(description)
            await self.take_screenshot(f"after_click_{description}")
    
    async def ai_input(self, description: str, step_name: str = None):
        """AI 输入操作"""
        if not self.agent:
            raise RuntimeError("Midscene Agent is not available. Please install midscene-python.")
        
        step_name = step_name or f"输入: {description}"
        with allure.step(step_name):
            await self.agent.ai_action(description)
            await self.take_screenshot(f"after_input_{description}")
    
    async def ai_extract_data(self, schema: dict, step_name: str = "提取数据"):
        """AI 提取数据"""
        if not self.agent:
            raise RuntimeError("Midscene Agent is not available. Please install midscene-python.")
        
        with allure.step(step_name):
            data = await self.agent.ai_extract(schema)
            allure.attach(
                str(data),
                name="extracted_data",
                attachment_type=allure.attachment_type.JSON
            )
            return data
    
    async def ai_assert(self, assertion: str, step_name: str = "验证断言"):
        """AI 断言验证"""
        if not self.agent:
            raise RuntimeError("Midscene Agent is not available. Please install midscene-python.")
        
        with allure.step(step_name):
            await self.agent.ai_assert(assertion)
            await self.take_screenshot(f"after_assert_{assertion}")

