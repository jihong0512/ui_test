"""
手势操作处理器
借鉴示例代码：完整的手势处理系统
"""
import asyncio
from typing import Dict, Any, Optional, List
from loguru import logger

try:
    from appium.webdriver.common.appiumby import AppiumBy
    from appium.webdriver.common.multi_action import MultiAction
    from appium.webdriver.common.touch_action import TouchAction
    APPIUM_AVAILABLE = True
except ImportError:
    APPIUM_AVAILABLE = False
    AppiumBy = None
    MultiAction = None
    TouchAction = None


class GestureHandler:
    """
    手势操作处理器
    借鉴示例代码：完整的手势处理系统
    """
    
    def __init__(self, llm_client=None):
        """
        初始化手势处理器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
    
    async def perform_complex_gesture(
        self,
        platform_handler,
        gesture_type: str,
        **kwargs
    ) -> bool:
        """
        执行复杂手势操作
        借鉴示例代码：复杂手势主方法
        
        Args:
            platform_handler: 平台处理器
            gesture_type: 手势类型
            **kwargs: 其他参数
            
        Returns:
            是否成功
        """
        gesture_handlers = {
            'swipe_delete': self._swipe_to_delete,
            'pinch_zoom': self._pinch_zoom,
            'double_tap': self._double_tap,
            'long_press': self._long_press,
            'carousel_navigation': self._navigate_carousel
        }
        
        handler = gesture_handlers.get(gesture_type)
        if not handler:
            logger.warning(f"❌ 不支持的手势类型: {gesture_type}")
            return False
        
        return await handler(platform_handler, **kwargs)
    
    async def _swipe_to_delete(
        self,
        platform_handler,
        element_info=None,
        swipe_direction="left"
    ) -> bool:
        """
        右滑/左滑出现删除按钮
        借鉴示例代码：滑动删除操作
        """
        logger.info(f"👆 执行滑动删除操作: {swipe_direction}")
        
        if hasattr(platform_handler, 'page'):
            return await self._web_swipe_delete(platform_handler, element_info, swipe_direction)
        else:
            return await self._mobile_swipe_delete(platform_handler, element_info, swipe_direction)
    
    async def _web_swipe_delete(self, platform_handler, element_info, direction):
        """Web端滑动删除"""
        page = platform_handler.page
        
        try:
            # 找到目标元素
            if element_info and element_info.get('selector'):
                element = await page.query_selector(element_info['selector'])
            else:
                # 使用LLM智能选择可删除的元素
                element = await self._find_swipeable_element(page)
            
            if not element:
                logger.warning("❌ 未找到可滑动的元素")
                return False
            
            # 获取元素位置和大小
            bounding_box = await element.bounding_box()
            if not bounding_box:
                return False
            
            # 计算滑动起始和结束点
            start_x, start_y, end_x, end_y = self._calculate_swipe_coordinates(
                bounding_box, direction
            )
            
            # 执行滑动操作
            await page.mouse.move(start_x, start_y)
            await page.mouse.down()
            await page.mouse.move(end_x, end_y, steps=10)  # 分步移动模拟滑动
            await page.mouse.up()
            
            # 等待删除按钮出现
            await asyncio.sleep(1)
            
            # 点击删除按钮
            delete_success = await self._click_delete_button(page)
            
            if delete_success:
                logger.info("✅ 滑动删除成功")
                return True
            else:
                logger.warning("❌ 未找到删除按钮")
                return False
            
        except Exception as e:
            logger.debug(f"Web滑动删除失败: {e}")
            return False
    
    async def _mobile_swipe_delete(self, platform_handler, element_info, direction):
        """移动端滑动删除"""
        driver = platform_handler.driver
        
        try:
            # 找到目标元素
            if element_info and element_info.get('resource_id'):
                element = driver.find_element(AppiumBy.ID, element_info['resource_id'])
            elif element_info and element_info.get('xpath'):
                element = driver.find_element(AppiumBy.XPATH, element_info['xpath'])
            else:
                element = await self._find_mobile_swipeable_element(driver)
            
            if not element:
                return False
            
            # 获取元素位置
            location = element.location
            size = element.size
            
            # 计算滑动坐标
            if direction == "left":
                # 左滑出现删除（从右向左滑）
                start_x = location['x'] + size['width'] * 0.8
                end_x = location['x'] + size['width'] * 0.2
                start_y = location['y'] + size['height'] * 0.5
                end_y = start_y
            elif direction == "right":
                # 右滑出现删除（从左向右滑）
                start_x = location['x'] + size['width'] * 0.2
                end_x = location['x'] + size['width'] * 0.8
                start_y = location['y'] + size['height'] * 0.5
                end_y = start_y
            
            # 执行滑动
            driver.swipe(start_x, start_y, end_x, end_y, 800)
            
            # 等待删除按钮出现
            await asyncio.sleep(1)
            
            # 点击删除按钮
            return await self._click_mobile_delete_button(driver)
            
        except Exception as e:
            logger.debug(f"移动端滑动删除失败: {e}")
            return False
    
    def _calculate_swipe_coordinates(self, bounding_box, direction):
        """计算滑动坐标"""
        center_x = bounding_box['x'] + bounding_box['width'] / 2
        center_y = bounding_box['y'] + bounding_box['height'] / 2
        
        if direction == "left":
            return (
                center_x + bounding_box['width'] * 0.3,  # 起始x
                center_y,                                # 起始y
                center_x - bounding_box['width'] * 0.3,  # 结束x
                center_y                                 # 结束y
            )
        elif direction == "right":
            return (
                center_x - bounding_box['width'] * 0.3,
                center_y,
                center_x + bounding_box['width'] * 0.3,
                center_y
            )
        else:
            return center_x, center_y, center_x, center_y
    
    async def _find_swipeable_element(self, page):
        """智能查找可滑动的元素"""
        # 常见的可滑动元素选择器
        swipeable_selectors = [
            '.list-item', '.item', '[data-swipeable]', 
            '.swipe-item', '.drag-item', 'li'
        ]
        
        for selector in swipeable_selectors:
            elements = await page.query_selector_all(selector)
            for element in elements[:5]:  # 检查前5个元素
                if await element.is_visible():
                    return element
        
        # 使用LLM分析页面结构
        return await self._llm_find_swipeable_element(page)
    
    async def _llm_find_swipeable_element(self, page):
        """使用LLM智能查找可滑动元素"""
        if not self.llm:
            return None
        
        page_content = await page.content()
        
        prompt = f"""
分析以下HTML页面，找出最适合进行滑动删除操作的元素：

{page_content[:3000]}

请识别：
1. 列表项或可删除的项目
2. 具有交互性的元素
3. 可能支持滑动手势的元素

返回最适合的CSS选择器：
"""
        try:
            if hasattr(self.llm, 'generate'):
                response = await self.llm.generate(prompt)
            else:
                response = self.llm.analyze_image("", prompt)
                if isinstance(response, dict):
                    response = response.get('content', '')
            
            selector = response.strip()
            
            if selector and not selector.startswith('抱歉'):
                element = await page.query_selector(selector)
                if element:
                    return element
        except:
            pass
        
        return None
    
    async def _find_mobile_swipeable_element(self, driver):
        """查找移动端可滑动元素"""
        # 常见的移动端列表项
        try:
            elements = driver.find_elements(AppiumBy.XPATH, "//android.widget.ListView//android.widget.TextView")
            if elements:
                return elements[0]
        except:
            pass
        return None
    
    async def _click_delete_button(self, page):
        """点击删除按钮"""
        delete_selectors = [
            '.delete', '.remove', '.btn-delete', 
            '[aria-label*="删除"]', 'button:has-text("删除")',
            'button:has-text("Delete")', '.ant-btn-danger'
        ]
        
        for selector in delete_selectors:
            try:
                buttons = await page.query_selector_all(selector)
                for button in buttons:
                    if await button.is_visible():
                        await button.click()
                        await asyncio.sleep(1)
                        return True
            except:
                continue
        
        return False
    
    async def _click_mobile_delete_button(self, driver):
        """点击移动端删除按钮"""
        if not APPIUM_AVAILABLE:
            return False
        
        delete_texts = ['删除', 'Delete', 'Remove', '移除']
        
        for text in delete_texts:
            try:
                buttons = driver.find_elements(AppiumBy.XPATH, f'//*[@text="{text}"]')
                for button in buttons:
                    if button.is_displayed():
                        button.click()
                        await asyncio.sleep(1)
                        return True
            except:
                continue
        
        return False
    
    async def _pinch_zoom(
        self,
        platform_handler,
        zoom_type="in",
        element_info=None
    ) -> bool:
        """
        缩放操作
        借鉴示例代码：缩放操作
        """
        logger.info(f"🔍 执行缩放操作: {zoom_type}")
        
        if hasattr(platform_handler, 'page'):
            return await self._web_pinch_zoom(platform_handler, zoom_type)
        else:
            return await self._mobile_pinch_zoom(platform_handler, zoom_type, element_info)
    
    async def _web_pinch_zoom(self, platform_handler, zoom_type):
        """Web端缩放"""
        page = platform_handler.page
        
        try:
            # Web端通常使用Ctrl+滚轮或Ctrl+加减键进行缩放
            if zoom_type == "in":
                # 放大
                await page.keyboard.down('Control')
                await page.keyboard.press('+')
                await page.keyboard.up('Control')
            elif zoom_type == "out":
                # 缩小
                await page.keyboard.down('Control')
                await page.keyboard.press('-')
                await page.keyboard.up('Control')
            
            await asyncio.sleep(1)
            return True
        except Exception as e:
            logger.debug(f"Web缩放失败: {e}")
            return False
    
    async def _mobile_pinch_zoom(self, platform_handler, zoom_type, element_info):
        """移动端捏合缩放"""
        driver = platform_handler.driver
        
        try:
            # 获取窗口尺寸
            window_size = driver.get_window_size()
            center_x = window_size['width'] * 0.5
            center_y = window_size['height'] * 0.5
            
            if zoom_type == "in":
                # 放大：从中心向外移动
                driver.pinch(center_x, center_y, 1.5)  # 缩放因子1.5
            elif zoom_type == "out":
                # 缩小：从外向中心移动
                driver.zoom(center_x, center_y, 0.67)  # 缩放因子0.67
            
            await asyncio.sleep(1)
            return True
        except Exception as e:
            logger.debug(f"移动端缩放失败: {e}")
            return await self._mobile_fallback_zoom(driver, zoom_type)
    
    async def _mobile_fallback_zoom(self, driver, zoom_type):
        """移动端缩放备选方案"""
        if not APPIUM_AVAILABLE:
            return False
        
        try:
            # 使用多点触控模拟捏合手势
            window_size = driver.get_window_size()
            center_x = window_size['width'] * 0.5
            center_y = window_size['height'] * 0.5
            
            if zoom_type == "in":
                # 放大：两个手指从中心向外移动
                finger1 = TouchAction(driver)
                finger1.press(x=center_x, y=center_y).move_to(x=center_x-100, y=center_y-100).release()
                
                finger2 = TouchAction(driver)
                finger2.press(x=center_x, y=center_y).move_to(x=center_x+100, y=center_y+100).release()
                
                multi_action = MultiAction(driver)
                multi_action.add(finger1, finger2)
                multi_action.perform()
                
            elif zoom_type == "out":
                # 缩小：两个手指从外向中心移动
                finger1 = TouchAction(driver)
                finger1.press(x=center_x-100, y=center_y-100).move_to(x=center_x, y=center_y).release()
                
                finger2 = TouchAction(driver)
                finger2.press(x=center_x+100, y=center_y+100).move_to(x=center_x, y=center_y).release()
                
                multi_action = MultiAction(driver)
                multi_action.add(finger1, finger2)
                multi_action.perform()
            
            await asyncio.sleep(1)
            return True
        except Exception as e:
            logger.debug(f"移动端备选缩放失败: {e}")
            return False
    
    async def _double_tap(self, platform_handler, element_info=None) -> bool:
        """双击操作"""
        logger.info("👆 执行双击操作")
        # 实现双击逻辑
        return False
    
    async def _long_press(self, platform_handler, element_info=None, duration=2000) -> bool:
        """长按操作"""
        logger.info(f"👆 执行长按操作: {duration}ms")
        # 实现长按逻辑
        return False
    
    async def _navigate_carousel(
        self,
        platform_handler,
        carousel_info=None,
        max_items=10
    ) -> bool:
        """
        遍历轮播图
        借鉴示例代码：轮播图遍历
        """
        logger.info("🎠 开始遍历轮播图")
        
        if hasattr(platform_handler, 'page'):
            return await self._web_carousel_navigation(platform_handler, carousel_info, max_items)
        else:
            return await self._mobile_carousel_navigation(platform_handler, carousel_info, max_items)
    
    async def _web_carousel_navigation(self, platform_handler, carousel_info, max_items):
        """Web端轮播图遍历"""
        page = platform_handler.page
        
        try:
            # 查找轮播图容器
            carousel = await self._find_carousel_element(page, carousel_info)
            if not carousel:
                logger.warning("❌ 未找到轮播图")
                return False
            
            visited_items = []
            
            for i in range(max_items):
                logger.info(f"  浏览轮播图第 {i+1} 项")
                
                # 获取当前轮播项信息
                current_item = await self._get_current_carousel_item(page, carousel)
                if not current_item:
                    break
                
                item_info = await self._analyze_carousel_item(current_item)
                
                # 检查是否重复（轮播图可能循环）
                if item_info in visited_items:
                    logger.info("🔄 检测到轮播图循环，停止遍历")
                    break
                
                visited_items.append(item_info)
                
                # 点击当前项（如果需要）
                await self._interact_with_carousel_item(current_item)
                
                # 滑动到下一项
                if not await self._navigate_to_next_carousel_item(page, carousel):
                    logger.warning("❌ 无法切换到下一项")
                    break
                
                await asyncio.sleep(1)  # 等待切换动画
            
            logger.info(f"✅ 成功遍历 {len(visited_items)} 个轮播项")
            return len(visited_items) > 0
            
        except Exception as e:
            logger.debug(f"轮播图遍历失败: {e}")
            return False
    
    async def _mobile_carousel_navigation(self, platform_handler, carousel_info, max_items):
        """移动端轮播图遍历"""
        driver = platform_handler.driver
        
        try:
            # 查找轮播图
            carousel = await self._find_mobile_carousel(driver, carousel_info)
            if not carousel:
                return False
            
            visited_items = []
            window_size = driver.get_window_size()
            
            for i in range(max_items):
                logger.info(f"  浏览移动端轮播图第 {i+1} 项")
                
                # 获取当前项信息
                current_item_info = await self._get_mobile_carousel_item_info(driver)
                if not current_item_info:
                    break
                
                # 检查重复
                if current_item_info in visited_items:
                    logger.info("🔄 检测到轮播图循环")
                    break
                
                visited_items.append(current_item_info)
                
                # 点击当前项
                await self._tap_mobile_carousel_item(driver, carousel)
                
                # 滑动到下一项
                driver.swipe(
                    window_size['width'] * 0.8,  # 从右侧80%位置
                    window_size['height'] * 0.5, # 垂直居中
                    window_size['width'] * 0.2,  # 到左侧20%位置
                    window_size['height'] * 0.5, # 垂直居中
                    500  # 持续时间
                )
                
                await asyncio.sleep(2)  # 等待切换
            
            logger.info(f"✅ 移动端轮播图遍历完成: {len(visited_items)} 项")
            return len(visited_items) > 0
            
        except Exception as e:
            logger.debug(f"移动端轮播图遍历失败: {e}")
            return False
    
    async def _find_carousel_element(self, page, carousel_info):
        """查找轮播图元素"""
        # 常见的轮播图选择器
        carousel_selectors = [
            '.carousel', '.slider', '.swiper', 
            '[data-carousel]', '.slick-slider',
            '.ant-carousel', '.el-carousel'
        ]
        
        if carousel_info and carousel_info.get('selector'):
            carousel_selectors.insert(0, carousel_info['selector'])
        
        for selector in carousel_selectors:
            try:
                element = await page.query_selector(selector)
                if element and await element.is_visible():
                    return element
            except:
                continue
        
        # 使用LLM智能查找
        return await self._llm_find_carousel(page)
    
    async def _llm_find_carousel(self, page):
        """使用LLM智能查找轮播图"""
        if not self.llm:
            return None
        
        page_content = await page.content()
        
        prompt = f"""
分析以下HTML页面，找出轮播图（carousel/slider）元素：

{page_content[:3000]}

轮播图特征：
- 包含多个可切换的图片或内容项
- 通常有指示器小点或左右箭头
- 可能包含滑动相关的类名

返回最可能是轮播图的CSS选择器：
"""
        try:
            if hasattr(self.llm, 'generate'):
                response = await self.llm.generate(prompt)
            else:
                response = self.llm.analyze_image("", prompt)
                if isinstance(response, dict):
                    response = response.get('content', '')
            
            selector = response.strip()
            
            if selector and not selector.startswith('抱歉'):
                element = await page.query_selector(selector)
                if element:
                    return element
        except:
            pass
        
        return None
    
    async def _get_current_carousel_item(self, page, carousel):
        """获取当前轮播项"""
        # 常见的当前项选择器
        current_item_selectors = [
            '.slick-active', '.swiper-slide-active', 
            '.active', '.current', '[aria-hidden="false"]'
        ]
        
        for selector in current_item_selectors:
            try:
                # 在轮播图内查找
                item = await carousel.query_selector(selector)
                if item and await item.is_visible():
                    return item
            except:
                continue
        
        # 如果没有找到明确的活动项，返回轮播图中的第一个可见项
        all_items = await carousel.query_selector_all('*')
        for item in all_items[:10]:  # 检查前10个元素
            if await item.is_visible():
                return item
        
        return None
    
    async def _analyze_carousel_item(self, item):
        """分析轮播项内容"""
        try:
            text = await item.inner_text()
            # 取前50个字符作为标识
            return text[:50] if text else "无文本内容"
        except:
            return "无法获取内容"
    
    async def _interact_with_carousel_item(self, item):
        """与轮播项交互"""
        try:
            # 点击轮播项
            await item.click()
            await asyncio.sleep(1)
            return True
        except:
            # 如果点击失败，可能是只读展示
            return False
    
    async def _navigate_to_next_carousel_item(self, page, carousel):
        """切换到下一个轮播项"""
        # 尝试使用右箭头
        next_arrows = [
            '.carousel-control-next', '.slick-next', 
            '.swiper-button-next', '.next', '.arrow-right'
        ]
        
        for selector in next_arrows:
            try:
                next_btn = await carousel.query_selector(selector)
                if not next_btn:
                    next_btn = await page.query_selector(selector)
                
                if next_btn and await next_btn.is_visible():
                    await next_btn.click()
                    return True
            except:
                continue
        
        # 如果没有箭头，尝试向右滑动
        try:
            bounding_box = await carousel.bounding_box()
            if bounding_box:
                start_x = bounding_box['x'] + bounding_box['width'] * 0.8
                start_y = bounding_box['y'] + bounding_box['height'] * 0.5
                end_x = bounding_box['x'] + bounding_box['width'] * 0.2
                end_y = start_y
                
                await page.mouse.move(start_x, start_y)
                await page.mouse.down()
                await page.mouse.move(end_x, end_y, steps=10)
                await page.mouse.up()
                return True
        except:
            pass
        
        return False
    
    async def _find_mobile_carousel(self, driver, carousel_info):
        """查找移动端轮播图"""
        # 简化实现
        return True
    
    async def _get_mobile_carousel_item_info(self, driver):
        """获取移动端轮播项信息"""
        # 简化实现
        return "item_info"
    
    async def _tap_mobile_carousel_item(self, driver, carousel):
        """点击移动端轮播项"""
        # 简化实现
        pass


# 创建全局实例
gesture_handler = GestureHandler()



