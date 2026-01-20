"""
安全探索策略
借鉴示例代码的SafeExplorationStrategy设计，整合到现有架构
"""
from typing import Dict, Any, List, Optional, Set
from collections import deque
from loguru import logger
import re

from app.services.safe_operation_filter import safe_operation_filter
from app.utils.ai_models import deepseek_client


class SafeExplorationStrategy:
    """
    安全探索策略
    借鉴示例代码：安全地探索应用，避免破坏性操作
    """
    
    def __init__(self, operation_filter=None):
        """
        初始化安全探索策略
        
        Args:
            operation_filter: 安全操作过滤器（可选，默认使用全局实例）
        """
        self.filter = operation_filter or safe_operation_filter
        self.session_state = {
            'is_logged_in': False,
            'visited_safe_pages': set(),
            'skipped_destructive_operations': [],
            'current_user_flow': 'browsing',
            'login_verified': False
        }
    
    async def explore_safely(
        self,
        platform_handler: Any,
        start_url: str,
        credentials: Optional[Dict[str, str]] = None,
        max_depth: int = 3,
        max_pages: int = 30
    ) -> Dict[str, Any]:
        """
        安全地探索应用
        借鉴示例代码的完整流程
        
        Args:
            platform_handler: 平台处理器（Web/Android/iOS）
            start_url: 起始URL或目标
            credentials: 登录凭据（可选）
            max_depth: 最大探索深度
            max_pages: 最大页面数
            
        Returns:
            探索结果，包含截图、元素数据等
        """
        logger.info("🛡️ 开始安全探索模式...")
        
        results = {
            'screenshots': [],
            'elements': [],
            'visited_pages': [],
            'skipped_operations': [],
            'session_state': self.session_state.copy()
        }
        
        # 1. 登录并建立安全会话（如果有凭据）
        if credentials:
            await self._safe_login(platform_handler, credentials)
        
        # 2. 安全遍历主要功能区域
        exploration_results = await self._safe_browsing(
            platform_handler,
            start_url,
            max_depth=max_depth,
            max_pages=max_pages
        )
        
        results.update(exploration_results)
        results['skipped_operations'] = self.session_state['skipped_destructive_operations']
        
        logger.info(f"✅ 安全探索完成，访问了 {len(results['visited_pages'])} 个安全页面")
        return results
    
    async def _safe_login(
        self,
        platform_handler: Any,
        credentials: Dict[str, str]
    ) -> None:
        """
        安全登录流程
        借鉴示例代码：登录并验证登录成功
        
        Args:
            platform_handler: 平台处理器
            credentials: 登录凭据
        """
        logger.info("🔐 执行安全登录...")
        
        try:
            # 根据平台类型执行登录
            if hasattr(platform_handler, 'login'):
                await platform_handler.login(credentials)
            elif hasattr(platform_handler, 'perform_login'):
                await platform_handler.perform_login(
                    username=credentials.get('username'),
                    password=credentials.get('password')
                )
            else:
                logger.warning("平台处理器不支持登录方法")
                return
            
            self.session_state['is_logged_in'] = True
            
            # 验证登录成功
            if await self._verify_login_success(platform_handler):
                logger.info("✅ 登录验证成功")
                self.session_state['login_verified'] = True
            else:
                logger.warning("❌ 登录验证失败，重新尝试...")
                # 重新尝试登录
                if hasattr(platform_handler, 'login'):
                    await platform_handler.login(credentials)
                elif hasattr(platform_handler, 'perform_login'):
                    await platform_handler.perform_login(
                        username=credentials.get('username'),
                        password=credentials.get('password')
                    )
                
        except Exception as e:
            logger.error(f"登录过程出错: {e}")
            self.session_state['is_logged_in'] = False
    
    async def _verify_login_success(self, platform_handler: Any) -> bool:
        """
        验证登录是否成功
        
        Args:
            platform_handler: 平台处理器
            
        Returns:
            是否登录成功
        """
        try:
            # 检查是否有登录相关的元素消失
            if hasattr(platform_handler, 'check_login_status'):
                return await platform_handler.check_login_status()
            elif hasattr(platform_handler, 'verify_login'):
                return await platform_handler.verify_login()
            
            # 默认认为登录成功（如果登录方法没有抛出异常）
            return True
        except Exception as e:
            logger.warning(f"登录验证失败: {e}")
            return False
    
    async def _safe_browsing(
        self,
        platform_handler: Any,
        start_url: str,
        max_depth: int = 3,
        max_pages: int = 30
    ) -> Dict[str, Any]:
        """
        安全浏览模式 - 只探索安全功能
        借鉴示例代码：BFS遍历，跳过危险页面
        
        Args:
            platform_handler: 平台处理器
            start_url: 起始URL
            max_depth: 最大深度
            max_pages: 最大页面数
            
        Returns:
            探索结果
        """
        from collections import deque
        
        screenshots = []
        elements_data = []
        visited_pages = []
        
        # BFS队列: (url, description, depth)
        queue = deque([(start_url, "主页", 0)])
        
        while queue and len(self.session_state['visited_safe_pages']) < max_pages:
            current_url, description, depth = queue.popleft()
            
            if current_url in self.session_state['visited_safe_pages']:
                continue
            
            if depth > max_depth:
                continue
            
            logger.info(f"📍 安全探索: {description} (深度: {depth})")
            
            try:
                # 导航到页面
                await self._navigate_to_page(platform_handler, current_url)
                
                # 分析页面内容
                page_analysis = await self._analyze_page(platform_handler, current_url)
                
                # 只记录安全页面
                if await self._is_safe_page(page_analysis):
                    self.session_state['visited_safe_pages'].add(current_url)
                    visited_pages.append({
                        'url': current_url,
                        'description': description,
                        'depth': depth
                    })
                    
                    # 截图（如果支持）
                    if hasattr(platform_handler, 'take_screenshot'):
                        screenshot = await platform_handler.take_screenshot()
                        if screenshot:
                            screenshots.append(screenshot)
                    
                    # 提取元素数据
                    if page_analysis.get('elements'):
                        elements_data.extend(page_analysis['elements'])
                    
                    # 发现安全链接
                    safe_links = await self._discover_safe_links(
                        platform_handler,
                        page_analysis,
                        current_depth=depth
                    )
                    queue.extend(safe_links)
                else:
                    logger.debug(f"跳过不安全页面: {current_url}")
                
            except Exception as e:
                logger.warning(f"⚠️ 页面访问失败: {e}")
                # 检查登录状态
                if self.session_state['is_logged_in']:
                    if not await self._check_login_status(platform_handler):
                        logger.info("🔐 检测到登录状态丢失，尝试恢复...")
                        await self._recover_session(platform_handler)
        
        return {
            'screenshots': screenshots,
            'elements': elements_data,
            'visited_pages': visited_pages
        }
    
    async def _navigate_to_page(
        self,
        platform_handler: Any,
        url: str
    ) -> None:
        """
        导航到页面
        
        Args:
            platform_handler: 平台处理器
            url: 目标URL
        """
        if hasattr(platform_handler, 'goto'):
            await platform_handler.goto(url)
        elif hasattr(platform_handler, 'navigate_to'):
            await platform_handler.navigate_to(url)
        elif hasattr(platform_handler, 'page'):
            # Web平台：使用Playwright Page
            await platform_handler.page.goto(url)
    
    async def _analyze_page(
        self,
        platform_handler: Any,
        url: str
    ) -> Dict[str, Any]:
        """
        分析页面内容
        
        Args:
            platform_handler: 平台处理器
            url: 页面URL
            
        Returns:
            页面分析结果
        """
        page_analysis = {
            'url': url,
            'title': '',
            'elements': [],
            'content_preview': ''
        }
        
        try:
            # 尝试获取页面标题
            if hasattr(platform_handler, 'get_page_title'):
                page_analysis['title'] = await platform_handler.get_page_title()
            elif hasattr(platform_handler, 'page'):
                page_analysis['title'] = await platform_handler.page.title()
            
            # 尝试获取页面元素
            if hasattr(platform_handler, 'get_page_elements'):
                page_analysis['elements'] = await platform_handler.get_page_elements()
            elif hasattr(platform_handler, 'analyze_page'):
                analysis = await platform_handler.analyze_page(url)
                page_analysis.update(analysis)
            
        except Exception as e:
            logger.warning(f"页面分析失败: {e}")
        
        return page_analysis
    
    async def _discover_safe_links(
        self,
        platform_handler: Any,
        page_analysis: Dict[str, Any],
        current_depth: int
    ) -> List[tuple]:
        """
        发现安全的导航链接
        借鉴示例代码：使用安全过滤器过滤链接
        
        Args:
            platform_handler: 平台处理器
            page_analysis: 页面分析结果
            current_depth: 当前深度
            
        Returns:
            安全链接列表 [(url, description, depth), ...]
        """
        safe_links = []
        platform = self._get_platform_type(platform_handler)
        
        for element in page_analysis.get('elements', []):
            # 使用安全过滤器检查
            should_skip = await self.filter.should_skip_operation(
                element,
                platform,
                f"页面: {page_analysis.get('title', '')}"
            )
            
            if not should_skip:
                # 这是一个安全操作，提取链接信息
                link_info = await self._extract_link_info(platform_handler, element)
                if link_info and await self._is_safe_navigation(link_info):
                    safe_links.append((
                        link_info['target'],
                        link_info['description'],
                        current_depth + 1
                    ))
            else:
                # 记录跳过的操作
                self.session_state['skipped_destructive_operations'].append({
                    'element': element,
                    'reason': '安全过滤器判断为危险操作',
                    'page': page_analysis.get('url', '')
                })
        
        return safe_links
    
    async def _extract_link_info(
        self,
        platform_handler: Any,
        element: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        提取链接信息
        
        Args:
            platform_handler: 平台处理器
            element: 元素信息
            
        Returns:
            链接信息字典
        """
        if hasattr(platform_handler, 'extract_link_info'):
            return await platform_handler.extract_link_info(element)
        
        # 默认实现：从元素信息中提取
        target = element.get('href') or element.get('target') or element.get('url', '')
        description = element.get('text') or element.get('label') or element.get('description', '')
        
        if target:
            return {
                'target': target,
                'description': description
            }
        
        return None
    
    async def _is_safe_page(self, page_analysis: Dict[str, Any]) -> bool:
        """
        判断页面是否安全
        借鉴示例代码：检查页面特征
        
        Args:
            page_analysis: 页面分析结果
            
        Returns:
            是否安全
        """
        page_title = page_analysis.get('title', '').lower()
        page_url = page_analysis.get('url', '').lower()
        
        # 危险页面特征
        danger_indicators = [
            'logout', 'signout', 'password', 'delete', 'remove',
            '注销', '退出', '密码', '删除', '账号管理'
        ]
        
        # 安全页面特征
        safe_indicators = [
            'home', 'index', 'main', 'browse', 'search', 'product',
            '首页', '主页', '浏览', '搜索', '商品', '产品'
        ]
        
        # 如果包含危险特征，则跳过
        if any(danger in page_title or danger in page_url for danger in danger_indicators):
            return False
        
        # 如果包含安全特征，则认为是安全的
        if any(safe in page_title or safe in page_url for safe in safe_indicators):
            return True
        
        # 使用LLM进行最终判断（可选）
        return await self._llm_page_safety_check(page_analysis)
    
    async def _llm_page_safety_check(self, page_analysis: Dict[str, Any]) -> bool:
        """
        使用LLM判断页面安全性
        借鉴示例代码：LLM辅助判断
        
        Args:
            page_analysis: 页面分析结果
            
        Returns:
            是否安全
        """
        try:
            prompt = f"""
分析以下页面是否适合自动化测试探索：

页面标题: {page_analysis.get('title', '')}
页面URL: {page_analysis.get('url', '')}
页面内容摘要: {page_analysis.get('content_preview', '')}

请判断该页面是否包含以下危险操作：
- 退出登录/注销
- 修改密码/安全设置
- 删除账号/数据
- 其他会导致测试中断的操作

如果页面主要是浏览、查看、搜索等安全操作，请回答"安全"
如果包含危险操作，请回答"危险"
"""
            
            response = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=20,
                temperature=0.1
            )
            return "安全" in response
        except Exception as e:
            logger.warning(f"LLM页面安全检查失败: {e}，默认认为安全")
            return True  # 如果LLM失败，默认认为是安全的
    
    async def _is_safe_navigation(self, link_info: Dict[str, Any]) -> bool:
        """
        判断导航是否安全
        借鉴示例代码：使用正则模式匹配
        
        Args:
            link_info: 链接信息
            
        Returns:
            是否安全
        """
        target = link_info.get('target', '').lower()
        description = link_info.get('description', '').lower()
        
        # 安全导航模式
        safe_patterns = [
            r'.*product.*', r'.*item.*', r'.*detail.*', r'.*category.*',
            r'.*search.*', r'.*browse.*', r'.*list.*', r'.*home.*',
            r'.*商品.*', r'.*产品.*', r'.*详情.*', r'.*分类.*',
            r'.*搜索.*', r'.*浏览.*', r'.*列表.*', r'.*首页.*'
        ]
        
        return any(
            re.match(pattern, target) or re.match(pattern, description)
            for pattern in safe_patterns
        )
    
    async def _check_login_status(self, platform_handler: Any) -> bool:
        """
        检查登录状态
        
        Args:
            platform_handler: 平台处理器
            
        Returns:
            是否已登录
        """
        if hasattr(platform_handler, 'check_login_status'):
            return await platform_handler.check_login_status()
        return self.session_state.get('is_logged_in', False)
    
    async def _recover_session(self, platform_handler: Any) -> None:
        """
        恢复测试会话
        借鉴示例代码：会话恢复逻辑
        
        Args:
            platform_handler: 平台处理器
        """
        logger.info("🔄 尝试恢复会话...")
        
        # 这里可以实现会话恢复逻辑
        # 比如重新登录、恢复之前的状态等
        if hasattr(platform_handler, 'recover_session'):
            await platform_handler.recover_session()
        elif hasattr(platform_handler, 'navigate_to_home'):
            await platform_handler.navigate_to_home()
    
    def _get_platform_type(self, platform_handler: Any) -> str:
        """
        获取平台类型
        
        Args:
            platform_handler: 平台处理器
            
        Returns:
            平台类型字符串
        """
        handler_type = type(platform_handler).__name__.lower()
        if 'web' in handler_type:
            return 'web'
        elif 'android' in handler_type:
            return 'android'
        elif 'ios' in handler_type:
            return 'ios'
        return 'unknown'
    
    def reset_session(self) -> None:
        """重置会话状态"""
        self.session_state = {
            'is_logged_in': False,
            'visited_safe_pages': set(),
            'skipped_destructive_operations': [],
            'current_user_flow': 'browsing',
            'login_verified': False
        }
        logger.info("🔄 会话状态已重置")


# 创建全局实例
safe_exploration_strategy = SafeExplorationStrategy()




