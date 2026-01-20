"""
Web UI自动化测试服务
集成Playwright和Midscene
"""
import os
import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
from playwright.async_api import async_playwright, Page, Browser
from loguru import logger

from app.core.config import settings
from app.utils.minio_client import minio_client
from app.utils.ai_models import qwen_vl_client
from app.services.safe_operation_filter import safe_operation_filter


class WebAutomationService:
    """Web自动化测试服务"""
    
    def __init__(self):
        """初始化服务"""
        self.screenshots_dir = Path("./screenshots/web")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.visited_urls = set()
        self.max_depth = 3
        self.max_pages = 50
    
    async def crawl_and_screenshot(
        self,
        url: str,
        username: Optional[str] = None,
        password: Optional[str] = None,
        project_id: int = 1
    ) -> List[Dict[str, Any]]:
        """
        爬取网站并截图
        
        Args:
            url: 起始URL
            username: 登录用户名
            password: 登录密码
            project_id: 项目ID
            
        Returns:
            截图信息列表
        """
        screenshots = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=settings.PLAYWRIGHT_HEADLESS
            )
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080}
            )
            page = await context.new_page()
            
            try:
                # 访问起始页面
                logger.info(f"Navigating to: {url}")
                await page.goto(url, timeout=settings.PLAYWRIGHT_TIMEOUT)
                await page.wait_for_load_state("networkidle")
                
                # 如果提供了登录信息，尝试登录
                if username and password:
                    await self._try_login(page, username, password)
                
                # 开始爬取
                screenshots = await self._crawl_recursive(
                    page,
                    url,
                    project_id,
                    depth=0
                )
                
            except Exception as e:
                logger.error(f"Error during crawling: {e}")
            finally:
                await browser.close()
        
        return screenshots
    
    async def _try_login(
        self,
        page: Page,
        username: str,
        password: str
    ):
        """
        智能登录处理

        Args:
            page: Playwright页面对象
            username: 用户名
            password: 密码
        """
        try:
            # 等待页面加载
            await asyncio.sleep(2)

            # 先截图，使用AI识别登录表单
            screenshot_path = self.screenshots_dir / "login_page.png"
            await page.screenshot(path=str(screenshot_path))

            # 使用Qwen-VL识别登录元素
            try:
                login_elements = qwen_vl_client.extract_elements(str(screenshot_path))
                logger.info(f"AI identified {len(login_elements)} elements on login page")

                # 从AI识别的元素中查找登录相关元素
                username_element = self._find_login_element(login_elements, 'username')
                password_element = self._find_login_element(login_elements, 'password')
                button_element = self._find_login_element(login_elements, 'button')

                if username_element and password_element:
                    logger.info("Using AI-identified login elements")
                    # 使用AI识别的元素位置进行操作
                    # 这里简化处理，实际应该根据位置信息生成selector
            except Exception as e:
                logger.warning(f"AI login element detection failed: {e}")

            # 回退到传统选择器方法
            username_selectors = [
                'input[name="username"]',
                'input[name="email"]',
                'input[type="email"]',
                'input[placeholder*="用户名"]',
                'input[placeholder*="邮箱"]',
                'input[placeholder*="账号"]',
                '#username',
                '#email',
                '#account'
            ]

            password_selectors = [
                'input[name="password"]',
                'input[type="password"]',
                'input[placeholder*="密码"]',
                '#password'
            ]

            # 填写用户名
            username_filled = False
            for selector in username_selectors:
                try:
                    await page.fill(selector, username, timeout=2000)
                    logger.info(f"Filled username with selector: {selector}")
                    username_filled = True
                    break
                except:
                    continue

            # 填写密码
            password_filled = False
            for selector in password_selectors:
                try:
                    await page.fill(selector, password, timeout=2000)
                    logger.info(f"Filled password with selector: {selector}")
                    password_filled = True
                    break
                except:
                    continue

            if not (username_filled and password_filled):
                logger.warning("Could not fill login credentials")
                return

            # 查找并点击登录按钮
            login_button_selectors = [
                'button[type="submit"]',
                'button:has-text("登录")',
                'button:has-text("Login")',
                'button:has-text("Sign in")',
                'input[type="submit"]',
                '.login-button',
                '.submit-button',
                '#login-button',
                '#submit'
            ]

            for selector in login_button_selectors:
                try:
                    await page.click(selector, timeout=2000)
                    logger.info(f"Clicked login button with selector: {selector}")
                    break
                except:
                    continue

            # 等待登录完成
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(2)
            logger.info("Login completed")

        except Exception as e:
            logger.warning(f"Login attempt failed: {e}")

    def _find_login_element(
        self,
        elements: List[Dict[str, Any]],
        element_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        从AI识别的元素中查找登录相关元素

        Args:
            elements: 元素列表
            element_type: 元素类型 (username/password/button)

        Returns:
            匹配的元素
        """
        keywords = {
            'username': ['username', 'email', 'account', '用户名', '邮箱', '账号'],
            'password': ['password', '密码'],
            'button': ['login', 'submit', 'signin', '登录', '提交']
        }

        target_keywords = keywords.get(element_type, [])

        for element in elements:
            element_text = element.get('text', '').lower()
            element_desc = element.get('description', '').lower()

            for keyword in target_keywords:
                if keyword in element_text or keyword in element_desc:
                    return element

        return None
    
    async def _crawl_recursive(
        self,
        page: Page,
        url: str,
        project_id: int,
        depth: int
    ) -> List[Dict[str, Any]]:
        """
        递归爬取页面（保留用于向后兼容）
        
        Args:
            page: Playwright页面对象
            url: 当前URL
            project_id: 项目ID
            depth: 当前深度
            
        Returns:
            截图信息列表
        """
        # 使用新的BFS方法
        return await self._crawl_bfs(page, url, project_id)
    
    async def _crawl_bfs(
        self,
        page: Page,
        start_url: str,
        project_id: int
    ) -> List[Dict[str, Any]]:
        """
        使用BFS队列遍历网站（广度优先搜索）
        
        Args:
            page: Playwright页面对象
            start_url: 起始URL
            project_id: 项目ID
            
        Returns:
            截图信息列表
        """
        screenshots = []
        visited_urls = set()
        visited_screens = set()  # 基于屏幕特征去重
        
        # BFS队列: (url, source_action, depth)
        queue = [(start_url, "initial", 0)]
        
        while queue and len(visited_urls) < self.max_pages:
            url, source_action, depth = queue.pop(0)
            
            # 检查深度限制
            if depth > self.max_depth:
                continue
            
            # 检查是否已访问
            if url in visited_urls:
                continue
            
            visited_urls.add(url)
            
            try:
                # 访问页面
                if page.url != url:
                    await page.goto(url, timeout=settings.PLAYWRIGHT_TIMEOUT)
                    await page.wait_for_load_state("networkidle")
                
                # 等待页面稳定
                await asyncio.sleep(1)
                
                # 识别屏幕（用于去重）
                screen_name = await self._identify_screen(page)
                screen_signature = self._get_screen_signature(page)
                
                # 检查是否已访问过相同屏幕
                if screen_signature in visited_screens:
                    logger.info(f"跳过重复屏幕: {screen_name} ({url})")
                    continue
                
                visited_screens.add(screen_signature)
                
                # 截图
                screenshot_info = await self._take_screenshot(
                    page, 
                    project_id,
                    screen_name=screen_name,
                    source_action=source_action,
                    depth=depth
                )
                if screenshot_info:
                    screenshots.append(screenshot_info)
                
                # 获取页面上的所有链接（包含更多信息用于安全过滤）
                links = await page.evaluate("""
                    () => {
                        const links = Array.from(document.querySelectorAll('a[href]'));
                        return links.map(link => ({
                            href: link.href,
                            text: link.innerText || link.textContent || '',
                            id: link.id || '',
                            className: link.className || ''
                        })).filter(item => 
                            item.href.startsWith('http')
                        );
                    }
                """)
                
                # 智能过滤和排序链接（增强版：使用安全过滤器）
                base_domain = start_url.split('/')[2]
                filtered_links = []
                for link_data in links:
                    link = link_data.get('href', '')
                    
                    if link not in visited_urls and base_domain in link:
                        # 1. 基础过滤（保留现有逻辑）
                        if not self._should_follow_link(link):
                            continue
                        
                        # 2. 使用安全过滤器进行安全检查
                        element_info = {
                            'text': link_data.get('text', ''),
                            'id': link_data.get('id', ''),
                            'href': link,
                            'class': link_data.get('className', '')
                        }
                        
                        # 检查是否应该跳过该操作
                        should_skip = await safe_operation_filter.should_skip_operation(
                            element_info=element_info,
                            platform='web',
                            current_context=f"来自: {url}"
                        )
                        
                        if should_skip:
                            logger.info(f"🚫 跳过危险链接: {link} (文本: {element_info['text']})")
                            continue
                        
                        filtered_links.append((link, link_data))
                
                # 智能排序链接（优先级：功能页面 > 列表页面 > 详情页面）
                filtered_links = sorted(
                    filtered_links,
                    key=lambda x: self._get_link_priority(x[0]),
                    reverse=True
                )
                
                # 限制每层发现的链接数量
                for link, link_data in filtered_links[:10]:
                    if link not in visited_urls:
                        source_action_desc = f"click_{link_data.get('text', 'link')[:20]}"
                        queue.append((link, source_action_desc, depth + 1))
                
            except Exception as e:
                logger.error(f"Error crawling {url}: {e}")
        
        logger.info(f"BFS遍历完成，访问了 {len(visited_urls)} 个URL，截图 {len(screenshots)} 个页面")
        return screenshots
    
    def _get_link_priority(self, url: str) -> int:
        """获取链接优先级（用于排序）"""
        url_lower = url.lower()
        
        # 高优先级：功能页面
        high_priority_keywords = [
            'create', 'add', 'new', 'edit', 'update',
            'delete', 'manage', 'settings', 'config',
            '创建', '新增', '编辑', '管理', '设置'
        ]
        
        # 中优先级：列表页面
        medium_priority_keywords = [
            'list', 'index', 'dashboard', 'overview',
            '列表', '首页', '概览'
        ]
        
        for keyword in high_priority_keywords:
            if keyword in url_lower:
                return 3
        
        for keyword in medium_priority_keywords:
            if keyword in url_lower:
                return 2
        
        return 1
    
    async def _take_screenshot(
        self,
        page: Page,
        project_id: int,
        screen_name: Optional[str] = None,
        source_action: Optional[str] = None,
        depth: int = 0
    ) -> Optional[Dict[str, Any]]:
        """
        截图并上传
        
        Args:
            page: Playwright页面对象
            project_id: 项目ID
            screen_name: 屏幕名称
            source_action: 来源操作
            depth: 遍历深度
            
        Returns:
            截图信息
        """
        try:
            # 获取页面信息
            title = await page.title()
            url = page.url
            
            # 如果没有提供屏幕名称，使用标题
            if not screen_name:
                screen_name = title or "未知页面"
            
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"web_{project_id}_{timestamp}.png"
            local_path = self.screenshots_dir / filename
            
            # 截图
            await page.screenshot(path=str(local_path), full_page=True)
            logger.info(f"Screenshot saved: {local_path}")
            
            # 上传到MinIO
            minio_path = minio_client.upload_file_from_path(
                str(local_path),
                f"web/{project_id}/{filename}",
                content_type="image/png"
            )
            
            return {
                "file_path": str(local_path),
                "minio_path": minio_path,
                "page_title": screen_name,
                "page_url": url,
                "platform": "web",
                "project_id": project_id,
                "screen_name": screen_name,
                "source_action": source_action,
                "navigation_path": f"深度{depth}",
                "metadata": {
                    "viewport": {"width": 1920, "height": 1080},
                    "timestamp": timestamp,
                    "depth": depth,
                    "original_title": title
                }
            }
            
        except Exception as e:
            logger.error(f"Error taking screenshot: {e}")
            return None
    
    async def analyze_screenshots(
        self,
        screenshot_paths: List[str]
    ) -> List[Dict[str, Any]]:
        """
        分析截图中的元素

        Args:
            screenshot_paths: 截图路径列表

        Returns:
            元素分析结果列表
        """
        results = []

        for path in screenshot_paths:
            try:
                # 使用Qwen-VL分析图片
                elements = qwen_vl_client.extract_elements(path)
                results.append({
                    "screenshot_path": path,
                    "elements": elements
                })
            except Exception as e:
                logger.error(f"Error analyzing screenshot {path}: {e}")

        return results

    def _should_follow_link(self, url: str) -> bool:
        """
        判断是否应该跟随链接

        Args:
            url: URL地址

        Returns:
            是否跟随
        """
        # 过滤掉不需要的链接
        exclude_patterns = [
            'logout', 'signout', 'exit',  # 登出链接
            'javascript:', 'mailto:', 'tel:',  # 非HTTP链接
            '.pdf', '.zip', '.doc', '.xls',  # 文件下载
            '#', '?page=', '?sort=',  # 锚点和分页
        ]

        url_lower = url.lower()
        for pattern in exclude_patterns:
            if pattern in url_lower:
                return False

        return True

    def _prioritize_links(self, links: List[str]) -> List[str]:
        """
        智能排序链接

        Args:
            links: 链接列表

        Returns:
            排序后的链接列表
        """
        def get_priority(url: str) -> int:
            """获取链接优先级"""
            url_lower = url.lower()

            # 高优先级：功能页面
            high_priority_keywords = [
                'create', 'add', 'new', 'edit', 'update',
                'delete', 'manage', 'settings', 'config',
                '创建', '新增', '编辑', '管理', '设置'
            ]

            # 中优先级：列表页面
            medium_priority_keywords = [
                'list', 'index', 'dashboard', 'overview',
                '列表', '首页', '概览'
            ]

            # 低优先级：详情页面
            low_priority_keywords = [
                'detail', 'view', 'show',
                '详情', '查看'
            ]

            for keyword in high_priority_keywords:
                if keyword in url_lower:
                    return 3

            for keyword in medium_priority_keywords:
                if keyword in url_lower:
                    return 2

            for keyword in low_priority_keywords:
                if keyword in url_lower:
                    return 1

            return 0

        # 按优先级排序
        return sorted(links, key=get_priority, reverse=True)

    async def _identify_screen(self, page: Page) -> str:
        """
        智能识别屏幕名称
        
        Args:
            page: Playwright页面对象
            
        Returns:
            屏幕名称
        """
        try:
            # 1. 获取页面标题
            title = await page.title()
            
            # 2. 获取URL路径
            url = page.url
            url_path = url.split('?')[0].split('#')[0]  # 移除查询参数和锚点
            
            # 3. 获取关键元素文本（h1, h2等）
            key_elements = await page.evaluate("""
                () => {
                    const h1 = document.querySelector('h1');
                    const h2 = document.querySelector('h2');
                    const title = document.title;
                    return {
                        h1: h1 ? h1.innerText : '',
                        h2: h2 ? h2.innerText : '',
                        title: title
                    };
                }
            """)
            
            # 4. 优先使用h1，其次h2，最后标题
            screen_name = (
                key_elements.get('h1') or 
                key_elements.get('h2') or 
                title or 
                url_path.split('/')[-1] or 
                "未知页面"
            )
            
            # 限制长度
            screen_name = screen_name[:50]
            
            return screen_name
            
        except Exception as e:
            logger.warning(f"Error identifying screen: {e}")
            return "未知页面"
    
    def _get_screen_signature(self, page: Page) -> str:
        """
        获取页面特征签名（用于判断是否是同一个页面）

        Args:
            page: Playwright页面对象

        Returns:
            页面签名
        """
        import hashlib

        try:
            # 使用URL路径（不含参数）和关键元素生成签名
            url = page.url
            url_path = url.split('?')[0].split('#')[0]
            
            # 尝试获取页面关键内容
            try:
                # 同步获取关键元素（简化版）
                key_content = f"{url_path}"
            except:
                key_content = url_path
            
            signature = f"{url_path}_{key_content}"
            return hashlib.md5(signature.encode()).hexdigest()[:16]
        except:
            return hashlib.md5(str(id(page)).encode()).hexdigest()[:16]


# 创建全局实例
web_automation_service = WebAutomationService()

