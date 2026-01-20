"""
智能异常处理系统
自动检测和处理测试过程中的各种异常情况
借鉴示例代码：增强异常处理能力，添加LLM辅助分类、操作前后检查、重试机制
"""
import asyncio
import random
from typing import Dict, Any, Optional, List, Callable, Awaitable
from enum import Enum
from datetime import datetime
from loguru import logger
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError
try:
    from appium.webdriver.common.exceptions import NoSuchElementException, TimeoutException
    from appium.webdriver.common.appiumby import AppiumBy
except ImportError:
    # Appium is optional, define dummy exceptions if not available
    class NoSuchElementException(Exception):
        pass
    class TimeoutException(Exception):
        pass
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


class ExceptionType(str, Enum):
    """异常类型"""
    POPUP = "popup"  # 弹窗
    CRASH = "crash"  # 崩溃
    FREEZE = "freeze"  # 卡顿
    PERMISSION = "permission"  # 权限请求
    NETWORK = "network"  # 网络异常
    TIMEOUT = "timeout"  # 超时
    ELEMENT_NOT_FOUND = "element_not_found"  # 元素未找到
    UNKNOWN = "unknown"  # 未知异常


class IntelligentExceptionHandler:
    """
    智能异常处理器
    借鉴示例代码：增强异常处理能力
    """
    
    def __init__(self, llm_client=None):
        """
        初始化异常处理器
        
        Args:
            llm_client: LLM客户端（可选，用于智能分类）
        """
        self.max_retry_attempts = 3
        self.timeout_threshold = 30  # 秒
        self.freeze_detection_time = 10  # 秒
        self.llm_client = llm_client
        self.retry_count = {}  # 记录每个操作的重试次数
        self.emergency_plans = self._load_emergency_plans()  # 应急预案
    
    def _load_emergency_plans(self) -> Dict[str, Callable]:
        """
        加载应急预案
        借鉴示例代码：应急预案系统
        """
        return {
            'popup': self._handle_popup_emergency,
            'crash': self._handle_crash_emergency,
            'freeze': self._handle_freeze_emergency,
            'permission': self._handle_permission_emergency,
            'network': self._handle_network_emergency,
            'timeout': self._handle_timeout,
            'element_not_found': self._handle_element_not_found,
            'unknown': self._handle_unknown
        }
    
    async def monitor_and_handle_exceptions(
        self,
        platform_handler: Any,
        current_operation: Callable[[], Awaitable[Any]]
    ) -> Any:
        """
        监控并处理异常
        借鉴示例代码：操作前后检查机制
        
        Args:
            platform_handler: 平台处理器（page/driver等）
            current_operation: 当前要执行的操作
            
        Returns:
            操作结果
        """
        try:
            # 执行操作前检查系统状态
            await self._pre_operation_check(platform_handler)
            
            # 执行操作
            result = await current_operation()
            
            # 操作后状态验证
            await self._post_operation_verify(platform_handler, current_operation)
            
            return result
            
        except Exception as e:
            # 分析异常类型并处理
            exception_type = await self._analyze_exception_type(e, platform_handler)
            handler = self.emergency_plans.get(exception_type, self._handle_unknown)
            
            context = self._build_context(platform_handler)
            return await handler(platform_handler, e, current_operation)
    
    async def _pre_operation_check(self, platform_handler: Any):
        """
        操作前检查
        借鉴示例代码：检查系统状态
        """
        try:
            # 检查应用是否响应
            if hasattr(platform_handler, 'page'):
                await platform_handler.page.evaluate("() => document.readyState")
            elif hasattr(platform_handler, 'driver'):
                # 移动端检查
                platform_handler.driver.current_activity
        except Exception as e:
            logger.warning(f"操作前检查失败: {e}")
    
    async def _post_operation_verify(
        self,
        platform_handler: Any,
        operation: Callable
    ):
        """
        操作后验证
        借鉴示例代码：验证操作结果
        """
        try:
            # 检查是否有弹窗
            if hasattr(platform_handler, 'page'):
                await self.detect_and_handle_popups(platform_handler.page, max_attempts=2)
        except Exception as e:
            logger.debug(f"操作后验证异常: {e}")
    
    def _build_context(self, platform_handler: Any) -> Dict[str, Any]:
        """构建上下文信息"""
        context = {}
        if hasattr(platform_handler, 'page'):
            context['page'] = platform_handler.page
            context['platform'] = 'web'
        elif hasattr(platform_handler, 'driver'):
            context['driver'] = platform_handler.driver
            context['platform'] = getattr(platform_handler, 'platform', 'android')
        return context
    
    async def handle_exception(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str = "web"
    ) -> Dict[str, Any]:
        """
        处理异常（保持向后兼容）
        
        Args:
            exception: 异常对象
            context: 上下文信息（包含page/driver等）
            platform: 平台类型
            
        Returns:
            处理结果
        """
        exception_type = await self._analyze_exception_type(exception, context.get('page') or context.get('driver'))
        logger.warning(f"检测到异常: {exception_type} - {str(exception)}")
        
        handler_map = {
            ExceptionType.POPUP: self._handle_popup,
            ExceptionType.CRASH: self._handle_crash,
            ExceptionType.FREEZE: self._handle_freeze,
            ExceptionType.PERMISSION: self._handle_permission,
            ExceptionType.NETWORK: self._handle_network,
            ExceptionType.TIMEOUT: self._handle_timeout,
            ExceptionType.ELEMENT_NOT_FOUND: self._handle_element_not_found,
            ExceptionType.UNKNOWN: self._handle_unknown
        }
        
        handler = handler_map.get(exception_type, self._handle_unknown)
        
        try:
            result = await handler(exception, context, platform)
            return {
                "success": True,
                "exception_type": exception_type.value,
                "recovered": result.get("recovered", False),
                "message": result.get("message", "异常已处理")
            }
        except Exception as e:
            logger.error(f"异常处理失败: {e}")
            return {
                "success": False,
                "exception_type": exception_type.value,
                "recovered": False,
                "message": f"异常处理失败: {str(e)}"
            }
    
    async def _analyze_exception_type(
        self,
        exception: Exception,
        platform_handler: Any
    ) -> str:
        """
        智能分析异常类型
        借鉴示例代码：LLM辅助分类 + 规则回退
        
        Args:
            exception: 异常对象
            platform_handler: 平台处理器
            
        Returns:
            异常类型字符串
        """
        exception_msg = str(exception).lower()
        platform = getattr(platform_handler, 'platform', 'web')
        if hasattr(platform_handler, 'page'):
            platform = 'web'
        elif hasattr(platform_handler, 'driver'):
            platform = getattr(platform_handler, 'platform', 'android')
        
        # 首先使用规则分类（快速）
        rule_based_type = self._rule_based_classification(exception_msg)
        
        # 如果LLM可用且异常类型不确定，使用LLM分类
        if self.llm_client and rule_based_type == 'unknown':
            try:
                llm_type = await self._llm_classify_exception(exception_msg, platform)
                if llm_type and llm_type != 'unknown':
                    return llm_type
            except Exception as e:
                logger.debug(f"LLM分类失败，使用规则分类: {e}")
        
        return rule_based_type
    
    def _rule_based_classification(self, exception_msg: str) -> str:
        """
        基于规则的异常分类
        借鉴示例代码：规则分类逻辑
        """
        # 超时异常
        if any(keyword in exception_msg for keyword in ['timeout', '超时', 'timed out']):
            return 'timeout'
        
        # 元素未找到
        if any(keyword in exception_msg for keyword in ['element not found', 'no such element', '元素未找到']):
            return 'element_not_found'
        
        # 弹窗
        popup_indicators = ['popup', 'dialog', 'modal', 'alert', '广告', '弹窗']
        if any(indicator in exception_msg for indicator in popup_indicators):
            return 'popup'
        
        # 崩溃
        crash_indicators = ['crash', 'not responding', '无响应', '崩溃', '停止运行']
        if any(indicator in exception_msg for indicator in crash_indicators):
            return 'crash'
        
        # 卡顿
        freeze_indicators = ['freeze', 'stuck', '卡顿', 'hang']
        if any(indicator in exception_msg for indicator in freeze_indicators):
            return 'freeze'
        
        # 权限
        permission_indicators = ['permission', '授权', '允许', 'denied', '权限']
        if any(indicator in exception_msg for indicator in permission_indicators):
            return 'permission'
        
        # 网络
        network_indicators = ['network', 'timeout', 'disconnected', '断网', '网络', 'connection']
        if any(indicator in exception_msg for indicator in network_indicators):
            return 'network'
        
        return 'unknown'
    
    async def _llm_classify_exception(self, exception_msg: str, platform: str) -> str:
        """
        使用LLM分类异常
        借鉴示例代码：LLM智能分类
        """
        if not self.llm_client:
            return 'unknown'
        
        prompt = f"""
分析以下自动化测试异常，判断属于哪种类型：

异常信息: {exception_msg}
平台: {platform}
当前时间: {datetime.now()}

可选类型：
- popup: 弹窗、广告遮挡
- crash: 程序崩溃、无响应
- freeze: 程序卡顿、操作超时  
- permission: 权限请求、授权弹窗
- network: 网络断开、连接超时
- timeout: 操作超时
- element_not_found: 元素未找到
- unknown: 未知异常

请只返回类型关键词：
"""
        try:
            # 这里需要根据实际的LLM客户端接口调整
            # 假设有 generate 方法
            if hasattr(self.llm_client, 'generate'):
                response = await self.llm_client.generate(prompt)
            else:
                # 使用 QwenVLClient 的方式
                response = self.llm_client.analyze_image("", prompt)
                if isinstance(response, dict):
                    response = response.get('content', 'unknown')
            return response.strip().lower() if response else 'unknown'
        except Exception as e:
            logger.debug(f"LLM分类异常: {e}")
            return 'unknown'
    
    def _classify_exception(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> ExceptionType:
        """
        分类异常类型（保持向后兼容）
        """
        # 超时异常
        if isinstance(exception, (PlaywrightTimeoutError, TimeoutException)):
            return ExceptionType.TIMEOUT
        
        # 元素未找到
        if isinstance(exception, NoSuchElementException):
            return ExceptionType.ELEMENT_NOT_FOUND
        
        # 根据异常消息判断
        error_msg = str(exception).lower()
        rule_type = self._rule_based_classification(error_msg)
        
        type_map = {
            'popup': ExceptionType.POPUP,
            'crash': ExceptionType.CRASH,
            'freeze': ExceptionType.FREEZE,
            'permission': ExceptionType.PERMISSION,
            'network': ExceptionType.NETWORK,
            'timeout': ExceptionType.TIMEOUT,
            'element_not_found': ExceptionType.ELEMENT_NOT_FOUND,
        }
        
        return type_map.get(rule_type, ExceptionType.UNKNOWN)
    
    async def _handle_popup(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理弹窗"""
        logger.info("尝试关闭弹窗...")
        
        if platform == "web":
            page = context.get("page")
            if page:
                # 尝试多种方式关闭弹窗
                popup_selectors = [
                    'button:has-text("确定")',
                    'button:has-text("OK")',
                    'button:has-text("关闭")',
                    'button:has-text("Close")',
                    '.modal-close',
                    '.popup-close',
                    '[aria-label="Close"]',
                    'button.close',
                    '.ant-modal-close',  # Ant Design
                    '.el-dialog__close',  # Element UI
                ]
                
                for selector in popup_selectors:
                    try:
                        element = await page.query_selector(selector)
                        if element:
                            await element.click(timeout=2000)
                            logger.info(f"成功关闭弹窗: {selector}")
                            return {"recovered": True, "message": "弹窗已关闭"}
                    except:
                        continue
                
                # 尝试按ESC键
                try:
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(1)
                    logger.info("尝试使用ESC键关闭弹窗")
                    return {"recovered": True, "message": "尝试关闭弹窗"}
                except:
                    pass
        
        return {"recovered": False, "message": "无法关闭弹窗"}
    
    async def _handle_crash(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理崩溃"""
        logger.warning("检测到崩溃，尝试恢复...")
        
        if platform == "web":
            page = context.get("page")
            browser = context.get("browser")
            
            if browser and page:
                try:
                    # 尝试刷新页面
                    await page.reload(timeout=10000)
                    await page.wait_for_load_state("networkidle", timeout=15000)
                    logger.info("页面已刷新")
                    return {"recovered": True, "message": "页面已刷新"}
                except:
                    # 如果刷新失败，尝试重新导航到首页
                    home_url = context.get("home_url", "about:blank")
                    try:
                        await page.goto(home_url, timeout=15000)
                        await page.wait_for_load_state("networkidle", timeout=15000)
                        logger.info(f"已导航到首页: {home_url}")
                        return {"recovered": True, "message": "已导航到首页"}
                    except:
                        pass
        
        return {"recovered": False, "message": "无法恢复崩溃"}
    
    async def _handle_freeze(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理卡顿"""
        logger.warning("检测到卡顿，等待恢复...")
        
        # 等待一段时间，看是否自动恢复
        max_wait_time = self.freeze_detection_time
        check_interval = 2
        
        for i in range(0, max_wait_time, check_interval):
            await asyncio.sleep(check_interval)
            
            if platform == "web":
                page = context.get("page")
                if page:
                    try:
                        # 检查页面是否响应
                        await page.evaluate("() => document.readyState", timeout=2000)
                        logger.info("页面已恢复响应")
                        return {"recovered": True, "message": "页面已恢复"}
                    except:
                        continue
        
        # 如果等待后仍未恢复，尝试刷新
        logger.warning("页面长时间无响应，尝试刷新...")
        return await self._handle_crash(exception, context, platform)
    
    async def _handle_permission(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理权限请求"""
        logger.info("处理权限请求...")
        
        if platform == "web":
            page = context.get("page")
            if page:
                # 尝试接受权限
                permission_selectors = [
                    'button:has-text("允许")',
                    'button:has-text("Allow")',
                    'button:has-text("同意")',
                    'button:has-text("Accept")',
                    'button[type="button"]:has-text("确定")',
                ]
                
                for selector in permission_selectors:
                    try:
                        element = await page.query_selector(selector)
                        if element:
                            await element.click(timeout=2000)
                            logger.info(f"已接受权限: {selector}")
                            return {"recovered": True, "message": "权限已接受"}
                    except:
                        continue
        
        return {"recovered": False, "message": "无法处理权限请求"}
    
    async def _handle_network(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理网络异常"""
        logger.warning("检测到网络异常，等待重试...")
        
        # 等待一段时间后重试
        await asyncio.sleep(3)
        
        if platform == "web":
            page = context.get("page")
            if page:
                try:
                    # 尝试刷新页面
                    await page.reload(timeout=15000)
                    await page.wait_for_load_state("networkidle", timeout=20000)
                    logger.info("网络已恢复")
                    return {"recovered": True, "message": "网络已恢复"}
                except:
                    pass
        
        return {"recovered": False, "message": "网络异常未恢复"}
    
    async def _handle_timeout(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理超时"""
        logger.warning("处理超时异常...")
        
        # 超时通常意味着页面加载慢或元素未出现
        # 尝试增加等待时间或刷新页面
        if platform == "web":
            page = context.get("page")
            if page:
                try:
                    # 等待更长时间
                    await page.wait_for_load_state("networkidle", timeout=30000)
                    logger.info("页面加载完成")
                    return {"recovered": True, "message": "页面已加载"}
                except:
                    # 如果仍然超时，尝试刷新
                    try:
                        await page.reload(timeout=15000)
                        await page.wait_for_load_state("networkidle", timeout=20000)
                        logger.info("页面已刷新")
                        return {"recovered": True, "message": "页面已刷新"}
                    except:
                        pass
        
        return {"recovered": False, "message": "超时未恢复"}
    
    async def _handle_element_not_found(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理元素未找到"""
        logger.warning("元素未找到，尝试等待...")
        
        # 元素未找到可能是因为页面还在加载
        # 等待一段时间后重试
        await asyncio.sleep(2)
        
        if platform == "web":
            page = context.get("page")
            if page:
                try:
                    # 等待页面稳定
                    await page.wait_for_load_state("networkidle", timeout=10000)
                    logger.info("页面已稳定")
                    return {"recovered": True, "message": "页面已稳定，可重试查找元素"}
                except:
                    pass
        
        return {"recovered": False, "message": "元素仍未找到"}
    
    async def _handle_unknown(
        self,
        exception: Exception,
        context: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """处理未知异常"""
        logger.error(f"未知异常: {str(exception)}")
        
        # 对于未知异常，尝试通用恢复策略
        if platform == "web":
            page = context.get("page")
            if page:
                try:
                    # 尝试刷新页面
                    await page.reload(timeout=15000)
                    await page.wait_for_load_state("networkidle", timeout=20000)
                    logger.info("已尝试刷新页面恢复")
                    return {"recovered": True, "message": "已尝试刷新页面"}
                except:
                    pass
        
        return {"recovered": False, "message": "未知异常，无法自动恢复"}
    
    async def detect_and_handle_popups(
        self,
        page: Page,
        max_attempts: int = 5
    ) -> bool:
        """
        主动检测并处理弹窗
        
        Args:
            page: Playwright页面对象
            max_attempts: 最大尝试次数
            
        Returns:
            是否检测到并处理了弹窗
        """
        for attempt in range(max_attempts):
            try:
                # 常见的弹窗选择器
                popup_selectors = [
                    '.modal',
                    '.popup',
                    '.dialog',
                    '[role="dialog"]',
                    '.ant-modal',
                    '.el-dialog',
                    '.toast',
                    '.notification'
                ]
                
                for selector in popup_selectors:
                    try:
                        element = await page.query_selector(selector)
                        if element:
                            # 尝试关闭
                            close_button = await element.query_selector(
                                'button:has-text("关闭"), button:has-text("确定"), button:has-text("OK"), .close, [aria-label="Close"]'
                            )
                            if close_button:
                                await close_button.click(timeout=1000)
                                logger.info(f"检测到并关闭弹窗: {selector}")
                                await asyncio.sleep(0.5)
                                return True
                    except:
                        continue
                
                # 如果没有检测到弹窗，退出
                break
                
            except Exception as e:
                logger.debug(f"弹窗检测异常: {e}")
                break
        
        return False
    
    # ========== 增强的异常处理策略（借鉴示例代码） ==========
    
    async def _handle_popup_emergency(
        self,
        platform_handler: Any,
        exception: Exception,
        failed_operation: Callable
    ) -> Any:
        """
        处理弹窗紧急情况
        借鉴示例代码：弹窗处理策略
        """
        logger.info("🪟 检测到弹窗，尝试处理...")
        
        operation_key = str(failed_operation)
        self.retry_count[operation_key] = self.retry_count.get(operation_key, 0) + 1
        
        if self.retry_count[operation_key] > self.max_retry_attempts:
            logger.warning("❌ 弹窗处理失败，跳过此操作")
            return None
        
        # 尝试关闭弹窗
        popup_closed = await self._close_popups(platform_handler)
        
        if popup_closed:
            logger.info("✅ 弹窗已关闭，重试操作...")
            await asyncio.sleep(2)
            return await failed_operation()
        else:
            logger.warning("⚠️ 无法关闭弹窗，尝试备用方案...")
            return await self._popup_alternative_plan(platform_handler, failed_operation)
    
    async def _close_popups(self, platform_handler: Any) -> bool:
        """
        尝试关闭各种弹窗
        借鉴示例代码：多策略关闭弹窗
        """
        close_attempts = [
            self._close_web_popups,
            self._close_mobile_popups,
            self._close_ad_popups,
            self._close_system_dialogs
        ]
        
        for attempt in close_attempts:
            try:
                if await attempt(platform_handler):
                    return True
            except:
                continue
        return False
    
    async def _close_web_popups(self, platform_handler: Any) -> bool:
        """关闭Web弹窗"""
        if hasattr(platform_handler, 'page'):
            page = platform_handler.page
            popup_selectors = [
                '[aria-label="关闭"]', '.close', '.modal-close', 
                '.popup-close', 'button[class*="close"]',
                '.ad-close', '.dialog-close'
            ]
            
            for selector in popup_selectors:
                try:
                    close_buttons = await page.query_selector_all(selector)
                    for button in close_buttons:
                        if await button.is_visible():
                            await button.click()
                            await asyncio.sleep(0.5)
                            return True
                except:
                    continue
            
            # 尝试按ESC键
            try:
                await page.keyboard.press('Escape')
                await asyncio.sleep(1)
                return True
            except:
                pass
        
        return False
    
    async def _close_mobile_popups(self, platform_handler: Any) -> bool:
        """关闭移动端弹窗"""
        if hasattr(platform_handler, 'driver'):
            driver = platform_handler.driver
            close_texts = ['关闭', '取消', '跳过', '知道了', 'Close', 'Cancel', 'OK', '确定']
            
            for text in close_texts:
                try:
                    close_buttons = driver.find_elements(AppiumBy.XPATH, f'//*[@text="{text}"]')
                    for button in close_buttons:
                        if button.is_displayed():
                            button.click()
                            await asyncio.sleep(0.5)
                            return True
                except:
                    continue
            
            # 尝试返回键
            try:
                driver.back()
                await asyncio.sleep(1)
                return True
            except:
                pass
        
        return False
    
    async def _close_ad_popups(self, platform_handler: Any) -> bool:
        """关闭广告弹窗"""
        # 类似上面的逻辑，专门处理广告
        return await self._close_web_popups(platform_handler)
    
    async def _close_system_dialogs(self, platform_handler: Any) -> bool:
        """关闭系统对话框"""
        # 处理系统级对话框
        return False
    
    async def _popup_alternative_plan(
        self,
        platform_handler: Any,
        failed_operation: Callable
    ) -> Any:
        """弹窗备用方案"""
        # 如果无法关闭弹窗，尝试其他方案
        logger.info("尝试备用方案...")
        return None
    
    async def _handle_crash_emergency(
        self,
        platform_handler: Any,
        exception: Exception,
        failed_operation: Callable
    ) -> Any:
        """
        处理程序崩溃
        借鉴示例代码：崩溃恢复策略
        """
        logger.warning("💥 检测到程序崩溃，尝试恢复...")
        
        # 记录崩溃信息
        crash_info = await self._capture_crash_info(platform_handler)
        logger.info(f"崩溃信息: {crash_info}")
        
        # 重启应用
        await self._restart_application(platform_handler)
        
        # 恢复测试状态
        recovered = await self._recover_test_state(platform_handler)
        
        if recovered:
            logger.info("✅ 应用恢复成功，继续测试...")
            return await failed_operation()
        else:
            logger.error("❌ 应用恢复失败，记录错误并跳过")
            await self._log_crash_details(platform_handler, exception)
            return None
    
    async def _capture_crash_info(self, platform_handler: Any) -> Dict[str, Any]:
        """捕获崩溃信息"""
        return {
            "timestamp": datetime.now().isoformat(),
            "platform": getattr(platform_handler, 'platform', 'unknown')
        }
    
    async def _restart_application(self, platform_handler: Any):
        """重启应用程序"""
        try:
            if hasattr(platform_handler, 'page'):
                # Web: 刷新页面并重新登录
                await platform_handler.page.reload()
                await asyncio.sleep(3)
                if hasattr(platform_handler, 'login') and hasattr(platform_handler, 'credentials'):
                    await platform_handler.login(platform_handler.credentials)
            elif hasattr(platform_handler, 'driver'):
                # 移动端：重启应用
                try:
                    platform_handler.driver.quit()
                except:
                    pass
                await asyncio.sleep(2)
                # 重新初始化driver（需要根据实际情况调整）
                if hasattr(platform_handler, 'initialize_driver'):
                    await platform_handler.initialize_driver()
        except Exception as e:
            logger.error(f"重启应用失败: {e}")
    
    async def _recover_test_state(self, platform_handler: Any) -> bool:
        """恢复测试状态"""
        # 这里可以添加状态恢复逻辑
        return True
    
    async def _log_crash_details(self, platform_handler: Any, exception: Exception):
        """记录崩溃详情"""
        logger.error(f"崩溃详情: {exception}")
    
    async def _handle_freeze_emergency(
        self,
        platform_handler: Any,
        exception: Exception,
        failed_operation: Callable
    ) -> Any:
        """
        处理程序卡顿
        借鉴示例代码：卡顿恢复策略
        """
        logger.warning("⏳ 检测到程序卡顿，尝试恢复...")
        
        # 尝试等待恢复
        recovered = await self._wait_for_recovery(platform_handler)
        
        if recovered:
            logger.info("✅ 程序恢复正常")
            return await failed_operation()
        
        # 尝试轻度恢复操作
        recovered = await self._light_recovery_attempts(platform_handler)
        if recovered:
            logger.info("✅ 轻度恢复成功")
            return await failed_operation()
        
        # 重度恢复：重启应用
        logger.warning("🔄 尝试重启应用...")
        await self._restart_application(platform_handler)
        return await failed_operation()
    
    async def _wait_for_recovery(self, platform_handler: Any, max_wait: int = 10) -> bool:
        """等待程序恢复"""
        for i in range(max_wait):
            try:
                if await self._is_application_responsive(platform_handler):
                    return True
                await asyncio.sleep(1)
            except:
                await asyncio.sleep(1)
        return False
    
    async def _is_application_responsive(self, platform_handler: Any) -> bool:
        """检查应用是否响应"""
        try:
            if hasattr(platform_handler, 'page'):
                await platform_handler.page.evaluate("() => document.readyState", timeout=2000)
                return True
            elif hasattr(platform_handler, 'driver'):
                platform_handler.driver.current_activity
                return True
        except:
            return False
        return False
    
    async def _light_recovery_attempts(self, platform_handler: Any) -> bool:
        """尝试轻度恢复操作"""
        recovery_attempts = [
            self._try_navigate_back,
            self._try_refresh_page,
            self._try_switch_context,
            self._try_clear_cache
        ]
        
        for attempt in recovery_attempts:
            try:
                if await attempt(platform_handler):
                    await asyncio.sleep(2)
                    if await self._is_application_responsive(platform_handler):
                        return True
            except:
                continue
        return False
    
    async def _try_navigate_back(self, platform_handler: Any) -> bool:
        """尝试返回"""
        try:
            if hasattr(platform_handler, 'page'):
                await platform_handler.page.go_back()
                return True
            elif hasattr(platform_handler, 'driver'):
                platform_handler.driver.back()
                return True
        except:
            pass
        return False
    
    async def _try_refresh_page(self, platform_handler: Any) -> bool:
        """尝试刷新页面"""
        try:
            if hasattr(platform_handler, 'page'):
                await platform_handler.page.reload()
                return True
        except:
            pass
        return False
    
    async def _try_switch_context(self, platform_handler: Any) -> bool:
        """尝试切换上下文"""
        # 移动端上下文切换
        return False
    
    async def _try_clear_cache(self, platform_handler: Any) -> bool:
        """尝试清除缓存"""
        return False
    
    async def _handle_permission_emergency(
        self,
        platform_handler: Any,
        exception: Exception,
        failed_operation: Callable
    ) -> Any:
        """
        处理权限请求
        借鉴示例代码：权限处理策略
        """
        logger.info("🔐 检测到权限请求，自动处理...")
        
        # 智能判断权限类型并处理
        permission_type = await self._identify_permission_type(platform_handler)
        await self._handle_permission_by_type(platform_handler, permission_type)
        
        # 等待权限处理完成
        await asyncio.sleep(2)
        
        # 重试原始操作
        return await failed_operation()
    
    async def _identify_permission_type(self, platform_handler: Any) -> str:
        """识别权限类型"""
        if hasattr(platform_handler, 'page'):
            try:
                page_content = await platform_handler.page.content()
                permission_keywords = {
                    'notification': ['通知', 'notification', 'alert'],
                    'location': ['位置', 'location', '地理位置'],
                    'camera': ['相机', '摄像头', 'camera'],
                    'microphone': ['麦克风', 'microphone', '录音']
                }
                
                for perm_type, keywords in permission_keywords.items():
                    if any(keyword in page_content.lower() for keyword in keywords):
                        return perm_type
            except:
                pass
        elif hasattr(platform_handler, 'driver'):
            try:
                current_activity = platform_handler.driver.current_activity
                if 'permission' in current_activity.lower():
                    return 'system_permission'
            except:
                pass
        
        return 'unknown'
    
    async def _handle_permission_by_type(
        self,
        platform_handler: Any,
        permission_type: str
    ):
        """根据权限类型处理"""
        if hasattr(platform_handler, 'page'):
            # Web权限处理
            permission_selectors = {
                'notification': 'button:has-text("允许")',
                'location': 'button:has-text("允许")',
                'camera': 'button:has-text("允许")',
                'microphone': 'button:has-text("允许")'
            }
            
            selector = permission_selectors.get(permission_type)
            if selector:
                try:
                    element = await platform_handler.page.query_selector(selector)
                    if element:
                        await element.click()
                        return
                except:
                    pass
        elif hasattr(platform_handler, 'driver'):
            # 移动端权限处理
            try:
                allow_button = platform_handler.driver.find_element(
                    AppiumBy.ID, 'com.android.packageinstaller:id/permission_allow_button'
                )
                allow_button.click()
                return
            except:
                pass
    
    async def _handle_network_emergency(
        self,
        platform_handler: Any,
        exception: Exception,
        failed_operation: Callable
    ) -> Any:
        """
        处理网络异常
        借鉴示例代码：网络异常处理 + 指数退避
        """
        logger.warning("🌐 检测到网络问题，尝试恢复...")
        
        # 检查网络连接
        network_ok = await self._check_network_connection()
        
        if not network_ok:
            logger.info("🔧 尝试修复网络连接...")
            await self._repair_network_connection()
            
            # 等待网络恢复
            for i in range(10):
                if await self._check_network_connection():
                    logger.info("✅ 网络连接恢复")
                    break
                await asyncio.sleep(3)
        
        # 重试操作，使用指数退避
        return await self._retry_with_backoff(failed_operation)
    
    async def _check_network_connection(self) -> bool:
        """检查网络连接"""
        # 这里可以添加实际的网络检查逻辑
        return True
    
    async def _repair_network_connection(self):
        """修复网络连接"""
        # 这里可以添加网络修复逻辑
        pass
    
    async def _retry_with_backoff(
        self,
        operation: Callable,
        max_retries: int = 3
    ) -> Any:
        """
        使用指数退避重试操作
        借鉴示例代码：指数退避策略
        """
        for attempt in range(max_retries):
            try:
                return await operation()
            except Exception as e:
                if attempt == max_retries - 1:
                    raise e
                wait_time = (2 ** attempt) + random.random()
                logger.info(f"⏰ 第{attempt+1}次重试，等待{wait_time:.1f}秒...")
                await asyncio.sleep(wait_time)


# 创建全局实例
exception_handler = IntelligentExceptionHandler()


