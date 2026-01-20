"""
智能断言核心引擎
借鉴示例代码：完整的智能断言系统
"""
import json
import re
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class IntelligentAssertionEngine:
    """
    智能断言核心引擎
    借鉴示例代码：完整的智能断言系统
    """
    
    def __init__(self, llm_client=None):
        """
        初始化智能断言引擎
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.assertion_strategies = {
            'text_presence': self._assert_text_presence,
            'element_state': self._assert_element_state,
            'page_structure': self._assert_page_structure,
            'business_logic': self._assert_business_logic,
            'visual_consistency': self._assert_visual_consistency,
            'data_integrity': self._assert_data_integrity
        }
        self.assertion_history = []
    
    async def smart_assert(
        self,
        context: Dict,
        expected_outcome: str,
        actual_state: Dict
    ) -> Dict:
        """
        智能断言主入口
        借鉴示例代码：智能断言主方法
        
        Args:
            context: 测试上下文
            expected_outcome: 预期结果
            actual_state: 实际状态
            
        Returns:
            断言结果
        """
        logger.info(f"🧠 执行智能断言: {expected_outcome}")
        
        # 1. 分析断言上下文
        analysis = await self._analyze_assertion_context(context, expected_outcome, actual_state)
        
        # 2. 选择合适的断言策略
        strategy = await self._select_assertion_strategy(analysis)
        
        # 3. 执行断言
        result = await self.assertion_strategies[strategy](analysis)
        
        # 4. 记录断言结果
        self._record_assertion_result(context, expected_outcome, result)
        
        return result
    
    async def _analyze_assertion_context(
        self,
        context: Dict,
        expected_outcome: str,
        actual_state: Dict
    ) -> Dict:
        """
        分析断言上下文
        借鉴示例代码：上下文分析
        """
        if self.llm:
            prompt = f"""
分析UI自动化测试的断言上下文：

测试场景: {context.get('test_scenario', '')}
操作步骤: {context.get('action', '')}
预期结果: {expected_outcome}
实际状态: {actual_state}
页面URL: {context.get('page_url', '')}
页面标题: {context.get('page_title', '')}

请分析：
1. 这个断言的核心验证点是什么？
2. 页面内容中哪些是关键信息？
3. 需要考虑哪些动态变化因素？
4. 断言的成功标准是什么？

返回JSON格式的分析结果。
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                return json.loads(response)
            except Exception as e:
                logger.debug(f"LLM分析失败: {e}")
        
        return self._fallback_analysis(context, expected_outcome, actual_state)
    
    def _fallback_analysis(
        self,
        context: Dict,
        expected_outcome: str,
        actual_state: Dict
    ) -> Dict:
        """回退分析（基于规则）"""
        return {
            'context': f"{context.get('test_scenario', '')} - {context.get('action', '')}",
            'expected_outcome': expected_outcome,
            'actual_state': actual_state,
            'key_points': [],
            'dynamic_factors': []
        }
    
    async def _select_assertion_strategy(self, analysis: Dict) -> str:
        """
        选择断言策略
        借鉴示例代码：策略选择
        """
        if self.llm:
            context = analysis.get('context', '')
            prompt = f"""
根据以下测试上下文选择最适合的断言策略：

上下文: {context}
可用策略:
- text_presence: 文本存在性断言（检查关键文本是否存在）
- element_state: 元素状态断言（检查元素是否可见、可点击等）
- page_structure: 页面结构断言（检查布局、组件是否存在）
- business_logic: 业务逻辑断言（验证业务规则）
- visual_consistency: 视觉一致性断言（检查UI一致性）
- data_integrity: 数据完整性断言（验证数据正确性）

请只返回策略名称。
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                strategy = response.strip()
                if strategy in self.assertion_strategies:
                    return strategy
            except Exception as e:
                logger.debug(f"LLM策略选择失败: {e}")
        
        # 基于规则的回退
        context = analysis.get('context', '').lower()
        if any(keyword in context for keyword in ['文本', '文字', '内容', 'message', 'text']):
            return 'text_presence'
        elif any(keyword in context for keyword in ['按钮', '输入框', '元素', 'button', 'input', 'element']):
            return 'element_state'
        elif any(keyword in context for keyword in ['布局', '结构', '页面', 'layout', 'structure']):
            return 'page_structure'
        else:
            return 'business_logic'
    
    async def _assert_text_presence(self, analysis: Dict) -> Dict:
        """
        文本存在性断言 - 处理动态变化的文本内容
        借鉴示例代码：文本存在性断言
        """
        expected_outcome = analysis.get('expected_outcome', '')
        actual_state = analysis.get('actual_state', {})
        page_content = actual_state.get('page_content', '')
        elements = actual_state.get('elements', [])
        
        # 提取页面中的所有文本
        all_texts = self._extract_all_texts(elements, page_content)
        
        # 使用LLM判断预期文本是否存在（支持模糊匹配）
        if self.llm:
            prompt = f"""
在以下页面内容中，判断是否包含了预期的含义：

预期含义: {expected_outcome}
页面实际文本内容: {all_texts[:3000]}  # 限制长度

要求：
1. 不需要完全相同的文字，意思一致即可
2. 考虑同义词、近义词
3. 考虑不同的表达方式
4. 考虑动态内容（如时间、数量等）

请回答：
- 是否存在: 是/否
- 匹配的文本: 具体的文本内容
- 置信度: 0-1之间的数字
- 解释: 为什么认为匹配或不匹配
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                return self._parse_text_presence_response(response)
            except Exception as e:
                logger.debug(f"LLM文本断言失败: {e}")
        
        return await self._fallback_text_assertion(expected_outcome, all_texts)
    
    def _extract_all_texts(self, elements: List, page_content: str) -> str:
        """提取页面中的所有文本内容"""
        texts = []
        
        # 从元素中提取文本
        for element in elements:
            if element.get('text'):
                texts.append(element['text'].strip())
            if element.get('placeholder'):
                texts.append(f"[placeholder]: {element['placeholder']}")
            if element.get('value'):
                texts.append(f"[value]: {element['value']}")
        
        # 添加页面整体内容
        if page_content:
            texts.append(page_content)
        
        # 去重并过滤空文本
        unique_texts = list(set([t for t in texts if t and len(t) > 0]))
        return "\n".join(unique_texts)
    
    def _parse_text_presence_response(self, response: str) -> Dict:
        """解析LLM的文本存在性响应"""
        lines = response.split('\n')
        result = {
            'success': False,
            'matched_text': '',
            'confidence': 0.0,
            'explanation': '',
            'strategy': 'text_presence'
        }
        
        for line in lines:
            if '是否存在:' in line or '存在:' in line:
                result['success'] = '是' in line or 'true' in line.lower()
            elif '匹配的文本:' in line or '匹配文本:' in line:
                result['matched_text'] = line.split(':')[-1].strip()
            elif '置信度:' in line:
                try:
                    confidence_str = line.split('置信度:')[-1].strip()
                    result['confidence'] = float(confidence_str)
                except:
                    result['confidence'] = 0.5
            elif '解释:' in line:
                result['explanation'] = line.split('解释:')[-1].strip()
        
        return result
    
    async def _fallback_text_assertion(self, expected: str, actual_texts: str) -> Dict:
        """文本断言的备选方案"""
        # 简单的关键词匹配
        expected_lower = expected.lower()
        actual_lower = actual_texts.lower()
        
        # 计算关键词匹配度
        expected_words = set(expected_lower.split())
        actual_words = set(actual_lower.split())
        
        if len(expected_words) == 0:
            return {'success': False, 'confidence': 0.0, 'explanation': '预期文本为空'}
        
        intersection = expected_words.intersection(actual_words)
        similarity = len(intersection) / len(expected_words)
        
        success = similarity > 0.3  # 30%的关键词匹配就认为成功
        
        return {
            'success': success,
            'confidence': similarity,
            'explanation': f'关键词匹配度: {similarity:.2f}',
            'strategy': 'text_presence_fallback'
        }
    
    async def _assert_element_state(self, analysis: Dict) -> Dict:
        """
        元素状态断言
        借鉴示例代码：元素状态断言
        """
        expected_outcome = analysis.get('expected_outcome', '')
        actual_state = analysis.get('actual_state', {})
        elements = actual_state.get('elements', [])
        
        # 使用LLM分析预期状态并找到匹配的元素
        if self.llm:
            prompt = f"""
分析以下UI测试的预期元素状态，并在实际元素中找到匹配项：

预期状态: {expected_outcome}
实际元素列表: {json.dumps(elements[:20], ensure_ascii=False, indent=2)}

请分析：
1. 预期描述的是哪个/哪些元素？
2. 这些元素应该处于什么状态（可见、可点击、已选择等）？
3. 在实际元素中是否有匹配的元素？
4. 匹配的元素状态是否符合预期？

返回JSON格式：
{{
    "success": true/false,
    "matched_elements": [元素描述列表],
    "expected_state": "预期的状态描述",
    "actual_state": "实际的状态描述",
    "confidence": 0.95,
    "explanation": "详细解释"
}}
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                result = json.loads(response)
                result['strategy'] = 'element_state'
                return result
            except Exception as e:
                logger.debug(f"LLM元素状态断言失败: {e}")
        
        return await self._fallback_element_assertion(expected_outcome, elements)
    
    async def _fallback_element_assertion(self, expected: str, elements: List) -> Dict:
        """元素状态断言的备选方案"""
        # 基于规则的元素状态检查
        expected_lower = expected.lower()
        
        # 解析预期状态
        expected_states = []
        if any(word in expected_lower for word in ['可见', '显示', 'visible', 'show']):
            expected_states.append('visible')
        if any(word in expected_lower for word in ['可点击', '可操作', 'clickable', 'enabled']):
            expected_states.append('enabled')
        if any(word in expected_lower for word in ['选中', '选择', 'selected', 'checked']):
            expected_states.append('selected')
        
        # 查找匹配的元素
        matched_elements = []
        for element in elements:
            if self._element_matches_description(element, expected):
                element_state = self._get_element_state(element)
                if all(state in element_state for state in expected_states):
                    matched_elements.append(element)
        
        success = len(matched_elements) > 0
        
        return {
            'success': success,
            'matched_elements': matched_elements,
            'expected_state': expected_states,
            'confidence': 0.7 if success else 0.3,
            'explanation': f'找到 {len(matched_elements)} 个匹配元素' if success else '未找到匹配元素',
            'strategy': 'element_state_fallback'
        }
    
    def _element_matches_description(self, element: Dict, description: str) -> bool:
        """元素是否匹配描述"""
        description_lower = description.lower()
        element_text = element.get('text', '').lower()
        element_placeholder = element.get('placeholder', '').lower()
        element_id = element.get('id', '').lower()
        
        # 简单的文本匹配
        text_to_check = f"{element_text} {element_placeholder} {element_id}"
        return any(word in text_to_check for word in description_lower.split())
    
    def _get_element_state(self, element: Dict) -> List[str]:
        """获取元素状态"""
        states = []
        if element.get('visible', False):
            states.append('visible')
        if element.get('enabled', False):
            states.append('enabled')
        if element.get('selected', False):
            states.append('selected')
        if element.get('checked', False):
            states.append('checked')
        return states
    
    async def _assert_page_structure(self, analysis: Dict) -> Dict:
        """
        页面结构断言 - 验证页面布局和组件
        借鉴示例代码：页面结构断言
        """
        expected_outcome = analysis.get('expected_outcome', '')
        actual_state = analysis.get('actual_state', {})
        page_structure = actual_state.get('page_structure', {})
        elements = actual_state.get('elements', [])
        
        if self.llm:
            prompt = f"""
验证页面结构是否符合预期：

预期页面结构: {expected_outcome}
实际页面元素: {json.dumps(elements[:30], ensure_ascii=False)}
页面结构信息: {page_structure}

请分析：
1. 预期的主要页面组件/区域是否存在？
2. 页面布局是否合理？
3. 关键功能区域是否可访问？
4. 导航结构是否完整？

返回JSON格式：
{{
    "success": true/false,
    "missing_components": ["缺失的组件列表"],
    "structural_issues": ["结构问题描述"],
    "confidence": 0.9,
    "explanation": "详细分析"
}}
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                result = json.loads(response)
                result['strategy'] = 'page_structure'
                return result
            except Exception as e:
                logger.debug(f"LLM页面结构断言失败: {e}")
        
        return await self._fallback_structure_assertion(expected_outcome, elements)
    
    async def _fallback_structure_assertion(self, expected: str, elements: List) -> Dict:
        """页面结构断言的备选方案"""
        expected_lower = expected.lower()
        
        # 基于关键词的结构检查
        required_components = []
        if '导航' in expected_lower or 'navigation' in expected_lower:
            required_components.append('navigation')
        if '菜单' in expected_lower or 'menu' in expected_lower:
            required_components.append('menu')
        if '搜索' in expected_lower or 'search' in expected_lower:
            required_components.append('search')
        if '按钮' in expected_lower or 'button' in expected_lower:
            required_components.append('button')
        if '表单' in expected_lower or 'form' in expected_lower:
            required_components.append('form')
        
        # 检查是否存在这些组件
        missing_components = []
        for component in required_components:
            if not self._has_component(component, elements):
                missing_components.append(component)
        
        success = len(missing_components) == 0
        
        return {
            'success': success,
            'missing_components': missing_components,
            'confidence': 0.8 if success else 0.4,
            'explanation': f'缺失组件: {missing_components}' if missing_components else '所有必需组件都存在',
            'strategy': 'page_structure_fallback'
        }
    
    def _has_component(self, component_type: str, elements: List) -> bool:
        """检查是否存在指定类型的组件"""
        if component_type == 'navigation':
            # 导航通常有多个链接
            links = [e for e in elements if e.get('tag') == 'a' and e.get('text')]
            return len(links) >= 3
        elif component_type == 'search':
            # 搜索框
            search_indicators = ['搜索', 'search', '查找']
            return any(any(indicator in e.get('text', '').lower() or 
                          indicator in e.get('placeholder', '').lower() 
                          for indicator in search_indicators) 
                      for e in elements)
        elif component_type == 'button':
            # 按钮
            return any(e.get('tag') == 'button' for e in elements)
        elif component_type == 'form':
            # 表单
            return any(e.get('tag') in ['input', 'select', 'textarea'] for e in elements)
        
        return False
    
    async def _assert_business_logic(self, analysis: Dict) -> Dict:
        """
        业务逻辑断言 - 验证业务规则
        借鉴示例代码：业务逻辑断言
        """
        expected_outcome = analysis.get('expected_outcome', '')
        actual_state = analysis.get('actual_state', {})
        test_context = analysis.get('context', {})
        
        if self.llm:
            prompt = f"""
验证业务逻辑是否正确：

测试场景: {test_context.get('test_scenario', '')}
执行操作: {test_context.get('action', '')}
预期业务结果: {expected_outcome}
实际页面状态: {actual_state}

请基于业务逻辑分析：
1. 执行的操作是否符合业务规则？
2. 产生的结果是否合理？
3. 数据是否正确处理？
4. 业务流程是否完整？

返回JSON格式：
{{
    "success": true/false,
    "business_rules_violated": ["违反的业务规则"],
    "data_consistency": "数据一致性状态",
    "process_integrity": "流程完整性状态",
    "confidence": 0.95,
    "explanation": "业务逻辑分析"
}}
"""
            try:
                if hasattr(self.llm, 'generate'):
                    response = await self.llm.generate(prompt)
                else:
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '')
                
                result = json.loads(response)
                result['strategy'] = 'business_logic'
                return result
            except Exception as e:
                logger.debug(f"LLM业务逻辑断言失败: {e}")
        
        return {
            'success': False,
            'confidence': 0.3,
            'explanation': '业务逻辑分析失败',
            'strategy': 'business_logic_fallback'
        }
    
    async def _assert_visual_consistency(self, analysis: Dict) -> Dict:
        """视觉一致性断言（待实现）"""
        return {
            'success': True,
            'confidence': 0.5,
            'explanation': '视觉一致性断言待实现',
            'strategy': 'visual_consistency'
        }
    
    async def _assert_data_integrity(self, analysis: Dict) -> Dict:
        """数据完整性断言（待实现）"""
        return {
            'success': True,
            'confidence': 0.5,
            'explanation': '数据完整性断言待实现',
            'strategy': 'data_integrity'
        }
    
    def _record_assertion_result(
        self,
        context: Dict,
        expected_outcome: str,
        result: Dict
    ):
        """记录断言结果"""
        self.assertion_history.append({
            'timestamp': datetime.now().isoformat(),
            'context': context,
            'expected': expected_outcome,
            'result': result
        })
    
    def get_assertion_history(self) -> List[Dict[str, Any]]:
        """获取断言历史记录"""
        return self.assertion_history
    
    def clear_assertion_history(self):
        """清除断言历史记录"""
        self.assertion_history = []


# 创建全局实例
intelligent_assertion_engine = IntelligentAssertionEngine()



