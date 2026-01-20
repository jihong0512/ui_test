"""
Toast消息检测系统
借鉴示例代码：完整的Toast检测和验证功能
"""
import asyncio
import time
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger
try:
    from appium.webdriver.common.appiumby import AppiumBy
except ImportError:
    # Appium is optional
    class AppiumBy:
        ID = "id"
        XPATH = "xpath"
        ACCESSIBILITY_ID = "accessibility id"

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class ToastDetector:
    """
    Toast消息检测器
    借鉴示例代码：Toast检测系统
    """
    
    def __init__(self, llm_client=None):
        """
        初始化Toast检测器
        
        Args:
            llm_client: LLM客户端（可选，用于文本相似度判断）
        """
        self.llm_client = llm_client
        self.toast_history = []  # Toast历史记录
    
    async def detect_toast(
        self,
        platform_handler: Any,
        expected_text: Optional[str] = None,
        timeout: int = 10
    ) -> Any:
        """
        检测Toast消息
        借鉴示例代码：Toast检测主方法
        
        Args:
            platform_handler: 平台处理器（page/driver等）
            expected_text: 预期的Toast文本（可选）
            timeout: 超时时间（秒）
            
        Returns:
            如果指定了expected_text，返回bool；否则返回检测到的Toast列表
        """
        logger.info(f"🔍 正在检测Toast消息: {expected_text or '所有Toast'}")
        
        start_time = time.time()
        detected_toasts = []
        
        while time.time() - start_time < timeout:
            current_toasts = await self._capture_toast_elements(platform_handler)
            
            for toast in current_toasts:
                if await self._is_valid_toast(toast, platform_handler):
                    toast_info = await self._analyze_toast_content(toast, platform_handler)
                    
                    if expected_text:
                        # 检查是否匹配预期文本
                        if await self._match_toast_text(toast_info, expected_text):
                            logger.info(f"✅ 检测到目标Toast: {toast_info}")
                            self.toast_history.append(toast_info)
                            return True
                    else:
                        # 记录所有检测到的Toast
                        detected_toasts.append(toast_info)
                        logger.info(f"📝 检测到Toast: {toast_info}")
            
            await asyncio.sleep(0.5)
        
        if expected_text:
            logger.warning(f"❌ 未检测到目标Toast: {expected_text}")
            return False
        else:
            return detected_toasts
    
    async def _capture_toast_elements(self, platform_handler: Any) -> List[Any]:
        """
        捕获Toast元素
        借鉴示例代码：多平台Toast捕获
        """
        toast_elements = []
        
        if hasattr(platform_handler, 'page'):
            # Web端Toast检测
            toast_elements = await self._capture_web_toasts(platform_handler.page)
        elif hasattr(platform_handler, 'driver'):
            # 移动端Toast检测
            platform = getattr(platform_handler, 'platform', 'android')
            if platform == 'android':
                toast_elements = await self._capture_android_toasts(platform_handler.driver)
            elif platform == 'ios':
                toast_elements = await self._capture_ios_toasts(platform_handler.driver)
        
        return toast_elements
    
    async def _capture_web_toasts(self, page) -> List[Any]:
        """捕获Web端Toast"""
        toast_elements = []
        toast_selectors = [
            '.toast', '.snackbar', '.message', '.notification',
            '[role="alert"]', '[aria-live="polite"]'
        ]
        
        for selector in toast_selectors:
            try:
                elements = await page.query_selector_all(selector)
                toast_elements.extend(elements)
            except:
                continue
        
        return toast_elements
    
    async def _capture_android_toasts(self, driver) -> List[Any]:
        """捕获Android Toast"""
        toast_elements = []
        try:
            # Android Toast的常见XPath
            toast_xpaths = [
                "//android.widget.Toast",
                "//*[contains(@class, 'Toast')]",
                "//*[@text]"
            ]
            
            for xpath in toast_xpaths:
                try:
                    elements = driver.find_elements(AppiumBy.XPATH, xpath)
                    # 过滤出可能是Toast的元素
                    for element in elements:
                        if await self._is_android_toast(element):
                            toast_elements.append(element)
                except:
                    continue
        except Exception as e:
            logger.debug(f"Android Toast检测失败: {e}")
        
        return toast_elements
    
    async def _capture_ios_toasts(self, driver) -> List[Any]:
        """捕获iOS Toast"""
        toast_elements = []
        try:
            # iOS 提示消息
            elements = driver.find_elements(
                AppiumBy.XPATH, "//XCUIElementTypeStaticText"
            )
            for element in elements:
                if await self._is_ios_toast(element):
                    toast_elements.append(element)
        except Exception as e:
            logger.debug(f"iOS Toast检测失败: {e}")
        
        return toast_elements
    
    async def _is_valid_toast(self, toast_element: Any, platform_handler: Any) -> bool:
        """判断是否为有效的Toast"""
        if hasattr(platform_handler, 'page'):
            # Web端Toast验证
            try:
                is_visible = await toast_element.is_visible()
                return is_visible
            except:
                return False
        elif hasattr(platform_handler, 'driver'):
            platform = getattr(platform_handler, 'platform', 'android')
            if platform == 'android':
                return await self._is_android_toast(toast_element)
            elif platform == 'ios':
                return await self._is_ios_toast(toast_element)
        return False
    
    async def _is_android_toast(self, element: Any) -> bool:
        """
        判断是否为Android Toast
        借鉴示例代码：Android Toast特征判断
        """
        try:
            is_displayed = element.is_displayed()
            is_enabled = element.get_attribute('enabled') == 'true'
            text = element.get_attribute('text')
            
            # Toast特征：有文本、可见、但不可交互
            return (is_displayed and text and not is_enabled and 
                    len(text) < 100)  # Toast文本通常较短
        except:
            return False
    
    async def _is_ios_toast(self, element: Any) -> bool:
        """
        判断是否为iOS Toast
        借鉴示例代码：iOS Toast特征判断
        """
        try:
            text = element.get_attribute('value') or element.get_attribute('label')
            is_visible = element.is_displayed()
            
            # iOS Toast特征
            return (is_visible and text and 
                   any(keyword in text.lower() for keyword in ['成功', '失败', '提示', 'toast']))
        except:
            return False
    
    async def _analyze_toast_content(
        self,
        toast_element: Any,
        platform_handler: Any
    ) -> Dict[str, Any]:
        """
        分析Toast内容
        借鉴示例代码：Toast内容提取
        """
        if hasattr(platform_handler, 'page'):
            # Web端
            try:
                text = await toast_element.inner_text()
                classes = await toast_element.get_attribute('class')
            except:
                text = "无法获取文本"
                classes = ""
        else:
            # 移动端
            try:
                text = toast_element.text
            except:
                text = element.get_attribute('text') or element.get_attribute('value') or "无法获取文本"
            classes = toast_element.get_attribute('class') or ""
        
        return {
            'text': text,
            'classes': classes,
            'timestamp': datetime.now().isoformat(),
            'platform': getattr(platform_handler, 'platform', 'web')
        }
    
    async def _match_toast_text(
        self,
        toast_info: Dict[str, Any],
        expected_text: str
    ) -> bool:
        """
        匹配Toast文本
        借鉴示例代码：文本匹配逻辑
        """
        actual_text = toast_info['text'].lower().strip()
        expected_text = expected_text.lower().strip()
        
        # 精确匹配
        if actual_text == expected_text:
            return True
        
        # 模糊匹配
        similarity = await self._calculate_text_similarity(actual_text, expected_text)
        return similarity > 0.8
    
    async def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        计算文本相似度
        借鉴示例代码：LLM辅助相似度判断
        """
        # 使用LLM判断文本相似度
        if self.llm_client:
            prompt = f"""
判断以下两个文本是否表达相同的意思：

文本1: {text1}
文本2: {text2}

请只回答"是"或"否"
"""
            try:
                if hasattr(self.llm_client, 'generate'):
                    response = await self.llm_client.generate(prompt)
                else:
                    response = self.llm_client.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '否')
                
                if "是" in response or "yes" in response.lower():
                    return 1.0
            except Exception as e:
                logger.debug(f"LLM相似度判断失败: {e}")
        
        # 简单的文本相似度计算（回退方案）
        words1 = set(text1.split())
        words2 = set(text2.split())
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return len(intersection) / len(union) if union else 0.0
    
    def get_toast_history(self) -> List[Dict[str, Any]]:
        """获取Toast历史记录"""
        return self.toast_history
    
    def clear_toast_history(self):
        """清除Toast历史记录"""
        self.toast_history = []


# 创建全局实例
toast_detector = ToastDetector()



