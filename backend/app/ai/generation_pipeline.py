"""
端到端脚本生成流水线
整合特征提取、提示词生成、脚本生成、验证和格式化
"""
from typing import Dict, Any, Optional, List
from loguru import logger

from app.ai.feature_extractor import feature_extractor
from app.ai.prompt_engine import prompt_engine
from app.ai.script_generator import script_generator
from app.ai.script_validator import script_validator
from app.ai.script_formatter import script_formatter
from app.ai.cost_controller import cost_controller


class EndToEndScriptGenerator:
    """端到端脚本生成器"""
    
    def __init__(self):
        """初始化生成器"""
        self.feature_extractor = feature_extractor
        self.prompt_engine = prompt_engine
        self.script_generator = script_generator
        self.script_validator = script_validator
        self.script_formatter = script_formatter
        self.cost_controller = cost_controller
        self.max_flow_nodes = 3
    
    async def generate_from_screenshot(
        self,
        screenshot_path: str,
        platform: str,
        test_scenario: str = "功能测试",
        app_config: Optional[Dict[str, Any]] = None,
        transition_graph: Optional[Dict[str, Any]] = None,
        screenshots: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        从截图生成测试脚本的完整流程
        
        Args:
            screenshot_path: 截图路径
            platform: 平台类型
            test_scenario: 测试场景
            app_config: 应用配置
            
        Returns:
            生成结果
        """
        logger.info(f"Starting end-to-end script generation for {screenshot_path}")
        
        result = {
            'success': False,
            'script': '',
            'quality_report': {},
            'ui_features': {},
            'cost_breakdown': {},
            'method': 'unknown'
        }
        
        try:
            # 成本检查
            if not await self._check_budget():
                logger.warning("Budget limit reached, using fallback method")
                return await self._generate_with_fallback(
                    screenshot_path,
                    platform,
                    test_scenario,
                    transition_graph=transition_graph
                )
            
            # 1. 多模态特征提取
            logger.info("Step 1: Extracting UI features...")
            ui_features = await self.feature_extractor.extract_ui_features(
                screenshot_path, platform
            )
            result['ui_features'] = ui_features
            flow_plan = await self._build_page_flow(
                transition_graph,
                screenshots,
                platform,
                primary_path=screenshot_path,
                primary_features=ui_features
            )
            
            # 2. 生成优化提示词
            logger.info("Step 2: Building optimized prompt...")
            prompt = await self.prompt_engine.generate_test_script_prompt(
                ui_features=ui_features,
                platform=platform,
                test_scenario=test_scenario
            )
            
            # 3. 生成测试脚本
            logger.info("Step 3: Generating test script...")
            script = await self.script_generator.generate_test_script(
                elements_data=ui_features.get('ui_components', {}).get('components', []),
                platform=platform,
                test_scenario=test_scenario,
                transition_graph=transition_graph,
                business_context=ui_features.get('business_context', {}),
                page_flow=flow_plan
            )
            
            # 4. 验证脚本
            logger.info("Step 4: Validating script...")
            validation_result = await self.script_validator.validate_script(
                script, platform
            )
            result['quality_report'] = validation_result
            
            # 5. 自动修复问题
            if not validation_result['is_valid']:
                logger.info("Step 5: Auto-fixing issues...")
                script = await self.script_formatter.auto_fix_common_issues(
                    script,
                    validation_result['errors'] + validation_result['warnings']
                )
                
                # 重新验证
                validation_result = await self.script_validator.validate_script(
                    script, platform
                )
                result['quality_report'] = validation_result
            
            # 6. 格式化脚本
            logger.info("Step 6: Formatting script...")
            format_result = await self.script_formatter.format_script(script)
            if format_result['success']:
                script = format_result['formatted_script']
            
            # 7. 记录成本
            await self._record_generation_cost(ui_features, validation_result)
            
            result['success'] = validation_result['is_valid']
            result['script'] = script
            result['method'] = 'ai_enhanced'
            result['cost_breakdown'] = await self.cost_controller.get_usage_stats()
            
            logger.info(f"Script generation completed. Quality score: {validation_result['score']:.2f}")
            
        except Exception as e:
            logger.error(f"Script generation failed: {e}")
            result['error'] = str(e)
            
            # 降级到规则生成
            fallback_result = await self._generate_with_fallback(
                screenshot_path,
                platform,
                test_scenario,
                transition_graph=transition_graph
            )
            return fallback_result
        
        return result
    
    async def _check_budget(self) -> bool:
        """
        检查预算是否充足
        
        Returns:
            是否有预算
        """
        # 检查Qwen-VL和DeepSeek的使用限制
        can_use_qwen = await self.cost_controller.can_use_qwen_vl()
        can_use_deepseek = await self.cost_controller.can_use_deepseek(2000)
        
        return can_use_qwen and can_use_deepseek
    
    async def _generate_with_fallback(
        self,
        screenshot_path: str,
        platform: str,
        test_scenario: str,
        transition_graph: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        降级方案：基于规则的脚本生成
        
        Args:
            screenshot_path: 截图路径
            platform: 平台类型
            test_scenario: 测试场景
            
        Returns:
            生成结果
        """
        logger.info("Using rule-based fallback method")
        
        try:
            # 使用基础特征提取（不调用AI）
            ui_features = {
                'platform': platform,
                'ui_components': {'components': []},
                'text_elements': {'elements': []},
                'business_context': {'scenario': test_scenario}
            }
            
            # 使用规则生成脚本
            script = await self.script_generator.generate_test_script(
                elements_data=[],
                platform=platform,
                test_scenario=test_scenario,
                transition_graph=transition_graph
            )
            
            # 验证脚本
            validation_result = await self.script_validator.validate_script(
                script, platform
            )
            
            # 格式化脚本
            format_result = await self.script_formatter.format_script(script)
            if format_result['success']:
                script = format_result['formatted_script']
            
            return {
                'success': True,
                'script': script,
                'quality_report': validation_result,
                'ui_features': ui_features,
                'cost_breakdown': {'ai_calls': 0, 'tokens_used': 0},
                'method': 'rule_based'
            }
            
        except Exception as e:
            logger.error(f"Fallback generation failed: {e}")
            return {
                'success': False,
                'script': self._get_minimal_template(platform),
                'quality_report': {'score': 0.3, 'errors': [str(e)]},
                'ui_features': {},
                'cost_breakdown': {'ai_calls': 0, 'tokens_used': 0},
                'method': 'minimal_template'
            }

    async def _build_page_flow(
        self,
        transition_graph: Optional[Dict[str, Any]],
        screenshots: Optional[List[Dict[str, Any]]],
        platform: str,
        primary_path: Optional[str],
        primary_features: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """根据跳转关系构建页面流"""
        if not transition_graph or not transition_graph.get('nodes'):
            return []
        
        nodes = sorted(
            transition_graph.get('nodes', []),
            key=lambda item: item.get('index', 0)
        )
        edges = transition_graph.get('edges', [])
        edge_lookup = {
            (edge.get('source'), edge.get('target')): edge
            for edge in edges
        }
        screenshot_lookup = {
            item.get('id'): item for item in (screenshots or [])
        }
        
        flow_plan: List[Dict[str, Any]] = []
        for idx, node in enumerate(nodes[: self.max_flow_nodes]):
            node_id = node.get('id')
            meta = screenshot_lookup.get(node_id, {})
            screenshot_path = node.get('file_path') or meta.get('file_path')
            if not screenshot_path:
                continue
            
            if primary_path and primary_features and screenshot_path == primary_path:
                features = primary_features
            else:
                features = await self.feature_extractor.extract_ui_features(
                    screenshot_path, platform
                )
            
            next_node = nodes[idx + 1] if idx + 1 < len(nodes) else None
            transition_meta = None
            if next_node:
                transition_meta = edge_lookup.get(
                    (node_id, next_node.get('id'))
                )
            
            flow_plan.append({
                'screenshot_id': node_id,
                'page_title': node.get('label') or meta.get('page_title'),
                'page_url': meta.get('page_url'),
                'screenshot_path': screenshot_path,
                'ui_components': features.get('ui_components', {}).get('components', []),
                'business_context': features.get('business_context', {}),
                'text_elements': features.get('text_elements', {}),
                'transition': transition_meta,
                'transition_target': next_node.get('id') if next_node else None
            })
        
        return flow_plan
    
    async def _record_generation_cost(
        self,
        ui_features: Dict[str, Any],
        validation_result: Dict[str, Any]
    ):
        """
        记录生成成本
        
        Args:
            ui_features: UI特征
            validation_result: 验证结果
        """
        try:
            # 记录Qwen-VL使用（如果使用了）
            if ui_features.get('used_qwen_vl', False):
                await self.cost_controller.record_qwen_vl_usage()
            
            # 记录DeepSeek使用（估算）
            estimated_tokens = 2000  # 简化估算
            await self.cost_controller.record_deepseek_usage(estimated_tokens)
            
        except Exception as e:
            logger.error(f"Failed to record cost: {e}")
    
    def _get_minimal_template(self, platform: str) -> str:
        """
        获取最小模板
        
        Args:
            platform: 平台类型
            
        Returns:
            最小模板脚本
        """
        if platform == 'web':
            return '''import pytest
from playwright.sync_api import Page, expect

def test_basic_web(page: Page):
    """基础Web测试"""
    page.goto("https://example.com")
    expect(page).to_have_url("https://example.com")
'''
        elif platform == 'android':
            return '''import pytest
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy

def test_basic_android(driver):
    """基础Android测试"""
    # TODO: 添加测试步骤
    assert driver.current_activity
'''
        else:
            return '''import pytest

def test_basic():
    """基础测试"""
    assert True
'''


# 创建全局实例
generation_pipeline = EndToEndScriptGenerator()
