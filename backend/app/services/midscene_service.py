"""
Midscene 集成服务
支持 Android/iOS/Web 自动化操作
使用 Midscene Python SDK 进行 AI 驱动的自动化
"""
import os
from typing import Dict, Any, Optional, Union
from loguru import logger

from app.core.config import settings
from app.midscene import Agent, MidsceneAgent
from app.midscene.web import PlaywrightWebPage
from app.midscene.android import AndroidAgent, AndroidDevice
from app.midscene.core.types import AgentOptions


class MidsceneService:
    """Midscene 自动化服务 - 使用 Python SDK"""
    
    def __init__(self):
        """初始化 Midscene 服务"""
        # 从环境变量或配置中获取 Midscene 相关配置
        self.openai_base_url = settings.OPENAI_BASE_URL
        self.openai_api_key = settings.OPENAI_API_KEY
        self.model_name = settings.MIDSCENE_MODEL_NAME
        self.use_qwen3_vl = settings.MIDSCENE_USE_QWEN3_VL
        
        # 设置环境变量，供 Midscene SDK 使用
        os.environ.setdefault("OPENAI_BASE_URL", self.openai_base_url)
        os.environ.setdefault("OPENAI_API_KEY", self.openai_api_key)
        os.environ.setdefault("MIDSCENE_MODEL_NAME", self.model_name)
        os.environ.setdefault("MIDSCENE_USE_QWEN3_VL", str(self.use_qwen3_vl))
        
        logger.info("MidsceneService initialized with Python SDK")
    
    def create_agent_for_playwright_page(
        self,
        page,
        context=None,
        browser=None,
        options: Optional[AgentOptions] = None
    ) -> Agent:
        """
        为现有的 Playwright Page 对象创建 Agent
        
        Args:
            page: Playwright Page 对象
            context: Playwright BrowserContext 对象（可选）
            browser: Playwright Browser 对象（可选）
            options: Agent 配置选项
            
        Returns:
            Agent 实例
        """
        try:
            # 创建 PlaywrightWebPage 接口
            playwright_interface = PlaywrightWebPage(page, context, browser)
            
            # 创建 Agent
            agent = Agent(playwright_interface, options=options)
            
            logger.info("Created Midscene Agent for Playwright page")
            return agent
            
        except Exception as e:
            logger.error(f"Error creating Agent for Playwright page: {e}")
            raise
    
    async def create_web_agent(
        self,
        headless: bool = False,
        browser_type: str = "chromium",
        viewport_size: tuple = (1920, 1080),
        options: Optional[AgentOptions] = None
    ) -> tuple[Agent, PlaywrightWebPage]:
        """
        创建 Web 自动化 Agent（创建新的 Playwright 实例）
        
        Args:
            headless: 是否无头模式
            browser_type: 浏览器类型 (chromium, firefox, webkit)
            viewport_size: 视口大小
            options: Agent 配置选项
            
        Returns:
            (Agent, PlaywrightWebPage) 元组
        """
        try:
            # 创建 PlaywrightWebPage
            playwright_interface = await PlaywrightWebPage.create(
                headless=headless,
                viewport_size=viewport_size
            )
            
            # 创建 Agent
            agent = Agent(playwright_interface, options=options)
            
            logger.info(f"Created Midscene Agent for Web ({browser_type})")
            return agent, playwright_interface
            
        except Exception as e:
            logger.error(f"Error creating Web Agent: {e}")
            raise
    
    async def create_android_agent(
        self,
        device_id: Optional[str] = None,
        options: Optional[AgentOptions] = None
    ) -> AndroidAgent:
        """
        创建 Android 自动化 Agent
        
        Args:
            device_id: 设备ID（可选）
            options: Agent 配置选项
            
        Returns:
            AndroidAgent 实例
        """
        try:
            # 创建 Android 设备
            device = AndroidDevice(device_id=device_id)
            
            # 创建 Android Agent
            agent = AndroidAgent(device, options=options)
            
            logger.info(f"Created Midscene Agent for Android (device: {device_id or 'default'})")
            return agent
            
        except Exception as e:
            logger.error(f"Error creating Android Agent: {e}")
            raise
    
    async def execute_ai_action(
        self,
        agent: Agent,
        action: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        执行 AI 驱动的操作
        
        Args:
            agent: Agent 实例
            action: 操作描述（自然语言）
            **kwargs: 额外参数
            
        Returns:
            操作结果
        """
        try:
            await agent.ai_action(action, **kwargs)
            return {"success": True, "message": f"Action executed: {action}"}
            
        except Exception as e:
            logger.error(f"AI action failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def locate_element(
        self,
        agent: Agent,
        target: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        定位元素
        
        Args:
            agent: Agent 实例
            target: 目标元素描述
            **kwargs: 定位选项
            
        Returns:
            定位结果
        """
        try:
            result = await agent.ai_locate(target, **kwargs)
            return {
                "success": True,
                "element": result.element is not None,
                "result": result
            }
            
        except Exception as e:
            logger.error(f"Element location failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def extract_data(
        self,
        agent: Agent,
        prompt: Union[str, Dict[str, str]],
        **kwargs
    ) -> Dict[str, Any]:
        """
        提取数据
        
        Args:
            agent: Agent 实例
            prompt: 提取提示（字符串或字典）
            **kwargs: 提取选项
            
        Returns:
            提取结果
        """
        try:
            data = await agent.ai_extract(prompt, **kwargs)
            return {"success": True, "data": data}
            
        except Exception as e:
            logger.error(f"Data extraction failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def assert_condition(
        self,
        agent: Agent,
        assertion: str,
        message: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        断言条件
        
        Args:
            agent: Agent 实例
            assertion: 断言描述
            message: 自定义错误消息
            **kwargs: 断言选项
            
        Returns:
            断言结果
        """
        try:
            await agent.ai_assert(assertion, message=message, **kwargs)
            return {"success": True, "message": "Assertion passed"}
            
        except AssertionError as e:
            logger.error(f"Assertion failed: {e}")
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error(f"Assertion error: {e}")
            return {"success": False, "error": str(e)}
    
    async def wait_for_condition(
        self,
        agent: Agent,
        condition: str,
        timeout_ms: int = 10000,
        **kwargs
    ) -> Dict[str, Any]:
        """
        等待条件
        
        Args:
            agent: Agent 实例
            condition: 条件描述
            timeout_ms: 超时时间（毫秒）
            **kwargs: 等待选项
            
        Returns:
            等待结果
        """
        try:
            await agent.ai_wait_for(condition, timeout_ms=timeout_ms, **kwargs)
            return {"success": True, "message": "Condition met"}
            
        except Exception as e:
            logger.error(f"Wait condition failed: {e}")
            return {"success": False, "error": str(e)}


# 创建全局实例
midscene_service = MidsceneService()
