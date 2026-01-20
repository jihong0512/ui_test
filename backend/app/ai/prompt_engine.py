"""
成本优化的提示词引擎
智能构建和压缩提示词以减少token消耗
"""
from typing import Dict, Any, List, Optional
from loguru import logger


class CostOptimizedPromptEngine:
    """成本优化的提示词引擎"""
    
    def __init__(self):
        """初始化提示词引擎"""
        self.max_tokens = 6000  # 提示词token上限
    
    async def generate_test_script_prompt(
        self,
        ui_features: Dict[str, Any],
        platform: str,
        test_scenario: str = "功能测试",
        retrieved_cases: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        生成成本优化的测试脚本提示词
        
        Args:
            ui_features: UI特征数据
            platform: 平台类型
            test_scenario: 测试场景
            retrieved_cases: 检索到的相似案例
            
        Returns:
            优化后的提示词
        """
        logger.info(f"Generating prompt for platform: {platform}")
        
        # 1. 压缩UI特征信息
        compressed_ui = self._compress_ui_features(ui_features)
        
        # 2. 选择最相关的检索案例
        relevant_cases = self._select_most_relevant_cases(
            retrieved_cases or [], max_count=2
        )
        
        # 3. 构建结构化提示词
        prompt_structure = {
            'role_definition': self._get_role_definition(),
            'ui_context': compressed_ui,
            'reference_examples': relevant_cases,
            'generation_requirements': self._get_generation_requirements(platform),
            'output_format': self._get_output_format_spec()
        }
        
        # 4. 渲染提示词模板
        prompt = self._render_prompt_template(prompt_structure, test_scenario)
        
        # 5. 验证和压缩token
        token_count = self._estimate_tokens(prompt)
        if token_count > self.max_tokens:
            logger.warning(f"Prompt too long ({token_count} tokens), compressing...")
            prompt = self._further_compress_prompt(prompt, token_count)
        
        logger.info(f"Generated prompt with ~{token_count} tokens")
        return prompt
    
    def _compress_ui_features(
        self,
        ui_features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        压缩UI特征信息以减少token
        
        Args:
            ui_features: 原始UI特征
            
        Returns:
            压缩后的特征
        """
        compressed = {
            'platform': ui_features.get('platform', 'unknown'),
            'key_components': [],
            'critical_texts': [],
            'business_goal': ''
        }
        
        # 提取业务目标
        business_context = ui_features.get('business_context', {})
        compressed['business_goal'] = business_context.get('scenario', '通用测试')
        
        # 只保留最重要的交互组件
        ui_components = ui_features.get('ui_components', {})
        components = ui_components.get('components', [])
        interactive_components = [
            c for c in components
            if c.get('interactive', False) or c.get('type') in ['button', 'input', 'text_field']
        ]
        
        # 最多保留8个组件
        for comp in interactive_components[:8]:
            compressed_comp = {
                'type': comp.get('type', 'unknown'),
                'text': comp.get('text', '')[:20],  # 文本截断到20字符
                'actions': comp.get('possible_actions', [])[:2]  # 最多2个操作
            }
            compressed['key_components'].append(compressed_comp)
        
        # 关键文本（最多5个）
        text_elements = ui_features.get('text_elements', {})
        elements = text_elements.get('elements', [])
        
        for text_elem in elements[:5]:
            confidence = text_elem.get('confidence', 0)
            if confidence > 0.7:
                text = text_elem.get('text', '')[:30]  # 截断到30字符
                if text:
                    compressed['critical_texts'].append(text)
        
        return compressed
    
    def _select_most_relevant_cases(
        self,
        retrieved_cases: List[Dict[str, Any]],
        max_count: int = 2
    ) -> List[Dict[str, Any]]:
        """
        选择最相关的检索案例
        
        Args:
            retrieved_cases: 检索到的案例列表
            max_count: 最大数量
            
        Returns:
            筛选后的案例
        """
        if not retrieved_cases:
            return []
        
        # 按相关性分数排序
        sorted_cases = sorted(
            retrieved_cases,
            key=lambda x: x.get('score', 0),
            reverse=True
        )
        
        # 只返回最相关的几个
        return sorted_cases[:max_count]
    
    def _get_role_definition(self) -> str:
        """获取角色定义（精简版，融入项目已有的智能断言和场景化思路）"""
        return """资深UI自动化测试工程师，编写pytest测试脚本。要求：
1. 场景化组织：以页面标题的场景为单位组织测试用例，每个场景以首页开始、首页结束
2. 智能断言：使用智能断言引擎，支持动态内容适配、模糊匹配、业务逻辑校验
3. 智能等待：使用显式等待，避免硬编码sleep，等待元素可见、可点击、页面稳定
4. 错误处理：完善的异常处理，出错时自动截图并记录详细日志
5. 列表操作：支持智能滚动、列表项校验、边界检测
6. 无文本界面：支持视觉定位、坐标点击、元素描述定位
7. 代码质量：结构清晰、定位稳定、集成Allure、支持数据驱动"""
    
    def _get_generation_requirements(self, platform: str) -> Dict[str, str]:
        """
        获取生成要求
        
        Args:
            platform: 平台类型
            
        Returns:
            要求字典
        """
        base_requirements = {
            'code_quality': '代码要稳定、可维护、有适当的错误处理',
            'data_driven': '使用参数化测试，支持多组测试数据',
            'reporting': '集成allure报告，有详细的步骤描述',
            'element_locators': '使用稳定的元素定位策略',
            'scenario_organization': '以页面标题的场景为单位组织测试用例，每个场景以首页开始、首页结束',
            'intelligent_assertion': '使用智能断言，支持动态内容适配、模糊匹配、业务逻辑校验',
            'intelligent_waiting': '使用显式等待，避免硬编码sleep，等待元素可见、可点击、页面稳定',
            'error_handling': '完善的异常处理，出错时自动截图并记录详细日志',
            'list_operations': '支持智能滚动、列表项校验、边界检测',
            'textless_ui': '支持视觉定位、坐标点击、元素描述定位（无文本界面操作）'
        }
        
        platform_specific = {
            'web': {
                'framework': 'pytest + playwright',
                'actions': 'click, fill, select_option等',
                'wait_strategy': '使用智能等待，避免硬编码sleep'
            },
            'android': {
                'framework': 'pytest + appium',
                'actions': 'tap, swipe, scroll, send_keys等',
                'device_handling': '考虑设备兼容性'
            },
            'ios': {
                'framework': 'pytest + appium',
                'actions': 'tap, swipe, scroll, send_keys等',
                'ios_specific': '使用iOS特定的定位策略'
            }
        }
        
        return {**base_requirements, **platform_specific.get(platform, {})}
    
    def _get_output_format_spec(self) -> str:
        """获取输出格式规范（精简版）"""
        return """输出要求：直接输出Python代码（无markdown），包含import、pytest类/方法、allure装饰器、注释。"""
    
    def _render_prompt_template(
        self,
        prompt_data: Dict[str, Any],
        test_scenario: str
    ) -> str:
        """
        渲染提示词模板
        
        Args:
            prompt_data: 提示词数据
            test_scenario: 测试场景
            
        Returns:
            渲染后的提示词
        """
        ui_context = prompt_data['ui_context']
        requirements = prompt_data['generation_requirements']
        
        # 格式化组件信息
        components_info = self._format_components(ui_context['key_components'])
        
        # 格式化参考案例
        reference_examples = self._format_reference_examples(
            prompt_data['reference_examples']
        )
        
        # 格式化要求
        requirements_text = self._format_requirements(requirements)
        
        # 精简模板，减少token消耗
        template = f"""角色：{prompt_data['role_definition']}

场景：{test_scenario}
平台：{ui_context['platform']}
目标：{ui_context['business_goal']}

组件：
{components_info}
文本：{', '.join(ui_context['critical_texts'][:3])}

{reference_examples}

要求：{requirements_text}
格式：{prompt_data['output_format']}

输出测试脚本：
"""
        return template
    
    def _format_components(
        self,
        components: List[Dict[str, Any]]
    ) -> str:
        """格式化组件信息"""
        if not components:
            return "  无"
        
        lines = []
        for i, comp in enumerate(components, 1):
            comp_type = comp.get('type', 'unknown')
            text = comp.get('text', '')
            actions = ', '.join(comp.get('actions', []))
            
            line = f"  {i}. {comp_type}"
            if text:
                line += f" (文本: {text})"
            if actions:
                line += f" [操作: {actions}]"
            
            lines.append(line)
        
        return '\n'.join(lines)
    
    def _format_reference_examples(
        self,
        examples: List[Dict[str, Any]]
    ) -> str:
        """格式化参考案例"""
        if not examples:
            return ""
        
        lines = ["# 参考案例（仅供参考思路）"]
        
        for i, example in enumerate(examples, 1):
            lines.append(f"\n## 案例 {i}")
            lines.append(f"场景: {example.get('scenario', '未知')}")
            
            # 只显示关键代码片段
            code_snippet = example.get('code_snippet', '')
            if code_snippet:
                lines.append(f"```python\n{code_snippet[:200]}...\n```")
        
        return '\n'.join(lines)
    
    def _format_requirements(
        self,
        requirements: Dict[str, str]
    ) -> str:
        """格式化要求"""
        lines = []
        for key, value in requirements.items():
            lines.append(f"- {key}: {value}")
        return '\n'.join(lines)
    
    def _estimate_tokens(self, text: str) -> int:
        """
        估算token数量
        
        Args:
            text: 文本内容
            
        Returns:
            估算的token数量
        """
        # 简单估算：中文约1.5字符/token，英文约4字符/token
        # 这里使用平均值2字符/token
        return len(text) // 2
    
    def _further_compress_prompt(
        self,
        prompt: str,
        current_tokens: int
    ) -> str:
        """
        进一步压缩提示词
        
        Args:
            prompt: 原始提示词
            current_tokens: 当前token数
            
        Returns:
            压缩后的提示词
        """
        # 移除参考案例部分
        if "# 参考案例" in prompt:
            parts = prompt.split("# 参考案例")
            prompt = parts[0] + "\n# 生成要求" + parts[1].split("# 生成要求")[1]
        
        # 进一步简化
        prompt = prompt.replace("  ", " ")  # 减少空格
        prompt = '\n'.join(line for line in prompt.split('\n') if line.strip())  # 移除空行
        
        return prompt


# 创建全局实例
prompt_engine = CostOptimizedPromptEngine()

