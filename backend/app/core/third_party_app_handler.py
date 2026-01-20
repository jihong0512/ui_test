"""
第三方应用跳转和返回系统
借鉴示例代码：处理应用间跳转和返回
"""
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from urllib.parse import urlparse
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class AppStateTracker:
    """应用状态跟踪器"""
    
    def __init__(self):
        self.state_history = []
        self.return_strategies = {}
    
    async def capture_app_state(self, platform_handler) -> Dict[str, Any]:
        """捕获当前应用状态"""
        state = {
            'timestamp': datetime.now().isoformat(),
            'platform': platform_handler.platform
        }
        
        if platform_handler.platform == 'web':
            state.update(await self._capture_web_app_state(platform_handler.page))
        else:
            state.update(await self._capture_mobile_app_state(platform_handler.driver))
        
        self.state_history.append(state)
        return state
    
    async def _capture_web_app_state(self, page) -> Dict[str, Any]:
        """捕获Web应用状态"""
        try:
            return {
                'app_name': await page.title(),
                'app_identifier': page.url,
                'url': page.url,
                'page_title': await page.title(),
                'domain': urlparse(page.url).netloc
            }
        except:
            return {'app_name': '未知', 'app_identifier': '未知'}
    
    async def _capture_mobile_app_state(self, driver) -> Dict[str, Any]:
        """捕获移动端应用状态"""
        try:
            return {
                'app_name': driver.current_activity,
                'app_identifier': driver.current_package,
                'activity': driver.current_activity,
                'package': driver.current_package
            }
        except:
            return {'app_name': '未知', 'app_identifier': '未知'}
    
    def store_return_strategy(self, target_app: str, strategy: Dict):
        """存储返回策略"""
        self.return_strategies[target_app] = strategy
    
    def get_return_strategy(self, target_app: str) -> Optional[Dict]:
        """获取返回策略"""
        return self.return_strategies.get(target_app)


class ThirdPartyAppHandler:
    """
    第三方应用跳转和返回系统
    借鉴示例代码：处理应用间跳转和返回
    """
    
    def __init__(self, llm_client=None):
        """
        初始化第三方应用处理器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.app_state_tracker = AppStateTracker()
    
    async def navigate_to_third_party_app(
        self,
        platform_handler,
        target_app: str,
        return_strategy: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        跳转到第三方应用
        
        Args:
            platform_handler: 平台处理器
            target_app: 目标应用名称
            return_strategy: 返回策略
            
        Returns:
            跳转结果
        """
        logger.info(f"🌐 跳转到第三方应用: {target_app}")
        
        # 记录当前应用状态
        current_state = await self.app_state_tracker.capture_app_state(platform_handler)
        
        # 执行跳转
        jump_success = await self._perform_app_jump(platform_handler, target_app)
        
        if not jump_success:
            return {'success': False, 'error': '跳转到第三方应用失败'}
        
        # 验证是否成功跳转
        await asyncio.sleep(3)  # 等待跳转完成
        new_state = await self.app_state_tracker.capture_app_state(platform_handler)
        
        jump_verified = await self._verify_app_jump(current_state, new_state, target_app)
        
        if jump_verified:
            logger.info(f"✅ 成功跳转到 {target_app}")
            
            # 存储返回策略
            if return_strategy:
                self.app_state_tracker.store_return_strategy(target_app, return_strategy)
            
            return {
                'success': True,
                'target_app': target_app,
                'return_strategy': return_strategy,
                'original_state': current_state
            }
        else:
            return {'success': False, 'error': '跳转验证失败'}
    
    async def return_to_test_app(
        self,
        platform_handler,
        original_app_info: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        返回到测试应用
        
        Args:
            platform_handler: 平台处理器
            original_app_info: 原始应用信息
            
        Returns:
            返回结果
        """
        logger.info("🔙 尝试返回到测试应用...")
        
        # 获取当前应用状态
        current_state = await self.app_state_tracker.capture_app_state(platform_handler)
        
        # 尝试多种返回策略
        return_strategies = [
            self._try_back_navigation,
            self._try_home_and_relaunch,
            self._try_recent_apps_switch,
            self._try_direct_launch
        ]
        
        for strategy in return_strategies:
            logger.info(f"  尝试返回策略: {strategy.__name__}")
            
            return_success = await strategy(platform_handler, original_app_info)
            
            if return_success:
                # 验证是否成功返回
                await asyncio.sleep(3)
                new_state = await self.app_state_tracker.capture_app_state(platform_handler)
                
                if await self._verify_return_to_test_app(new_state, original_app_info):
                    logger.info("✅ 成功返回测试应用")
                    return {'success': True, 'strategy_used': strategy.__name__}
            
            await asyncio.sleep(1)
        
        return {'success': False, 'error': '所有返回策略都失败'}
    
    async def _perform_app_jump(self, platform_handler, target_app: str) -> bool:
        """执行应用跳转"""
        app_jump_handlers = {
            'web': self._web_app_jump,
            'android': self._android_app_jump,
            'ios': self._ios_app_jump
        }
        
        handler = app_jump_handlers.get(platform_handler.platform)
        if not handler:
            return False
        
        return await handler(platform_handler, target_app)
    
    async def _web_app_jump(self, platform_handler, target_app: str) -> bool:
        """Web端应用跳转"""
        page = platform_handler.page
        
        try:
            # Web端跳转通常是打开新标签页或重定向
            app_urls = {
                'settings': 'chrome://settings/',
                'google': 'https://www.google.com',
                'wechat': 'https://wx.qq.com/',
                'weibo': 'https://weibo.com/',
                'baidu': 'https://www.baidu.com'
            }
            
            url = app_urls.get(target_app.lower())
            if url:
                await page.goto(url)
                return True
            else:
                # 使用LLM智能判断如何跳转
                return await self._llm_web_app_jump(page, target_app)
                
        except Exception as e:
            logger.error(f"Web应用跳转失败: {e}")
            return False
    
    async def _llm_web_app_jump(self, page, target_app: str) -> bool:
        """使用LLM智能判断Web应用跳转"""
        if not self.llm:
            return False
        
        try:
            prompt = f"如何跳转到Web应用 '{target_app}'？请返回URL或跳转方法。"
            if hasattr(self.llm, 'generate'):
                response = await self.llm.generate(prompt)
            else:
                response = await self.llm.analyze_image("", prompt)
            
            # 尝试从响应中提取URL
            if 'http' in str(response).lower():
                # 简化处理：假设响应包含URL
                await page.goto(str(response))
                return True
        except:
            pass
        
        return False
    
    async def _android_app_jump(self, platform_handler, target_app: str) -> bool:
        """Android端应用跳转"""
        driver = platform_handler.driver
        
        try:
            # Android应用跳转使用Intent
            app_packages = {
                'settings': 'com.android.settings',
                'wechat': 'com.tencent.mm',
                'weibo': 'com.sina.weibo',
                'chrome': 'com.android.chrome',
                'google': 'com.google.android.googlequicksearchbox',
                'baidu': 'com.baidu.searchbox'
            }
            
            package = app_packages.get(target_app.lower())
            if not package:
                logger.warning(f"❌ 未知的Android应用: {target_app}")
                return False
            
            # 启动目标应用
            driver.start_activity(package, '.MainActivity')
            return True
            
        except Exception as e:
            logger.error(f"Android应用跳转失败: {e}")
            return await self._android_fallback_jump(driver, target_app)
    
    async def _android_fallback_jump(self, driver, target_app: str) -> bool:
        """Android备选跳转方案"""
        try:
            from appium.webdriver.common.appiumby import AppiumBy
            
            # 通过主屏幕和应用列表跳转
            # 1. 按Home键回到主屏幕
            driver.press_keycode(3)  # KEYCODE_HOME
            await asyncio.sleep(1)
            
            # 2. 打开应用列表
            driver.press_keycode(82)  # KEYCODE_MENU
            await asyncio.sleep(1)
            
            # 3. 查找目标应用
            app_names = {
                'settings': '设置',
                'wechat': '微信',
                'weibo': '微博',
                'chrome': 'Chrome',
                'google': 'Google',
                'baidu': '百度'
            }
            
            app_name = app_names.get(target_app.lower(), target_app)
            
            # 在应用列表中查找并点击
            app_elements = driver.find_elements(AppiumBy.XPATH, f'//*[@text="{app_name}"]')
            
            for element in app_elements:
                if element.is_displayed():
                    element.click()
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Android备选跳转失败: {e}")
            return False
    
    async def _ios_app_jump(self, platform_handler, target_app: str) -> bool:
        """iOS端应用跳转"""
        driver = platform_handler.driver
        
        try:
            # iOS使用URL Scheme跳转
            url_schemes = {
                'settings': 'App-Prefs:',
                'wechat': 'weixin://',
                'weibo': 'sinaweibo://',
                'chrome': 'googlechrome://',
                'google': 'google://'
            }
            
            scheme = url_schemes.get(target_app.lower())
            if not scheme:
                logger.warning(f"❌ 未知的iOS应用: {target_app}")
                return False
            
            # 通过Safari打开URL Scheme
            driver.execute_script('mobile: launchApp', {'bundleId': 'com.apple.mobilesafari'})
            await asyncio.sleep(2)
            
            # 在Safari中打开URL Scheme
            driver.get(scheme)
            return True
            
        except Exception as e:
            logger.error(f"iOS应用跳转失败: {e}")
            return False
    
    async def _try_back_navigation(
        self,
        platform_handler,
        original_app_info: Optional[Dict]
    ) -> bool:
        """尝试返回导航"""
        try:
            if platform_handler.platform == 'web':
                # Web: 浏览器返回
                await platform_handler.page.go_back()
                return True
            else:
                # 移动端: 物理返回键
                platform_handler.driver.back()
                return True
        except:
            return False
    
    async def _try_home_and_relaunch(
        self,
        platform_handler,
        original_app_info: Optional[Dict]
    ) -> bool:
        """尝试回到主页并重新启动测试应用"""
        try:
            if platform_handler.platform in ['android', 'ios']:
                # 按Home键
                if platform_handler.platform == 'android':
                    platform_handler.driver.press_keycode(3)  # KEYCODE_HOME
                # iOS Home手势需要特定实现
                
                await asyncio.sleep(1)
                
                # 重新启动测试应用
                if original_app_info and original_app_info.get('package'):
                    platform_handler.driver.start_activity(
                        original_app_info['package'],
                        original_app_info.get('activity', '.MainActivity')
                    )
                    return True
                
            return False
        except:
            return False
    
    async def _try_recent_apps_switch(
        self,
        platform_handler,
        original_app_info: Optional[Dict]
    ) -> bool:
        """尝试通过最近应用切换"""
        try:
            if platform_handler.platform == 'android':
                # 打开最近应用
                platform_handler.driver.press_keycode(187)  # KEYCODE_APP_SWITCH
                await asyncio.sleep(1)
                
                # 查找测试应用并点击
                return await self._select_app_from_recents(
                    platform_handler.driver, original_app_info
                )
            
            return False
        except:
            return False
    
    async def _select_app_from_recents(
        self,
        driver,
        original_app_info: Optional[Dict]
    ) -> bool:
        """从最近应用中选择应用"""
        try:
            from appium.webdriver.common.appiumby import AppiumBy
            
            if original_app_info and original_app_info.get('package'):
                # 查找包含包名的元素
                package_name = original_app_info['package']
                elements = driver.find_elements(
                    AppiumBy.XPATH,
                    f'//*[contains(@package, "{package_name}")]'
                )
                if elements:
                    elements[0].click()
                    return True
            return False
        except:
            return False
    
    async def _try_direct_launch(
        self,
        platform_handler,
        original_app_info: Optional[Dict]
    ) -> bool:
        """尝试直接启动测试应用"""
        try:
            if original_app_info and original_app_info.get('package'):
                if platform_handler.platform == 'android':
                    platform_handler.driver.start_activity(
                        original_app_info['package'],
                        original_app_info.get('activity', '.MainActivity')
                    )
                    return True
                elif platform_handler.platform == 'ios':
                    driver.execute_script('mobile: launchApp', {
                        'bundleId': original_app_info['package']
                    })
                    return True
            
            return False
        except:
            return False
    
    async def _verify_app_jump(
        self,
        original_state: Dict,
        new_state: Dict,
        target_app: str
    ) -> bool:
        """验证应用跳转是否成功"""
        # 比较应用状态变化
        if original_state.get('app_identifier') == new_state.get('app_identifier'):
            return False  # 应用标识没变，跳转失败
        
        # 使用LLM辅助验证
        if self.llm:
            prompt = f"""
            验证应用跳转是否成功：
            
            目标应用: {target_app}
            原始应用: {original_state.get('app_name', '未知')}
            当前应用: {new_state.get('app_name', '未知')}
            页面标题: {new_state.get('page_title', '无')}
            URL/Activity: {new_state.get('url', new_state.get('activity', '无'))}
            
            请判断是否成功跳转到目标应用，返回"是"或"否"
            """
            
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = await self.llm.analyze_image("", prompt)
                
                return "是" in str(response) or "yes" in str(response).lower()
            except:
                pass
        
        # 备用验证：检查关键特征
        target_indicators = {
            'settings': ['设置', 'Settings', '配置'],
            'wechat': ['微信', 'WeChat', 'Chat'],
            'weibo': ['微博', 'Weibo'],
            'google': ['Google', '搜索', 'Search'],
            'chrome': ['Chrome', '浏览器'],
            'baidu': ['百度', 'Baidu']
        }
        
        indicators = target_indicators.get(target_app.lower(), [])
        current_content = f"{new_state.get('page_title', '')} {new_state.get('url', '')}"
        
        return any(indicator in current_content for indicator in indicators)
    
    async def _verify_return_to_test_app(
        self,
        current_state: Dict,
        original_app_info: Optional[Dict]
    ) -> bool:
        """验证是否成功返回测试应用"""
        if not original_app_info:
            return True  # 没有原始信息，假设成功
        
        current_app = current_state.get('app_identifier', '')
        target_app = original_app_info.get('package') or original_app_info.get('bundle_id', '')
        
        return current_app == target_app


# 创建全局实例
third_party_app_handler = ThirdPartyAppHandler()



