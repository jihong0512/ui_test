"""
智能滚动处理器
借鉴示例代码：完整的滚动处理系统
"""
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger

try:
    from appium.webdriver.common.appiumby import AppiumBy
    APPIUM_AVAILABLE = True
except ImportError:
    APPIUM_AVAILABLE = False
    AppiumBy = None


class SmartScrollHandler:
    """
    智能滚动处理器
    借鉴示例代码：完整的滚动处理系统
    """
    
    def __init__(self, llm_client=None):
        """
        初始化智能滚动处理器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.scroll_history = []
    
    async def intelligent_scroll(
        self,
        platform_handler,
        target_element=None,
        scroll_direction="down",
        max_attempts=10
    ) -> bool:
        """
        智能滚动处理
        借鉴示例代码：智能滚动主方法
        
        Args:
            platform_handler: 平台处理器（page/driver等）
            target_element: 目标元素（可选）
            scroll_direction: 滚动方向（down/up/left/right）
            max_attempts: 最大尝试次数
            
        Returns:
            是否成功
        """
        logger.info(f"🔄 执行智能滚动: {scroll_direction}")
        
        platform = getattr(platform_handler, 'platform', None)
        if not platform:
            # 尝试从handler类型推断平台
            if hasattr(platform_handler, 'page'):
                platform = 'web'
            elif hasattr(platform_handler, 'driver'):
                platform = 'android'  # 默认android，实际使用时需要指定
        
        scroll_strategies = {
            'web': self._web_scroll_strategy,
            'android': self._android_scroll_strategy,
            'ios': self._ios_scroll_strategy
        }
        
        strategy = scroll_strategies.get(platform)
        if not strategy:
            logger.warning(f"不支持的平台: {platform}")
            return False
        
        for attempt in range(max_attempts):
            logger.info(f"  滚动尝试 {attempt + 1}/{max_attempts}")
            
            # 检查是否找到目标元素
            if target_element and await self._is_target_visible(platform_handler, target_element):
                logger.info("✅ 找到目标元素，停止滚动")
                return True
            
            # 执行滚动
            scroll_success = await strategy(platform_handler, scroll_direction, attempt)
            
            if not scroll_success:
                logger.warning("❌ 滚动失败，尝试备用策略")
                return await self._fallback_scroll(platform_handler, scroll_direction)
            
            # 检查是否到达边界
            if await self._is_scroll_boundary(platform_handler, scroll_direction):
                logger.info("📏 检测到滚动边界，停止滚动")
                return target_element is None  # 如果没有目标元素，到达边界也算成功
            
            await asyncio.sleep(1)  # 等待滚动完成
        
        logger.warning("❌ 达到最大滚动尝试次数")
        return False
    
    async def _web_scroll_strategy(self, platform_handler, direction, attempt):
        """Web端滚动策略"""
        page = platform_handler.page
        
        try:
            scroll_amount = 500 + (attempt * 100)  # 动态调整滚动距离
            
            if direction == "down":
                await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
            elif direction == "up":
                await page.evaluate(f"window.scrollBy(0, -{scroll_amount})")
            elif direction == "left":
                await page.evaluate(f"window.scrollBy(-{scroll_amount}, 0)")
            elif direction == "right":
                await page.evaluate(f"window.scrollBy({scroll_amount}, 0)")
            
            # 检查滚动是否生效
            new_position = await page.evaluate("window.pageYOffset || window.scrollY")
            self.scroll_history.append({
                'direction': direction,
                'position': new_position,
                'timestamp': datetime.now().isoformat()
            })
            
            return True
        except Exception as e:
            logger.debug(f"Web滚动失败: {e}")
            return False
    
    async def _android_scroll_strategy(self, platform_handler, direction, attempt):
        """Android端滚动策略"""
        driver = platform_handler.driver
        
        try:
            window_size = driver.get_window_size()
            scroll_duration = 500 + (attempt * 100)
            
            if direction == "down":
                driver.swipe(
                    window_size['width'] * 0.5,  # 中点x
                    window_size['height'] * 0.7, # 起始y (70%位置)
                    window_size['width'] * 0.5,  # 终点x
                    window_size['height'] * 0.3, # 终点y (30%位置)
                    scroll_duration
                )
            elif direction == "up":
                driver.swipe(
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.3,
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.7,
                    scroll_duration
                )
            elif direction == "left":
                driver.swipe(
                    window_size['width'] * 0.7,
                    window_size['height'] * 0.5,
                    window_size['width'] * 0.3,
                    window_size['height'] * 0.5,
                    scroll_duration
                )
            elif direction == "right":
                driver.swipe(
                    window_size['width'] * 0.3,
                    window_size['height'] * 0.5,
                    window_size['width'] * 0.7,
                    window_size['height'] * 0.5,
                    scroll_duration
                )
            
            return True
        except Exception as e:
            logger.debug(f"Android滚动失败: {e}")
            return False
    
    async def _ios_scroll_strategy(self, platform_handler, direction, attempt):
        """iOS端滚动策略"""
        driver = platform_handler.driver
        
        try:
            # iOS使用W3C Actions API
            if direction == "down":
                driver.execute_script("mobile: scroll", {"direction": "down"})
            elif direction == "up":
                driver.execute_script("mobile: scroll", {"direction": "up"})
            elif direction == "left":
                driver.execute_script("mobile: scroll", {"direction": "left"})
            elif direction == "right":
                driver.execute_script("mobile: scroll", {"direction": "right"})
            
            return True
        except Exception as e:
            logger.debug(f"iOS滚动失败: {e}")
            return await self._ios_fallback_scroll(driver, direction)
    
    async def _ios_fallback_scroll(self, driver, direction):
        """iOS滚动备选方案"""
        try:
            window_size = driver.get_window_size()
            if direction == "down":
                driver.swipe(
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.7,
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.3,
                    500
                )
            elif direction == "up":
                driver.swipe(
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.3,
                    window_size['width'] * 0.5,
                    window_size['height'] * 0.7,
                    500
                )
            return True
        except:
            return False
    
    async def _is_target_visible(self, platform_handler, target_element) -> bool:
        """检查目标元素是否可见"""
        try:
            if hasattr(platform_handler, 'page'):
                # Web端
                if isinstance(target_element, str):
                    element = await platform_handler.page.query_selector(target_element)
                    return element and await element.is_visible()
                else:
                    return await target_element.is_visible()
            elif hasattr(platform_handler, 'driver'):
                # 移动端
                if isinstance(target_element, str):
                    element = platform_handler.driver.find_element(AppiumBy.XPATH, target_element)
                    return element.is_displayed()
                else:
                    return target_element.is_displayed()
        except:
            return False
    
    async def _is_scroll_boundary(self, platform_handler, direction) -> bool:
        """检查是否到达滚动边界"""
        if hasattr(platform_handler, 'page'):
            return await self._check_web_scroll_boundary(platform_handler.page, direction)
        else:
            # 移动端通过内容变化检测边界
            return await self._check_mobile_scroll_boundary(platform_handler, direction)
    
    async def _check_web_scroll_boundary(self, page, direction) -> bool:
        """检查Web滚动边界"""
        try:
            viewport_height = await page.evaluate("window.innerHeight")
            total_height = await page.evaluate("document.body.scrollHeight")
            current_position = await page.evaluate("window.pageYOffset || window.scrollY")
            
            if direction == "down":
                return current_position + viewport_height >= total_height - 10  # 接近底部
            elif direction == "up":
                return current_position <= 10  # 接近顶部
            
            return False
        except:
            return False
    
    async def _check_mobile_scroll_boundary(self, platform_handler, direction) -> bool:
        """检查移动端滚动边界"""
        # 通过检测内容是否变化来判断边界
        previous_content = getattr(platform_handler, '_last_scroll_content', '')
        current_content = await self._get_page_content_summary(platform_handler)
        
        platform_handler._last_scroll_content = current_content
        
        # 如果内容没有变化，可能到达边界
        return previous_content == current_content
    
    async def _get_page_content_summary(self, platform_handler) -> str:
        """获取页面内容摘要用于比较"""
        try:
            if hasattr(platform_handler, 'page'):
                content = await platform_handler.page.content()
                return content[:500]  # 取前500字符作为摘要
            else:
                # 移动端获取页面源码
                return platform_handler.driver.page_source[:500]
        except:
            return ""
    
    async def _fallback_scroll(self, platform_handler, direction) -> bool:
        """滚动备用策略"""
        # 尝试使用键盘方向键（Web端）
        if hasattr(platform_handler, 'page'):
            try:
                if direction == "down":
                    await platform_handler.page.keyboard.press('ArrowDown')
                elif direction == "up":
                    await platform_handler.page.keyboard.press('ArrowUp')
                elif direction == "left":
                    await platform_handler.page.keyboard.press('ArrowLeft')
                elif direction == "right":
                    await platform_handler.page.keyboard.press('ArrowRight')
                return True
            except:
                pass
        
        return False
    
    def get_scroll_history(self) -> List[Dict[str, Any]]:
        """获取滚动历史记录"""
        return self.scroll_history
    
    def clear_scroll_history(self):
        """清除滚动历史记录"""
        self.scroll_history = []


# 创建全局实例
smart_scroll_handler = SmartScrollHandler()



