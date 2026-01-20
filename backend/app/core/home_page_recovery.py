"""
智能错误恢复和首页导航系统
借鉴示例代码：首页识别和恢复机制
"""
import json
import asyncio
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class HomePageRecoverySystem:
    """
    智能错误恢复和首页导航系统
    借鉴示例代码：首页识别和恢复机制
    """
    
    def __init__(self, llm_client=None):
        """
        初始化首页恢复系统
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.home_page_identifiers = {}
        self.recovery_history = []
    
    async def initialize_home_page(
        self,
        platform_handler,
        home_page_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        初始化首页识别信息
        
        Args:
            platform_handler: 平台处理器
            home_page_info: 首页信息（可选，如果不提供则自动检测）
            
        Returns:
            首页识别信息
        """
        logger.info("🏠 初始化首页识别系统...")
        
        if not home_page_info:
            home_page_info = await self._auto_detect_home_page(platform_handler)
        
        self.home_page_identifiers[platform_handler.platform] = home_page_info
        
        return home_page_info
    
    async def ensure_at_home_page(
        self,
        platform_handler,
        max_attempts: int = 3
    ) -> bool:
        """
        确保当前在首页，如果不在则导航到首页
        
        Args:
            platform_handler: 平台处理器
            max_attempts: 最大尝试次数
            
        Returns:
            是否成功导航到首页
        """
        logger.info("🔍 检查当前页面状态...")
        
        for attempt in range(max_attempts):
            if await self._is_at_home_page(platform_handler):
                logger.info("✅ 当前已在首页")
                return True
            
            logger.info(f"🔄 尝试导航到首页 (尝试 {attempt + 1}/{max_attempts})")
            
            success = await self._navigate_to_home_page(platform_handler, attempt)
            if success:
                logger.info("✅ 成功导航到首页")
                return True
            
            await asyncio.sleep(2)
        
        logger.warning("❌ 无法导航到首页，尝试紧急恢复")
        return await self._emergency_recovery(platform_handler)
    
    async def execute_scenario_with_home_guarantee(
        self,
        platform_handler,
        scenario: Dict[str, Any],
        scenario_executor
    ) -> Dict[str, Any]:
        """
        执行场景，保证起点和终点都是首页
        
        Args:
            platform_handler: 平台处理器
            scenario: 测试场景
            scenario_executor: 场景执行函数
            
        Returns:
            执行结果
        """
        scenario_name = scenario.get('name', '未知场景')
        logger.info(f"\n🎯 开始执行场景: {scenario_name}")
        
        # 场景开始：确保在首页
        start_success = await self.ensure_at_home_page(platform_handler)
        if not start_success:
            logger.error(f"❌ 场景 {scenario_name} 无法从首页开始，跳过")
            return {
                'scenario': scenario_name,
                'success': False,
                'error': '无法导航到首页',
                'execution_time': 0,
                'steps': []
            }
        
        # 执行场景
        start_time = datetime.now()
        
        try:
            result = await scenario_executor(platform_handler, scenario)
            result['scenario'] = scenario_name
            result['execution_time'] = (datetime.now() - start_time).total_seconds()
            
        except Exception as e:
            logger.error(f"💥 场景执行异常: {e}")
            result = {
                'scenario': scenario_name,
                'success': False,
                'error': str(e),
                'execution_time': (datetime.now() - start_time).total_seconds(),
                'steps': []
            }
        
        # 场景结束：无论如何都回到首页
        logger.info(f"🔚 场景结束，确保回到首页...")
        end_success = await self.ensure_at_home_page(platform_handler)
        
        if not end_success:
            logger.warning(f"⚠️ 场景 {scenario_name} 结束后无法回到首页")
            result['home_recovery_failed'] = True
        else:
            result['home_recovery_success'] = True
        
        return result
    
    async def _is_at_home_page(self, platform_handler) -> bool:
        """判断当前是否在首页"""
        home_page_info = self.home_page_identifiers.get(platform_handler.platform)
        if not home_page_info:
            return False
        
        if platform_handler.platform == 'web':
            return await self._is_web_home_page(platform_handler.page, home_page_info)
        else:
            return await self._is_mobile_home_page(platform_handler.driver, home_page_info)
    
    async def _is_web_home_page(self, page, home_page_info) -> bool:
        """判断Web端是否在首页"""
        try:
            # 方法1: URL匹配
            current_url = page.url
            if home_page_info.get('url_pattern'):
                if re.match(home_page_info['url_pattern'], current_url):
                    return True
            
            # 方法2: 标题匹配
            current_title = await page.title()
            if home_page_info.get('title_keywords'):
                if any(keyword in current_title for keyword in home_page_info['title_keywords']):
                    return True
            
            # 方法3: 关键元素检查
            if home_page_info.get('key_elements'):
                for element_selector in home_page_info['key_elements']:
                    try:
                        element = await page.query_selector(element_selector)
                        if element and await element.is_visible():
                            return True
                    except:
                        continue
            
            # 方法4: 使用LLM智能判断
            if self.llm:
                page_content = await page.content()
                return await self._llm_judge_home_page(page_content, home_page_info)
            
            return False
            
        except Exception as e:
            logger.error(f"首页判断失败: {e}")
            return False
    
    async def _is_mobile_home_page(self, driver, home_page_info) -> bool:
        """判断移动端是否在首页"""
        try:
            # 方法1: Activity/页面标识
            current_activity = driver.current_activity
            if home_page_info.get('activity_pattern'):
                if re.match(home_page_info['activity_pattern'], current_activity):
                    return True
            
            # 方法2: 关键元素检查
            if home_page_info.get('key_elements'):
                from appium.webdriver.common.appiumby import AppiumBy
                for element_locator in home_page_info['key_elements']:
                    try:
                        if 'id=' in element_locator:
                            element_id = element_locator.split('=')[1]
                            element = driver.find_element(AppiumBy.ID, element_id)
                        elif 'text=' in element_locator:
                            element_text = element_locator.split('=')[1]
                            element = driver.find_element(
                                AppiumBy.XPATH, f'//*[@text="{element_text}"]'
                            )
                        else:
                            continue
                        
                        if element.is_displayed():
                            return True
                    except:
                        continue
            
            # 方法3: 使用LLM智能判断
            if self.llm:
                page_source = driver.page_source
                return await self._llm_judge_home_page(page_source, home_page_info)
            
            return False
            
        except Exception as e:
            logger.error(f"移动端首页判断失败: {e}")
            return False
    
    async def _llm_judge_home_page(self, page_content: str, home_page_info: Dict) -> bool:
        """使用LLM智能判断是否在首页"""
        if not self.llm:
            return False
        
        prompt = f"""
        根据以下页面内容判断是否在应用首页：
        
        页面内容（前2000字符）: {page_content[:2000]}
        首页特征: {home_page_info.get('description', '未知')}
        
        首页通常具有以下特征：
        - 导航菜单或主导航元素
        - 核心功能入口
        - 欢迎信息或主标题
        - 搜索框或主要操作区域
        
        请判断当前页面是否是首页，返回"是"或"否"
        """
        
        try:
            if hasattr(self.llm, 'analyze_image'):
                response = self.llm.analyze_image("", prompt)
                if isinstance(response, dict):
                    response = response.get('content', '否')
                return "是" in response or "yes" in response.lower()
            return False
        except Exception as e:
            logger.error(f"LLM判断首页失败: {e}")
            return False
    
    async def _navigate_to_home_page(self, platform_handler, attempt: int = 0) -> bool:
        """导航到首页"""
        navigation_strategies = [
            self._try_direct_navigation,
            self._try_back_navigation,
            self._try_menu_navigation,
            self._try_url_navigation,
            self._try_restart_app
        ]
        
        # 根据尝试次数调整策略优先级
        if attempt == 0:
            strategies = navigation_strategies
        else:
            strategies = navigation_strategies[attempt:] + navigation_strategies[:attempt]
        
        for strategy in strategies:
            try:
                if await strategy(platform_handler):
                    # 验证是否真的到达首页
                    await asyncio.sleep(2)
                    if await self._is_at_home_page(platform_handler):
                        return True
            except Exception as e:
                logger.debug(f"导航策略 {strategy.__name__} 失败: {e}")
                continue
        
        return False
    
    async def _try_direct_navigation(self, platform_handler) -> bool:
        """尝试直接导航（点击首页按钮）"""
        logger.info("  尝试直接导航到首页...")
        
        home_page_info = self.home_page_identifiers.get(platform_handler.platform)
        if not home_page_info:
            return False
        
        if platform_handler.platform == 'web':
            # 点击Logo或首页链接
            home_selectors = [
                '.logo', '.home', '[aria-label="首页"]',
                'a[href="/"]', 'a[href*="home"]'
            ]
            
            for selector in home_selectors:
                try:
                    element = await platform_handler.page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.click()
                        return True
                except:
                    continue
        
        else:
            # 移动端首页按钮
            from appium.webdriver.common.appiumby import AppiumBy
            
            home_texts = ['首页', '主页', 'Home', '主页面']
            for text in home_texts:
                try:
                    elements = platform_handler.driver.find_elements(
                        AppiumBy.XPATH, f'//*[@text="{text}"]'
                    )
                    for element in elements:
                        if element.is_displayed():
                            element.click()
                            return True
                except:
                    continue
        
        return False
    
    async def _try_back_navigation(self, platform_handler) -> bool:
        """尝试返回导航"""
        logger.info("  尝试返回导航...")
        
        try:
            if platform_handler.platform == 'web':
                await platform_handler.page.go_back()
            else:
                platform_handler.driver.back()
            
            return True
        except:
            return False
    
    async def _try_menu_navigation(self, platform_handler) -> bool:
        """尝试菜单导航"""
        logger.info("  尝试菜单导航...")
        
        if platform_handler.platform == 'web':
            # 点击主导航菜单
            menu_selectors = ['.nav', '.menu', '.navigation', '[role="navigation"]']
            
            for selector in menu_selectors:
                try:
                    menu = await platform_handler.page.query_selector(selector)
                    if menu and await menu.is_visible():
                        # 在菜单中查找首页链接
                        home_links = await menu.query_selector_all('a[href*="home"], a[href="/"]')
                        for link in home_links:
                            if await link.is_visible():
                                await link.click()
                                return True
                except:
                    continue
        
        return False
    
    async def _try_url_navigation(self, platform_handler) -> bool:
        """尝试URL导航"""
        logger.info("  尝试URL导航...")
        
        home_page_info = self.home_page_identifiers.get(platform_handler.platform)
        if not home_page_info:
            return False
        
        try:
            if platform_handler.platform == 'web':
                home_url = home_page_info.get('url')
                if home_url:
                    await platform_handler.page.goto(home_url)
                    return True
            else:
                # 移动端：重启应用或跳转到主Activity
                package = home_page_info.get('package')
                activity = home_page_info.get('main_activity')
                if package and activity:
                    platform_handler.driver.start_activity(package, activity)
                    return True
        
        except:
            pass
        
        return False
    
    async def _try_restart_app(self, platform_handler) -> bool:
        """尝试重启应用"""
        logger.info("  尝试重启应用...")
        
        try:
            if platform_handler.platform == 'web':
                await platform_handler.page.reload()
            else:
                platform_handler.driver.close_app()
                await asyncio.sleep(2)
                platform_handler.driver.launch_app()
            
            return True
        except Exception as e:
            logger.error(f"重启应用失败: {e}")
            return False
    
    async def _emergency_recovery(self, platform_handler) -> bool:
        """紧急恢复：最激进的恢复策略"""
        logger.warning("🚨 执行紧急恢复...")
        
        try:
            if platform_handler.platform == 'web':
                # 清除缓存和Cookie，然后重新加载
                await platform_handler.page.context.clear_cookies()
                await platform_handler.page.reload()
                await asyncio.sleep(3)
                
            else:
                # 移动端：强制停止并重启应用
                import subprocess
                home_page_info = self.home_page_identifiers.get(platform_handler.platform)
                
                if home_page_info and home_page_info.get('package'):
                    package = home_page_info['package']
                    
                    # 强制停止应用
                    if platform_handler.platform == 'android':
                        subprocess.run(['adb', 'shell', 'am', 'force-stop', package], check=False)
                    
                    await asyncio.sleep(3)
                    
                    # 重新启动
                    platform_handler.driver.launch_app()
            
            # 验证恢复结果
            await asyncio.sleep(5)
            return await self._is_at_home_page(platform_handler)
            
        except Exception as e:
            logger.error(f"紧急恢复失败: {e}")
            return False
    
    async def _auto_detect_home_page(self, platform_handler) -> Dict[str, Any]:
        """自动检测首页特征"""
        logger.info("🔍 自动检测首页特征...")
        
        if platform_handler.platform == 'web':
            return await self._auto_detect_web_home_page(platform_handler.page)
        else:
            return await self._auto_detect_mobile_home_page(platform_handler.driver)
    
    async def _auto_detect_web_home_page(self, page) -> Dict[str, Any]:
        """自动检测Web首页"""
        try:
            current_url = page.url
            current_title = await page.title()
            page_content = await page.content()
            
            # 使用LLM分析首页特征
            if self.llm:
                prompt = f"""
                分析当前页面是否是应用首页：
                
                URL: {current_url}
                标题: {current_title}
                页面内容摘要: {page_content[:1500]}
                
                请识别首页的关键特征，包括：
                1. 独特的URL模式
                2. 页面标题关键词
                3. 关键UI元素（导航、搜索框、主功能入口等）
                
                返回JSON格式的首页标识信息：
                {{
                    "url_pattern": "首页URL模式",
                    "title_keywords": ["标题关键词1", "关键词2"],
                    "key_elements": [".logo", ".nav", ".search-box"],
                    "description": "首页描述"
                }}
                """
                
                try:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        content = response.get('content', '{}')
                        home_page_info = json.loads(content)
                        logger.info(f"✅ 自动识别首页特征: {home_page_info.get('description', '')}")
                        return home_page_info
                except:
                    pass
            
            # 返回默认首页特征
            return {
                "url_pattern": ".*/$",
                "title_keywords": ["首页", "主页", "Home"],
                "key_elements": [".logo", "nav", ".home"],
                "description": "默认首页"
            }
            
        except Exception as e:
            logger.error(f"自动检测首页失败: {e}")
            return {
                "url_pattern": ".*/$",
                "title_keywords": ["首页", "主页", "Home"],
                "key_elements": [".logo", "nav", ".home"],
                "description": "默认首页"
            }
    
    async def _auto_detect_mobile_home_page(self, driver) -> Dict[str, Any]:
        """自动检测移动端首页"""
        try:
            current_activity = driver.current_activity
            package = driver.current_package
            
            return {
                "activity_pattern": f".*{current_activity.split('.')[-1]}.*",
                "package": package,
                "main_activity": current_activity,
                "key_elements": [],
                "description": f"移动端首页 - {current_activity}"
            }
        except Exception as e:
            logger.error(f"自动检测移动端首页失败: {e}")
            return {
                "activity_pattern": ".*",
                "key_elements": [],
                "description": "默认移动端首页"
            }


# 创建全局实例
home_page_recovery = HomePageRecoverySystem()













