"""
首页恢复系统
确保每个测试场景从首页开始，并在结束后回到首页
实现场景隔离，互不影响
"""
import asyncio
from typing import Dict, Any, Optional, List
from loguru import logger
from playwright.async_api import Page
from appium.webdriver.remote.webdriver import WebDriver


class HomePageRecoverySystem:
    """首页恢复系统"""
    
    def __init__(self):
        """初始化首页恢复系统"""
        self.home_url_cache: Dict[str, str] = {}  # 缓存首页URL
        self.home_indicators = {
            'web': self._get_web_home_indicators(),
            'android': self._get_android_home_indicators(),
            'ios': self._get_ios_home_indicators()
        }
    
    def _get_web_home_indicators(self) -> Dict[str, List[str]]:
        """Web端首页特征"""
        return {
            'url_patterns': [
                r'/$',  # 根路径
                r'/index', r'/home', r'/main',
                r'/dashboard', r'/welcome',
                r'首页', r'主页'
            ],
            'title_keywords': ['首页', '主页', '首页', 'Home', 'Dashboard', 'Welcome'],
            'element_selectors': [
                'nav', '.navbar', '.header',
                '[role="navigation"]',
                '.logo', '.brand'
            ],
            'text_keywords': ['首页', '主页', 'Home', 'Dashboard']
        }
    
    def _get_android_home_indicators(self) -> Dict[str, List[str]]:
        """Android端首页特征"""
        return {
            'activity_patterns': ['.MainActivity', '.HomeActivity', '.SplashActivity'],
            'text_keywords': ['首页', '主页', 'Home', '发现', '我的'],
            'resource_ids': ['home', 'main', 'dashboard', 'welcome']
        }
    
    def _get_ios_home_indicators(self) -> Dict[str, List[str]]:
        """iOS端首页特征"""
        return {
            'view_controller_patterns': ['HomeViewController', 'MainViewController'],
            'text_keywords': ['Home', 'Discover', 'Profile'],
            'accessibility_ids': ['home', 'main', 'dashboard']
        }
    
    async def ensure_home_page(
        self,
        page_or_driver,
        platform: str,
        home_url: Optional[str] = None,
        project_id: Optional[int] = None
    ) -> bool:
        """
        确保当前在首页
        
        Args:
            page_or_driver: Playwright Page对象或Appium WebDriver对象
            platform: 平台类型 ('web', 'android', 'ios')
            home_url: 指定的首页URL（可选）
            project_id: 项目ID（用于缓存）
            
        Returns:
            是否成功到达首页
        """
        logger.info(f"确保在首页 (平台: {platform})")
        
        if platform == "web":
            return await self._ensure_web_home(page_or_driver, home_url, project_id)
        elif platform == "android":
            return await self._ensure_android_home(page_or_driver, home_url, project_id)
        elif platform == "ios":
            return await self._ensure_ios_home(page_or_driver, home_url, project_id)
        else:
            logger.warning(f"不支持的平台: {platform}")
            return False
    
    async def _ensure_web_home(
        self,
        page: Page,
        home_url: Optional[str],
        project_id: Optional[int]
    ) -> bool:
        """确保Web端在首页"""
        try:
            # 1. 检查是否已经在首页
            if await self._is_web_home_page(page, home_url):
                logger.info("已经在首页")
                return True
            
            # 2. 获取首页URL
            target_url = home_url or self._get_cached_home_url(project_id) or await self._detect_home_url(page)
            
            if not target_url:
                logger.warning("无法确定首页URL，尝试使用当前域名根路径")
                current_url = page.url
                from urllib.parse import urlparse
                parsed = urlparse(current_url)
                target_url = f"{parsed.scheme}://{parsed.netloc}/"
            
            # 3. 导航到首页（使用多种策略）
            strategies = [
                self._navigate_direct,
                self._navigate_via_back,
                self._navigate_via_menu,
                self._navigate_via_logo
            ]
            
            for strategy in strategies:
                try:
                    if await strategy(page, target_url):
                        logger.info(f"成功导航到首页: {target_url}")
                        # 缓存首页URL
                        if project_id:
                            self.home_url_cache[str(project_id)] = target_url
                        return True
                except Exception as e:
                    logger.debug(f"导航策略失败: {strategy.__name__} - {e}")
                    continue
            
            # 4. 如果所有策略都失败，使用紧急恢复
            logger.warning("常规导航失败，使用紧急恢复")
            return await self._emergency_recovery(page, target_url)
            
        except Exception as e:
            logger.error(f"确保首页失败: {e}")
            return False
    
    async def _is_web_home_page(
        self,
        page: Page,
        home_url: Optional[str]
    ) -> bool:
        """检查是否在首页"""
        try:
            current_url = page.url
            
            # 如果提供了首页URL，直接比较
            if home_url:
                # 标准化URL进行比较
                from urllib.parse import urlparse
                current_parsed = urlparse(current_url)
                home_parsed = urlparse(home_url)
                
                # 比较域名和路径
                if current_parsed.netloc == home_parsed.netloc:
                    current_path = current_parsed.path.rstrip('/') or '/'
                    home_path = home_parsed.path.rstrip('/') or '/'
                    if current_path == home_path:
                        return True
            
            # 使用特征判断
            indicators = self.home_indicators['web']
            
            # 检查URL模式
            import re
            for pattern in indicators['url_patterns']:
                if re.search(pattern, current_url):
                    return True
            
            # 检查标题
            try:
                title = await page.title()
                for keyword in indicators['title_keywords']:
                    if keyword.lower() in title.lower():
                        return True
            except:
                pass
            
            # 检查页面元素
            for selector in indicators['element_selectors']:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        # 进一步检查是否包含首页特征
                        text = await element.inner_text()
                        for keyword in indicators['text_keywords']:
                            if keyword in text:
                                return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            logger.debug(f"检查首页状态失败: {e}")
            return False
    
    async def _detect_home_url(self, page: Page) -> Optional[str]:
        """检测首页URL"""
        try:
            current_url = page.url
            from urllib.parse import urlparse
            parsed = urlparse(current_url)
            
            # 尝试查找首页链接
            home_links = await page.evaluate("""
                () => {
                    const links = Array.from(document.querySelectorAll('a[href]'));
                    const homeKeywords = ['首页', '主页', 'Home', '主页', 'logo'];
                    return links
                        .filter(link => {
                            const text = (link.innerText || link.textContent || '').toLowerCase();
                            const href = (link.href || '').toLowerCase();
                            return homeKeywords.some(keyword => 
                                text.includes(keyword.toLowerCase()) || 
                                href.includes(keyword.toLowerCase())
                            );
                        })
                        .map(link => link.href)
                        .slice(0, 3);
                }
            """)
            
            if home_links:
                return home_links[0]
            
            # 如果没有找到，返回根URL
            return f"{parsed.scheme}://{parsed.netloc}/"
            
        except Exception as e:
            logger.debug(f"检测首页URL失败: {e}")
            return None
    
    async def _navigate_direct(
        self,
        page: Page,
        target_url: str
    ) -> bool:
        """直接导航到首页"""
        try:
            await page.goto(target_url, timeout=15000, wait_until="networkidle")
            await asyncio.sleep(1)
            return await self._is_web_home_page(page, target_url)
        except:
            return False
    
    async def _navigate_via_back(
        self,
        page: Page,
        target_url: str
    ) -> bool:
        """通过返回按钮导航"""
        try:
            # 尝试多次返回
            for _ in range(5):
                await page.go_back(timeout=5000)
                await asyncio.sleep(1)
                if await self._is_web_home_page(page, target_url):
                    return True
            return False
        except:
            return False
    
    async def _navigate_via_menu(
        self,
        page: Page,
        target_url: str
    ) -> bool:
        """通过菜单导航"""
        try:
            # 查找首页菜单项
            menu_selectors = [
                'a:has-text("首页")',
                'a:has-text("主页")',
                'a:has-text("Home")',
                'nav a[href="/"]',
                '.menu-item:has-text("首页")',
                '.nav-item:has-text("首页")'
            ]
            
            for selector in menu_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        await element.click(timeout=3000)
                        await page.wait_for_load_state("networkidle", timeout=10000)
                        await asyncio.sleep(1)
                        if await self._is_web_home_page(page, target_url):
                            return True
                except:
                    continue
            
            return False
        except:
            return False
    
    async def _navigate_via_logo(
        self,
        page: Page,
        target_url: str
    ) -> bool:
        """通过Logo导航"""
        try:
            logo_selectors = [
                '.logo',
                '.brand',
                'a[href="/"]',
                'img[alt*="logo"]',
                '[class*="logo"]'
            ]
            
            for selector in logo_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        # 检查是否是链接
                        tag_name = await element.evaluate("el => el.tagName.toLowerCase()")
                        if tag_name == 'a':
                            await element.click(timeout=3000)
                        else:
                            # 查找父链接
                            parent_link = await element.evaluate_handle("""
                                el => {
                                    let parent = el.parentElement;
                                    while (parent && parent.tagName !== 'A') {
                                        parent = parent.parentElement;
                                    }
                                    return parent;
                                }
                            """)
                            if parent_link:
                                await parent_link.click(timeout=3000)
                        
                        await page.wait_for_load_state("networkidle", timeout=10000)
                        await asyncio.sleep(1)
                        if await self._is_web_home_page(page, target_url):
                            return True
                except:
                    continue
            
            return False
        except:
            return False
    
    async def _emergency_recovery(
        self,
        page: Page,
        target_url: str
    ) -> bool:
        """紧急恢复：直接导航"""
        try:
            logger.warning("执行紧急恢复：直接导航到首页")
            await page.goto(target_url, timeout=20000, wait_until="domcontentloaded")
            await asyncio.sleep(2)
            return True
        except Exception as e:
            logger.error(f"紧急恢复失败: {e}")
            return False
    
    async def _ensure_android_home(
        self,
        driver: WebDriver,
        home_url: Optional[str],
        project_id: Optional[int]
    ) -> bool:
        """确保Android端在首页"""
        try:
            from appium.webdriver.common.appiumby import AppiumBy
            
            # 检查是否在首页
            # 这里简化处理，实际应该根据应用特征判断
            
            # 尝试返回首页
            # 方法1: 按返回键
            for _ in range(5):
                driver.back()
                await asyncio.sleep(1)
                # 检查是否到达首页（需要根据实际应用调整）
            
            # 方法2: 启动主Activity
            if home_url:  # 这里home_url实际上是package/activity
                package, activity = home_url.split('/')
                driver.start_activity(package, activity)
                await asyncio.sleep(2)
            
            return True
        except Exception as e:
            logger.error(f"确保Android首页失败: {e}")
            return False
    
    async def _ensure_ios_home(
        self,
        driver: WebDriver,
        home_url: Optional[str],
        project_id: Optional[int]
    ) -> bool:
        """确保iOS端在首页"""
        try:
            # iOS实现类似Android
            # 按返回键或重新启动应用
            for _ in range(5):
                driver.back()
                await asyncio.sleep(1)
            
            return True
        except Exception as e:
            logger.error(f"确保iOS首页失败: {e}")
            return False
    
    def _get_cached_home_url(self, project_id: Optional[int]) -> Optional[str]:
        """获取缓存的首页URL"""
        if project_id:
            return self.home_url_cache.get(str(project_id))
        return None
    
    async def recover_to_home_after_scenario(
        self,
        page_or_driver,
        platform: str,
        project_id: Optional[int] = None
    ) -> bool:
        """
        场景结束后恢复到首页
        
        Args:
            page_or_driver: Playwright Page对象或Appium WebDriver对象
            platform: 平台类型
            project_id: 项目ID
            
        Returns:
            是否成功恢复
        """
        logger.info(f"场景结束，恢复到首页 (平台: {platform})")
        home_url = self._get_cached_home_url(project_id)
        return await self.ensure_home_page(page_or_driver, platform, home_url, project_id)


# 创建全局实例
home_recovery_system = HomePageRecoverySystem()




