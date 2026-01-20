"""
成本优化的AI脚本生成器
优先使用模板和规则，必要时才调用大模型
"""
import json
import re
from typing import Dict, Any, List, Optional
from loguru import logger

from app.ai.cost_controller import cost_controller
from app.utils.ai_models import qwen_vl_client, deepseek_client
from app.ai.templates import get_test_template
from app.ai.prompt_engine import prompt_engine
from app.ai.script_validator import script_validator
from app.ai.script_formatter import script_formatter
from app.core.config import settings


class CostAwareScriptGenerator:
    """成本优化的脚本生成器"""
    
    def __init__(self):
        """初始化生成器"""
        self.cost_controller = cost_controller
        self.template_cache = {}
    
    async def generate_test_script(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str = "功能测试",
        transition_graph: Optional[Dict[str, Any]] = None,
        business_context: Optional[Dict[str, Any]] = None,
        page_flow: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        生成测试脚本（成本优化版）
        
        Args:
            elements_data: 元素数据列表
            platform: 平台类型
            test_scenario: 测试场景
            transition_graph: 跳转关系图
            business_context: 业务上下文
            page_flow: 经过分析的页面流
           
        Returns:
            测试脚本代码
        """
        logger.info(f"Generating test script for platform: {platform}")
        
        # 1. 优先使用模板生成
        template_script = await self._generate_from_template(
            elements_data, platform, test_scenario
        )
        
        if template_script and await self._validate_script(template_script):
            logger.info("Generated script from template")
            return template_script
        
        # 2. 使用规则引擎生成
        rule_script = await self._generate_with_rules(
            elements_data,
            platform,
            test_scenario,
            transition_graph=transition_graph,
            business_context=business_context,
            page_flow=page_flow
        )
        
        if rule_script and await self._validate_script(rule_script):
            logger.info("Generated script with rules")
            return rule_script
        
        # 3. 仅在必要时调用大模型
        if await self._needs_ai_enhancement(elements_data):
            # 检查成本限制
            estimated_tokens = self._estimate_tokens(elements_data)
            
            if await self.cost_controller.can_use_deepseek(estimated_tokens):
                logger.info("Using DeepSeek for script generation")
                
                # 压缩输入数据减少token
                compressed_data = self._compress_elements_data(elements_data)
                
                # 构建优化的prompt
                prompt = self._build_optimized_prompt(
                    compressed_data, platform, test_scenario
                )
                
                # 调用DeepSeek生成脚本
                script = await deepseek_client.generate(
                    prompt=prompt,
                    max_tokens=2000,
                    temperature=0.1
                )
                
                # 记录使用
                await self.cost_controller.record_deepseek_usage(estimated_tokens)
                
                # 后处理脚本
                return await self._post_process_script(script, platform)
            else:
                logger.warning("DeepSeek usage limit reached, using rule-based generation")
                return rule_script or template_script or self._generate_fallback_script(platform)
        
        # 4. 回退到基础脚本
        return rule_script or template_script or self._generate_fallback_script(platform)
    
    async def _generate_from_template(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str
    ) -> Optional[str]:
        """
        基于模板生成脚本
        
        Args:
            elements_data: 元素数据
            platform: 平台类型
            test_scenario: 测试场景
            
        Returns:
            生成的脚本
        """
        try:
            # 识别业务场景
            scenario = self._identify_business_scenario(elements_data)
            
            # 获取模板
            template = get_test_template(scenario, platform)
            
            if template:
                # 填充模板
                return self._fill_template(template, elements_data, platform)
            
            return None
            
        except Exception as e:
            logger.error(f"Error generating from template: {e}")
            return None
    
    async def _generate_with_rules(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str,
        transition_graph: Optional[Dict[str, Any]] = None,
        business_context: Optional[Dict[str, Any]] = None,
        page_flow: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[str]:
        """
        使用规则引擎生成脚本
        """
        try:
            business_info = business_context or {}
            if platform == 'web':
                flow_steps = self._compose_web_flow(
                    elements_data=elements_data,
                    page_flow=page_flow,
                    business_context=business_info,
                    transition_graph=transition_graph
                )
                metadata = {
                    'test_scenario': test_scenario,
                    'entry_url': self._resolve_entry_url(page_flow),
                    'business_goal': business_info.get('scenario', test_scenario),
                    'page_type': business_info.get('page_type', 'general')
                }
                return self._build_web_script(flow_steps, metadata)
            
            steps = self._build_linear_steps(elements_data, platform)
            if platform == 'android':
                return self._build_android_script(steps)
            elif platform == 'ios':
                return self._build_android_script(steps)
            else:
                return None
            
        except Exception as e:
            logger.error(f"Error generating with rules: {e}")
            return None

    def _build_linear_steps(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str
    ) -> List[str]:
        """保留移动端/回退脚本的线性步骤"""
        steps: List[str] = []
        inputs = [e for e in elements_data if e.get('type') in ['input', 'text_field']]
        buttons = [e for e in elements_data if e.get('type') == 'button']
        
        for input_elem in inputs[:3]:
            label = input_elem.get('text') or '输入框'
            steps.append(f"    # 填写{label}")
            if platform == 'web':
                locator = self._selector_to_locator(input_elem)
                locator = locator or "page.locator('input').first"
                steps.append(f"    {locator}.fill('test_data')")
            else:
                resource_id = input_elem.get('resource_id', '')
                steps.append(
                    f"    driver.find_element(By.ID, '{resource_id}').send_keys('test_data')"
                )
        
        for button in buttons[:2]:
            label = button.get('text') or '按钮'
            steps.append(f"    # 点击{label}")
            if platform == 'web':
                locator = self._selector_to_locator(button) or "page.get_by_role('button').first"
                steps.append(f"    {locator}.click()")
            else:
                resource_id = button.get('resource_id', '')
                steps.append(
                    f"    driver.find_element(By.ID, '{resource_id}').click()"
                )
        
        if not steps:
            steps.append("    # TODO: 添加自动生成的步骤")
        return steps

    def _compose_web_flow(
        self,
        elements_data: List[Dict[str, Any]],
        page_flow: Optional[List[Dict[str, Any]]],
        business_context: Dict[str, Any],
        transition_graph: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """根据页面流和UI组件生成步骤计划"""
        flow_source = page_flow or [{
            'page_title': business_context.get('scenario', '主页面'),
            'page_url': None,
            'ui_components': elements_data,
            'business_context': business_context,
            'transition': None
        }]
        
        flow_steps = []
        for idx, entry in enumerate(flow_source):
            components = entry.get('ui_components') or elements_data
            actions = self._build_actions_from_components(components)
            assertions = self._build_assertions_from_components(
                components,
                entry.get('business_context') or business_context,
                entry.get('page_url')
            )
            flow_steps.append({
                'title': entry.get('page_title') or f"页面步骤{idx + 1}",
                'page_url': entry.get('page_url'),
                'actions': actions,
                'assertions': assertions,
                'transition': entry.get('transition')
            })
        
        return flow_steps

    def _build_actions_from_components(
        self,
        components: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """基于组件构建操作集合"""
        if not components:
            return []
        
        sorted_components = sorted(
            components,
            key=lambda comp: comp.get('interaction_priority', 0),
            reverse=True
        )
        actions: List[Dict[str, Any]] = []
        used_labels = set()
        
        for component in sorted_components:
            label = component.get('text') or component.get('description') or component.get('type')
            if label in used_labels:
                continue
            action = self._component_to_action(component)
            if action:
                actions.append(action)
                used_labels.add(label)
            if len(actions) >= 5:
                break
        
        return actions

    def _component_to_action(
        self,
        component: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """将组件映射为操作"""
        locator = self._selector_to_locator(component)
        if not locator:
            return None
        
        label = component.get('text') or component.get('description') or component.get('type') or '元素'
        possible_actions = component.get('possible_actions', [])
        var_name = f"{self._slugify(label)}_el"
        
        if 'input_text' in possible_actions:
            return {
                'description': f"填写{label}",
                'code': [
                    f"{var_name} = {locator}",
                    f"{var_name}.click()",
                    f"{var_name}.fill('auto_test_data')"
                ]
            }
        if 'select_option' in possible_actions:
            return {
                'description': f"选择{label}",
                'code': [
                    f"{var_name} = {locator}",
                    f"{var_name}.select_option(index=0)"
                ]
            }
        if 'click' in possible_actions or 'tap' in possible_actions:
            return {
                'description': f"点击{label}",
                'code': [f"{locator}.click()"]
            }
        if 'scroll' in possible_actions:
            return {
                'description': f"滚动查看{label}",
                'code': [
                    f"{locator}.scroll_into_view_if_needed()",
                    "page.wait_for_timeout(300)"
                ]
            }
        if 'drag' in possible_actions or 'slide' in possible_actions:
            return {
                'description': f"拖拽{label}",
                'code': [f"{locator}.drag_to(page.locator('body'))"]
            }
        
        return {
            'description': f"聚焦{label}",
            'code': [f"{locator}.hover()"]
        }

    def _build_assertions_from_components(
        self,
        components: List[Dict[str, Any]],
        business_context: Dict[str, Any],
        page_url: Optional[str]
    ) -> List[Dict[str, Any]]:
        """根据组件类型生成断言"""
        assertions: List[Dict[str, Any]] = []
        for component in components:
            locator = self._selector_to_locator(component)
            if not locator:
                continue
            hint = component.get('assertion_hint', 'visible')
            code = self._assertion_from_hint(hint, locator)
            if code:
                assertions.append({
                    'description': f"{component.get('text') or component.get('type')}({hint})",
                    'code': code
                })
            if len(assertions) >= 3:
                break
        
        if not assertions:
            page_type = business_context.get('page_type')
            if page_type == 'form_page':
                assertions.append({
                    'description': '表单提交成功提示',
                    'code': ["expect(page.get_by_text('成功')).to_be_visible()"]
                })
            elif page_url:
                safe_url = page_url.replace("'", "\\'")
                assertions.append({
                    'description': '页面URL正确',
                    'code': [f"expect(page).to_have_url('{safe_url}')"]
                })
            else:
                assertions.append({
                    'description': '默认可见性',
                    'code': ["expect(page.locator('body')).to_be_visible()"]
                })
        return assertions

    def _assertion_from_hint(
        self,
        hint: str,
        locator: str
    ) -> List[str]:
        """根据hint输出断言语句"""
        if hint == 'table_rows_visible':
            return [
                f"row_count = {locator}.locator('tr').count()",
                "assert row_count >= 1, '表格应至少展示1行数据'"
            ]
        if hint == 'modal_visible':
            return [f"expect({locator}).to_be_visible()"]
        if hint.startswith('toast::'):
            text = hint.split('::', 1)[1]
            safe_text = text.replace("'", "\\'")
            return [f"expect(page.get_by_text('{safe_text}')).to_be_visible()"]
        if hint == 'form_submit_success':
            return ["expect(page.get_by_text('成功')).to_be_visible()"]
        if hint == 'action_succeeds':
            return ["expect(page).not_to_have_title('错误')"]
        return [f"expect({locator}).to_be_visible()"]

    def _selector_to_locator(self, component: Dict[str, Any]) -> str:
        """将selector字典转换为Playwright表达式"""
        selector = component.get('selector')
        if isinstance(selector, dict):
            locator = selector.get('locator')
            if locator:
                return locator
        if isinstance(selector, str) and selector:
            return selector
        for candidate in component.get('selector_candidates', []):
            locator = candidate.get('locator')
            if locator:
                return locator
        text = (component.get('text') or '').strip()
        if text:
            safe_text = text.replace("'", "\\'")
            return f"page.get_by_text('{safe_text}')"
        return ""

    def _resolve_entry_url(
        self,
        page_flow: Optional[List[Dict[str, Any]]]
    ) -> str:
        """确定起始URL"""
        if page_flow:
            first = page_flow[0]
            if first and first.get('page_url'):
                return first['page_url']
        return settings.WEB_TEST_URL

    def _slugify(self, text: str, default: str = 'element') -> str:
        slug = re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')
        return slug or default
    
    def _build_optimized_prompt(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str
    ) -> str:
        """
        构建优化的prompt减少token
        
        Args:
            elements_data: 元素数据
            platform: 平台类型
            test_scenario: 测试场景
            
        Returns:
            优化的prompt
        """
        # 只取关键元素
        key_elements = elements_data[:5]
        
        # 提取关键信息
        element_summary = []
        for elem in key_elements:
            summary = {
                'type': elem.get('type'),
                'text': elem.get('text', '')[:20],  # 限制文本长度
                'selector': (self._selector_to_locator(elem) or '')[:80]
            }
            element_summary.append(summary)
        
        framework = "pytest + playwright" if platform == "web" else "pytest + appium"
        
        prompt = f"""基于以下UI元素信息，生成{framework}自动化测试脚本：

平台: {platform}
测试场景: {test_scenario}
关键元素: {json.dumps(element_summary, ensure_ascii=False)}

要求：
1. 使用{framework}框架
2. 包含必要的断言
3. 添加Allure报告装饰器
4. 元素定位要稳定
5. 只输出代码，不要解释

代码：
"""
        return prompt
    
    def _compress_elements_data(
        self,
        elements_data: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        压缩元素数据减少token
        
        Args:
            elements_data: 原始元素数据
            
        Returns:
            压缩后的数据
        """
        compressed = []
        
        for elem in elements_data[:10]:  # 最多10个元素
            compressed_elem = {
                'type': elem.get('type'),
                'text': elem.get('text', '')[:30],
                'selector': (self._selector_to_locator(elem) or '')[:80],
                'actions': elem.get('possible_actions', [])[:3]
            }
            compressed.append(compressed_elem)
        
        return compressed
    
    def _estimate_tokens(self, elements_data: List[Dict[str, Any]]) -> int:
        """
        估算token数量
        
        Args:
            elements_data: 元素数据
            
        Returns:
            估算的token数量
        """
        # 简单估算：每个元素约50 tokens，加上prompt约500 tokens
        return len(elements_data) * 50 + 500
    
    async def _needs_ai_enhancement(
        self,
        elements_data: List[Dict[str, Any]]
    ) -> bool:
        """
        判断是否需要AI增强
        
        Args:
            elements_data: 元素数据
            
        Returns:
            是否需要AI
        """
        # 复杂场景需要AI
        if len(elements_data) > 10:
            return True
        
        # 有复杂组件需要AI
        complex_types = ['dropdown', 'slider', 'date_picker', 'file_upload']
        has_complex = any(
            elem.get('type') in complex_types
            for elem in elements_data
        )
        
        return has_complex
    
    async def _validate_script(self, script: str) -> bool:
        """
        验证脚本有效性
        
        Args:
            script: 脚本代码
            
        Returns:
            是否有效
        """
        if not script or len(script) < 50:
            return False
        
        # 检查必要的关键词
        required_keywords = ['def test_', 'import']
        return all(keyword in script for keyword in required_keywords)
    
    async def _post_process_script(
        self,
        script: str,
        platform: str
    ) -> str:
        """
        后处理脚本
        
        Args:
            script: 原始脚本
            platform: 平台类型
            
        Returns:
            处理后的脚本
        """
        # 移除markdown代码块标记
        script = script.replace('```python', '').replace('```', '')
        
        # 确保有必要的导入
        if 'import pytest' not in script:
            script = 'import pytest\n' + script
        
        if platform == 'web' and 'from playwright' not in script:
            script = 'from playwright.sync_api import Page, expect\n' + script
        
        return script.strip()
    
    def _identify_business_scenario(
        self,
        elements_data: List[Dict[str, Any]]
    ) -> str:
        """
        识别业务场景
        
        Args:
            elements_data: 元素数据
            
        Returns:
            业务场景
        """
        # 基于元素文本识别场景
        texts = [elem.get('text', '').lower() for elem in elements_data]
        all_text = ' '.join(texts)
        
        if any(keyword in all_text for keyword in ['login', 'signin', '登录']):
            return 'login'
        elif any(keyword in all_text for keyword in ['register', 'signup', '注册']):
            return 'register'
        elif any(keyword in all_text for keyword in ['search', '搜索']):
            return 'search'
        elif any(keyword in all_text for keyword in ['form', 'submit', '提交']):
            return 'form'
        else:
            return 'general'
    
    def _fill_template(
        self,
        template: str,
        elements_data: List[Dict[str, Any]],
        platform: str
    ) -> str:
        """
        填充模板
        
        Args:
            template: 模板字符串
            elements_data: 元素数据
            platform: 平台类型
            
        Returns:
            填充后的脚本
        """
        # 提取关键元素
        buttons = [e for e in elements_data if e.get('type') == 'button']
        inputs = [e for e in elements_data if e.get('type') in ['input', 'text_field']]
        
        # 填充模板变量
        filled = template.format(
            app_name=platform.capitalize(),
            username_selector=inputs[0].get('selector', '') if inputs else '',
            password_selector=inputs[1].get('selector', '') if len(inputs) > 1 else '',
            login_button_selector=buttons[0].get('selector', '') if buttons else '',
            # 更多变量...
        )
        
        return filled
    
    def _build_web_script(
        self,
        steps: List[Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """构建Web测试脚本"""
        metadata = metadata or {}
        if steps and isinstance(steps[0], dict):
            return self._render_web_flow_script(steps, metadata)
        
        step_lines = steps or ["    # TODO: 添加测试步骤"]
        return f"""import pytest
from playwright.sync_api import Page, expect

def test_web_automation(page: Page):
    \"\"\"Web自动化测试\"\"\"
{chr(10).join(step_lines)}
    
    # 验证结果
    expect(page).to_have_url("*")
"""

    def _render_web_flow_script(
        self,
        flow_steps: List[Dict[str, Any]],
        metadata: Dict[str, Any]
    ) -> str:
        """渲染包含多页面流的Playwright脚本"""
        entry_url = metadata.get('entry_url') or settings.WEB_TEST_URL
        scenario = metadata.get('test_scenario') or "AI自动化巡检"
        business_goal = metadata.get('business_goal') or "自动生成脚本"
        
        if not flow_steps:
            flow_steps = [{
                'title': '基础巡检',
                'actions': [],
                'assertions': [{
                    'description': '页面可加载',
                    'code': [f"expect(page).to_have_url('{entry_url}')"]
                }]
            }]
        
        lines = [
            "import re",
            "import pytest",
            "import allure",
            "from playwright.sync_api import Page, expect",
            "",
            f"@allure.title('{scenario}')",
            "def test_web_automation(page: Page):",
            f"    \"\"\"{business_goal}\"\"\"",
            f"    page.goto('{entry_url}')",
            "    page.wait_for_load_state('networkidle')",
            ""
        ]
        
        for step in flow_steps:
            title = step.get('title') or '自动化步骤'
            lines.append(f"    with allure.step('{title}'):")
            actions = step.get('actions') or []
            assertions = step.get('assertions') or []
            
            if not actions and not assertions:
                lines.append("        # 暂无可执行操作，保留截图参考")
                lines.append("        expect(page.locator('body')).to_be_visible()")
            else:
                for action in actions:
                    lines.append(f"        # 操作: {action.get('description')}")
                    for code_line in action.get('code', []):
                        lines.append(f"        {code_line}")
                for assertion in assertions:
                    lines.append(f"        # 验证: {assertion.get('description')}")
                    for code_line in assertion.get('code', []):
                        lines.append(f"        {code_line}")
            
            transition = step.get('transition')
            if transition and transition.get('type'):
                label = transition.get('label') or transition.get('type')
                lines.append(f"        # 预期跳转: {label}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _build_android_script(self, steps: List[str]) -> str:
        """构建Android测试脚本"""
        return f"""import pytest
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy

def test_android_automation(driver):
    \"\"\"Android自动化测试\"\"\"
{chr(10).join(steps)}
    
    # 验证结果
    assert driver.current_activity
"""
    
    def _generate_fallback_script(self, platform: str) -> str:
        """生成回退脚本"""
        if platform == 'web':
            return self._build_web_script(["    # 基础测试步骤"])
        else:
            return self._build_android_script(["    # 基础测试步骤"])
    
    async def generate_multi_framework_tests(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str = "功能测试"
    ) -> Dict[str, str]:
        """
        生成多框架测试代码
        
        Args:
            elements_data: 元素数据列表
            platform: 平台类型
            test_scenario: 测试场景
            
        Returns:
            包含多种框架测试代码的字典
        """
        logger.info(f"Generating multi-framework tests for platform: {platform}")
        
        tests = {}
        
        if platform == "android":
            # Android多框架
            tests["appium"] = await self._generate_appium_android_tests(elements_data, test_scenario)
            tests["espresso"] = await self._generate_espresso_tests(elements_data, test_scenario)
            tests["ui_automator"] = await self._generate_uiautomator_tests(elements_data, test_scenario)
            tests["business_flows"] = await self._generate_business_flows(elements_data, platform, test_scenario)
            
        elif platform == "ios":
            # iOS多框架
            tests["appium"] = await self._generate_appium_ios_tests(elements_data, test_scenario)
            tests["xcuitest"] = await self._generate_xcuitest_tests(elements_data, test_scenario)
            tests["business_flows"] = await self._generate_business_flows(elements_data, platform, test_scenario)
            
        elif platform == "web":
            # Web多框架
            tests["playwright"] = await self._generate_playwright_tests(elements_data, test_scenario)
            tests["selenium"] = await self._generate_selenium_tests(elements_data, test_scenario)
            tests["business_flows"] = await self._generate_business_flows(elements_data, platform, test_scenario)
        
        return tests
    
    async def _generate_appium_android_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成Appium Android测试"""
        return await self.generate_test_script(elements_data, "android", test_scenario)
    
    async def _generate_espresso_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成Espresso测试"""
        steps = []
        
        for elem in elements_data[:5]:
            resource_id = elem.get('resource_id', '')
            text = elem.get('text', '')
            
            if resource_id:
                steps.append(f"    onView(withId(R.id.{resource_id.split('/')[-1]}))")
                steps.append(f"        .perform(click())")
            elif text:
                steps.append(f"    onView(withText(\"{text}\"))")
                steps.append(f"        .perform(click())")
        
        steps_text = '\n'.join(steps) if steps else '        // No steps'
        return f"""import androidx.test.ext.junit.rules.ActivityScenarioRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import static androidx.test.espresso.Espresso.onView
import static androidx.test.espresso.action.ViewActions.click
import static androidx.test.espresso.matcher.ViewMatchers.withId
import static androidx.test.espresso.matcher.ViewMatchers.withText

@RunWith(AndroidJUnit4::class)
class {test_scenario.replace(' ', '')}Test {{
    
    @get:Rule
    val activityRule = ActivityScenarioRule(MainActivity::class.java)
    
    @Test
    fun test{test_scenario.replace(' ', '')}() {{
{steps_text}
    }}
}}
"""
    
    async def _generate_uiautomator_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成UiAutomator测试"""
        steps = []
        
        for elem in elements_data[:5]:
            resource_id = elem.get('resource_id', '')
            text = elem.get('text', '')
            
            if resource_id:
                steps.append(f"    UiObject button = device.findObject(new UiSelector().resourceId(\"{resource_id}\"));")
                steps.append(f"    button.click();")
            elif text:
                steps.append(f"    UiObject button = device.findObject(new UiSelector().text(\"{text}\"));")
                steps.append(f"    button.click();")
        
        steps_text = '\n'.join(steps) if steps else '        // No steps'
        return f"""import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject
import androidx.test.uiautomator.UiSelector
import org.junit.Before
import org.junit.Test

public class {test_scenario.replace(' ', '')}Test {{
    private UiDevice device;
    
    @Before
    public void setUp() {{
        device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
    }}
    
    @Test
    public void test{test_scenario.replace(' ', '')}() {{
{steps_text}
    }}
}}
"""
    
    async def _generate_appium_ios_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成Appium iOS测试"""
        return await self.generate_test_script(elements_data, "ios", test_scenario)
    
    async def _generate_xcuitest_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成XCUITest测试"""
        steps = []
        
        for elem in elements_data[:5]:
            label = elem.get('label', '')
            name = elem.get('name', '')
            
            if label:
                steps.append(f"    let element = app.buttons[\"{label}\"]")
                steps.append(f"    XCTAssertTrue(element.exists)")
                steps.append(f"    element.tap()")
            elif name:
                steps.append(f"    let element = app.buttons[\"{name}\"]")
                steps.append(f"    XCTAssertTrue(element.exists)")
                steps.append(f"    element.tap()")
        
        steps_text = '\n'.join(steps) if steps else '        // No steps'
        return f"""import XCTest

class {test_scenario.replace(' ', '')}Tests: XCTestCase {{
    var app: XCUIApplication!
    
    override func setUp() {{
        super.setUp()
        app = XCUIApplication()
        app.launch()
    }}
    
    func test{test_scenario.replace(' ', '')}() {{
{steps_text}
    }}
}}
"""
    
    async def _generate_playwright_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成Playwright测试"""
        return await self.generate_test_script(elements_data, "web", test_scenario)
    
    async def _generate_selenium_tests(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str
    ) -> str:
        """生成Selenium测试"""
        steps = []
        
        for elem in elements_data[:5]:
            selector = elem.get('selector', '')
            text = elem.get('text', '')
            
            if selector:
                steps.append(f"    element = driver.find_element(By.CSS_SELECTOR, \"{selector}\")")
                steps.append(f"    element.click()")
            elif text:
                steps.append(f"    element = driver.find_element(By.LINK_TEXT, \"{text}\")")
                steps.append(f"    element.click()")
        
        return f"""import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def test_{test_scenario.lower().replace(' ', '_')}(driver):
    \"\"\"{test_scenario}测试\"\"\"
{chr(10).join(steps) if steps else '    # No steps'}
    
    # 验证结果
    assert driver.current_url
"""
    
    async def _generate_business_flows(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str
    ) -> str:
        """生成业务流测试"""
        # 识别业务场景
        scenario = self._identify_business_scenario(elements_data)
        
        # 使用模板或AI生成业务流测试
        if scenario == 'login':
            return await self._generate_login_flow_test(elements_data, platform)
        elif scenario == 'form':
            return await self._generate_form_flow_test(elements_data, platform)
        else:
            return await self._generate_general_flow_test(elements_data, platform, test_scenario)
    
    async def _generate_login_flow_test(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str
    ) -> str:
        """生成登录流程测试"""
        if platform == 'web':
            return """import pytest
from playwright.sync_api import Page, expect

def test_login_flow(page: Page):
    \"\"\"登录业务流程测试\"\"\"
    # 1. 访问登录页面
    page.goto("/login")
    
    # 2. 填写用户名
    page.fill('input[name="username"]', "test_user")
    
    # 3. 填写密码
    page.fill('input[name="password"]', "test_password")
    
    # 4. 点击登录按钮
    page.click('button[type="submit"]')
    
    # 5. 验证登录成功
    expect(page).to_have_url("/dashboard")
    expect(page.locator(".user-name")).to_contain_text("test_user")
"""
        else:
            return f"# {platform}登录流程测试待实现"
    
    async def _generate_form_flow_test(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str
    ) -> str:
        """生成表单流程测试"""
        return f"# {platform}表单流程测试待实现"
    
    async def _generate_general_flow_test(
        self,
        elements_data: List[Dict[str, Any]],
        platform: str,
        test_scenario: str
    ) -> str:
        """生成通用流程测试"""
        return f"# {platform}通用流程测试: {test_scenario}"


# 创建全局实例
script_generator = CostAwareScriptGenerator()
