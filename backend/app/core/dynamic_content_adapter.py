"""
动态内容适配器
借鉴示例代码：处理动态内容的断言适配
"""
import re
from typing import Dict, Any, List, Optional
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class DynamicContentAdapter:
    """
    动态内容适配器
    借鉴示例代码：为动态内容适配断言预期
    """
    
    def __init__(self, llm_client=None):
        """
        初始化动态内容适配器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.content_patterns = {}
    
    async def adapt_assertion_for_dynamic_content(
        self,
        expected_outcome: str,
        page_context: Dict
    ) -> str:
        """
        为动态内容适配断言预期
        借鉴示例代码：动态内容适配主方法
        
        Args:
            expected_outcome: 原始断言预期
            page_context: 页面上下文
            
        Returns:
            适配后的断言描述
        """
        # 识别动态内容模式
        dynamic_patterns = await self._identify_dynamic_patterns(expected_outcome, page_context)
        
        if not dynamic_patterns:
            return expected_outcome
        
        # 生成适配后的断言
        if self.llm:
            prompt = f"""
原始断言预期: {expected_outcome}
动态内容模式: {dynamic_patterns}
页面上下文: {page_context}

请生成一个能够处理动态内容的智能断言描述。
考虑以下动态因素：
- 时间相关的内容
- 用户特定的内容  
- 实时变化的数据
- 随机生成的内容

返回适配后的断言描述：
"""
            try:
                if hasattr(self.llm, 'generate'):
                    adapted_outcome = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        adapted_outcome = response.get('content', '')
                    else:
                        adapted_outcome = str(response)
                
                return adapted_outcome.strip()
            except Exception as e:
                logger.debug(f"LLM动态内容适配失败: {e}")
        
        return self._fallback_adaptation(expected_outcome, dynamic_patterns)
    
    async def _identify_dynamic_patterns(
        self,
        expected_outcome: str,
        page_context: Dict
    ) -> List[str]:
        """
        识别动态内容模式
        借鉴示例代码：动态模式识别
        """
        if self.llm:
            prompt = f"""
分析以下断言预期中的动态内容模式：

断言预期: {expected_outcome}
页面内容: {page_context.get('page_content', '')[:1000]}

请识别其中的动态内容，如：
- 时间戳、日期
- 用户姓名、ID
- 数量、计数
- 随机文本
- 动态生成的ID

返回动态模式列表：
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                patterns = [p.strip() for p in response.split('\n') if p.strip()]
                return patterns
            except Exception as e:
                logger.debug(f"LLM动态模式识别失败: {e}")
        
        return self._rule_based_pattern_detection(expected_outcome)
    
    def _rule_based_pattern_detection(self, text: str) -> List[str]:
        """
        基于规则的动态模式检测
        借鉴示例代码：规则模式检测
        """
        patterns = []
        
        # 时间模式
        time_patterns = [
            r'\d{4}-\d{2}-\d{2}',  # 日期
            r'\d{2}:\d{2}:\d{2}',   # 时间
            r'\d+分钟前',            # 相对时间
            r'\d+小时前',
            r'\d+天前',
            r'刚刚',
            r'今天',
            r'昨天'
        ]
        for pattern in time_patterns:
            if re.search(pattern, text):
                patterns.append('time_pattern')
                break
        
        # 数字模式
        if re.search(r'第\d+页', text) or re.search(r'\d+条', text) or re.search(r'\d+个', text):
            patterns.append('numeric_pattern')
        
        # 用户相关模式
        user_indicators = ['用户', '会员', 'customer', 'user', 'ID', 'id']
        if any(indicator in text for indicator in user_indicators):
            patterns.append('user_specific_pattern')
        
        # 随机ID模式
        if re.search(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}', text, re.IGNORECASE):
            patterns.append('uuid_pattern')
        
        return patterns
    
    def _fallback_adaptation(
        self,
        expected_outcome: str,
        patterns: List[str]
    ) -> str:
        """
        动态内容适配的备选方案
        借鉴示例代码：回退适配
        """
        adapted = expected_outcome
        
        # 替换动态内容为模式描述
        if 'time_pattern' in patterns:
            adapted = re.sub(r'\d{4}-\d{2}-\d{2}', '当前日期', adapted)
            adapted = re.sub(r'\d{2}:\d{2}:\d{2}', '当前时间', adapted)
            adapted = re.sub(r'\d+分钟前', '相对时间', adapted)
            adapted = re.sub(r'\d+小时前', '相对时间', adapted)
            adapted = re.sub(r'\d+天前', '相对时间', adapted)
        
        if 'numeric_pattern' in patterns:
            adapted = re.sub(r'第\d+页', '第N页', adapted)
            adapted = re.sub(r'\d+条', 'N条', adapted)
            adapted = re.sub(r'\d+个', 'N个', adapted)
        
        if 'uuid_pattern' in patterns:
            adapted = re.sub(
                r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}',
                '动态ID',
                adapted,
                flags=re.IGNORECASE
            )
        
        return adapted


# 创建全局实例
dynamic_content_adapter = DynamicContentAdapter()



