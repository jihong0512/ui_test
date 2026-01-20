"""
安全操作过滤器
智能识别并跳过破坏性操作，保护测试会话
"""
from typing import Dict, List, Any, Optional
from loguru import logger
import re

from app.utils.ai_models import deepseek_client


class SafeOperationFilter:
    """安全操作过滤器"""
    
    def __init__(self):
        """初始化过滤器"""
        self.destructive_operations = {
            'web': self._get_web_destructive_operations(),
            'android': self._get_android_destructive_operations(),
            'ios': self._get_ios_destructive_operations()
        }
    
    def _get_web_destructive_operations(self) -> Dict[str, List[str]]:
        """Web端破坏性操作关键词"""
        return {
            'logout_keywords': ['退出', '登出', '注销', '退出登录', '其他方式登录', 'sign out', 'logout', 'log out'],
            'account_management_keywords': ['账号管理', '账户设置', '修改密码', '重置密码', '忘记密码', '注销账号', '删除账号', '绑定邮箱', '更改绑定邮箱'],
            'dangerous_actions': ['删除', 'remove', 'delete', 'destroy', 'terminate'],
            'navigation_patterns': [
                r'.*logout.*', r'.*signout.*', r'.*exit.*',
                r'.*password.*change.*', r'.*account.*delete.*',
                r'.*deactivate.*', r'.*close.*account.*'
            ],
            'safe_operations': ['首页', '主页', '浏览', '查看', '搜索', '设置', '个人中心', '购物车', '收藏']
        }
    
    def _get_android_destructive_operations(self) -> Dict[str, List[str]]:
        """Android端破坏性操作"""
        return {
            'logout_keywords': ['退出', '登出', '注销', '退出登录', 'Sign Out', 'Logout'],
            'account_management_keywords': ['账号管理', '账户设置', '修改密码', '安全设置', '注销账号'],
            'dangerous_actions': ['删除', '清除数据', '卸载', '卸载应用'],
            'safe_operations': ['首页', '主页', '浏览', '发现', '我的', '设置']
        }
    
    def _get_ios_destructive_operations(self) -> Dict[str, List[str]]:
        """iOS端破坏性操作"""
        return {
            'logout_keywords': ['退出', '登出', '注销', 'Sign Out', 'Logout'],
            'account_management_keywords': ['Account', 'Settings', 'Password', 'Delete Account'],
            'dangerous_actions': ['Delete', 'Remove', 'Erase'],
            'safe_operations': ['Home', 'Browse', 'Discover', 'Profile']
        }
    
    async def should_skip_operation(
        self,
        element_info: Dict[str, Any],
        platform: str,
        current_context: str = ""
    ) -> bool:
        """
        判断是否应该跳过该操作
        
        Args:
            element_info: 元素信息字典
            platform: 平台类型 ('web', 'android', 'ios')
            current_context: 当前上下文信息
            
        Returns:
            是否应该跳过
        """
        # 1. 基于规则的快速过滤
        if self._quick_filter(element_info, platform):
            logger.info(f"🚫 跳过破坏性操作: {element_info.get('text', '')}")
            return True
        
        # 2. 使用LLM进行智能判断（可选，如果成本允许）
        if await self._should_use_llm_check(element_info, platform):
            if await self._llm_safety_check(element_info, platform, current_context):
                logger.info(f"🤖 LLM判断跳过: {element_info.get('text', '')}")
                return True
        
        return False
    
    def _quick_filter(self, element_info: Dict[str, Any], platform: str) -> bool:
        """
        基于规则的快速过滤
        借鉴示例代码：更全面地检查元素属性
        
        Args:
            element_info: 元素信息
            platform: 平台类型
            
        Returns:
            是否应该跳过
        """
        ops = self.destructive_operations.get(platform, {})
        if not ops:
            return False
        
        # 借鉴示例代码：收集更多元素属性用于检查
        element_text = element_info.get('text', '').lower()
        element_id = element_info.get('id', '').lower()
        element_placeholder = element_info.get('placeholder', '').lower()
        element_href = element_info.get('href', '').lower()
        element_class = element_info.get('className', '').lower()
        element_name = element_info.get('name', '').lower()
        element_label = element_info.get('label', '').lower()
        element_value = element_info.get('value', '').lower()
        element_aria_label = element_info.get('aria-label', '').lower()
        
        # 组合所有文本信息（借鉴示例代码的全面性）
        text_to_check = (
            f"{element_text} {element_id} {element_placeholder} {element_href} "
            f"{element_class} {element_name} {element_label} {element_value} {element_aria_label}"
        )
        
        # 检查退出登录相关
        for keyword in ops.get('logout_keywords', []):
            if keyword.lower() in text_to_check:
                logger.debug(f"匹配退出登录关键词: {keyword}")
                return True
        
        # 检查账号管理相关
        for keyword in ops.get('account_management_keywords', []):
            if keyword.lower() in text_to_check:
                logger.debug(f"匹配账号管理关键词: {keyword}")
                return True
        
        # 检查危险操作
        for keyword in ops.get('dangerous_actions', []):
            if keyword.lower() in text_to_check:
                logger.debug(f"匹配危险操作关键词: {keyword}")
                return True
        
        # 检查URL模式 (Web特有)
        if platform == 'web' and element_href:
            for pattern in ops.get('navigation_patterns', []):
                if re.match(pattern, element_href):
                    logger.debug(f"匹配URL模式: {pattern}")
                    return True
        
        return False
    
    async def _should_use_llm_check(
        self,
        element_info: Dict[str, Any],
        platform: str
    ) -> bool:
        """
        判断是否应该使用LLM检查
        
        Args:
            element_info: 元素信息
            platform: 平台类型
            
        Returns:
            是否应该使用LLM
        """
        # 如果规则过滤已经明确，就不需要LLM
        # 只在模糊情况下使用LLM
        element_text = element_info.get('text', '').lower()
        
        # 模糊关键词：可能安全也可能危险
        ambiguous_keywords = ['设置', 'settings', '管理', 'manage', '配置', 'config']
        
        return any(keyword in element_text for keyword in ambiguous_keywords)
    
    async def _llm_safety_check(
        self,
        element_info: Dict[str, Any],
        platform: str,
        context: str
    ) -> bool:
        """
        使用LLM进行智能安全检查
        
        Args:
            element_info: 元素信息
            platform: 平台类型
            context: 当前上下文
            
        Returns:
            是否应该跳过
        """
        try:
            prompt = f"""
分析以下UI元素是否属于应该跳过的破坏性操作：

平台: {platform}
元素信息: {element_info.get('text', '')} | {element_info.get('id', '')} | {element_info.get('href', '')}
当前上下文: {context}

请判断该元素是否属于以下类别：
1. 退出登录/注销账号
2. 修改密码/重置密码
3. 删除账号/注销账户
4. 清除数据/卸载应用
5. 其他会导致测试中断的操作

请只回答 "是" 或 "否"
"""
            
            response = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=10,
                temperature=0.1
            )
            
            return "是" in response.strip()
            
        except Exception as e:
            logger.warning(f"LLM安全检查失败: {e}，使用保守策略")
            return self._conservative_fallback(element_info, platform)
    
    def _conservative_fallback(
        self,
        element_info: Dict[str, Any],
        platform: str
    ) -> bool:
        """
        保守策略回退（LLM失败时使用）
        
        Args:
            element_info: 元素信息
            platform: 平台类型
            
        Returns:
            是否应该跳过
        """
        suspicious_indicators = [
            '密码', 'password', '退出', 'logout', '删除', 'delete',
            '注销', '卸载', 'uninstall', '重置', 'reset'
        ]
        
        text_to_check = f"{element_info.get('text', '')} {element_info.get('id', '')}"
        return any(indicator in text_to_check.lower() for indicator in suspicious_indicators)
    
    def is_safe_operation(
        self,
        element_info: Dict[str, Any],
        platform: str
    ) -> bool:
        """
        判断是否是安全操作（同步方法，用于快速判断）
        
        Args:
            element_info: 元素信息
            platform: 平台类型
            
        Returns:
            是否是安全操作
        """
        ops = self.destructive_operations.get(platform, {})
        safe_keywords = ops.get('safe_operations', [])
        
        element_text = element_info.get('text', '').lower()
        element_id = element_info.get('id', '').lower()
        
        text_to_check = f"{element_text} {element_id}"
        
        # 如果包含安全关键词，认为是安全的
        return any(keyword.lower() in text_to_check for keyword in safe_keywords)


# 创建全局实例
safe_operation_filter = SafeOperationFilter()

