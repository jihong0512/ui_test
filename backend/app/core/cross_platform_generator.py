"""
跨平台测试生成器
借鉴示例代码的设计思路，整合到现有架构
"""
from typing import Dict, Any, List, Optional
from loguru import logger

from app.core.test_config_manager import CrossPlatformTestConfigManager, TestConfig
from app.models.project import PlatformEnum
from app.ai.script_generator import script_generator
from app.utils.test_suite_exporter import test_suite_exporter
from app.core.execution_engine import execution_engine
from app.core.safe_exploration_strategy import safe_exploration_strategy
from app.core.safe_test_enhancer import safe_test_enhancer


class CrossPlatformTestGenerator:
    """
    跨平台测试生成器
    借鉴示例代码的跨平台测试生成思路，但集成到现有架构
    """
    
    def __init__(self):
        """初始化生成器"""
        self.config_manager = CrossPlatformTestConfigManager()
    
    async def generate_cross_platform_tests(
        self,
        configs: List[TestConfig],
        project_id: Optional[int] = None,
        use_safe_exploration: bool = True,
        enhance_safety: bool = True
    ) -> Dict[str, Any]:
        """
        生成跨平台测试套件
        借鉴示例代码的生成流程，整合安全探索和安全增强
        
        Args:
            configs: 测试配置列表
            project_id: 项目ID（可选）
            use_safe_exploration: 是否使用安全探索模式
            enhance_safety: 是否增强测试安全性
            
        Returns:
            完整的测试套件
        """
        logger.info(f"开始生成跨平台测试套件，共{len(configs)}个配置")
        
        complete_test_suite = {}
        skipped_operations_summary = {}
        
        # 为每个配置生成测试
        for config in configs:
            platform = config.platform.value
            logger.info(f"生成 {platform} 平台测试: {config.target}")
            
            try:
                # 1. 获取元素数据（使用安全探索或传统方式）
                if use_safe_exploration:
                    elements_data, skipped_ops = await self._get_elements_data_safely(config)
                    skipped_operations_summary[platform] = skipped_ops
                else:
                    elements_data = await self._get_elements_data(config)
                    skipped_operations_summary[platform] = []
                
                # 2. 生成多框架测试代码
                platform_tests = await script_generator.generate_multi_framework_tests(
                    elements_data=elements_data,
                    platform=platform,
                    test_scenario=config.test_scenario
                )
                
                # 3. 增强测试安全性（如果启用）
                if enhance_safety:
                    for framework, test_code in platform_tests.items():
                        if isinstance(test_code, str):
                            enhanced = await safe_test_enhancer.enhance_test_safety(
                                test_suite={'test_cases': test_code},
                                platform=platform
                            )
                            platform_tests[framework] = enhanced.get('test_cases', test_code)
                
                # 4. 存储到测试套件
                if platform not in complete_test_suite:
                    complete_test_suite[platform] = {}
                
                complete_test_suite[platform].update(platform_tests)
                
            except Exception as e:
                logger.error(f"生成 {platform} 测试失败: {e}")
                continue
        
        # 5. 生成跨平台一致性测试（如果有多平台）
        if len(configs) > 1:
            complete_test_suite["cross_platform"] = await self._generate_consistency_tests(configs)
        
        # 6. 添加安全探索摘要
        complete_test_suite["safety_summary"] = {
            "skipped_operations": skipped_operations_summary,
            "safe_exploration_enabled": use_safe_exploration,
            "safety_enhanced": enhance_safety
        }
        
        logger.info("✅ 跨平台测试套件生成完成")
        return complete_test_suite
    
    async def _get_elements_data(self, config: TestConfig) -> List[Dict[str, Any]]:
        """
        获取元素数据（传统方式）
        这里简化处理，实际应该通过执行引擎获取截图并分析
        
        Args:
            config: 测试配置
            
        Returns:
            元素数据列表
        """
        # 实际实现中，这里应该：
        # 1. 调用execution_engine执行遍历和截图
        # 2. 分析截图获取元素数据
        # 这里返回空列表作为占位符
        return []
    
    async def _get_elements_data_safely(
        self,
        config: TestConfig
    ) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        安全地获取元素数据
        借鉴示例代码：使用安全探索策略
        
        Args:
            config: 测试配置
            
        Returns:
            (元素数据列表, 跳过的操作列表)
        """
        platform = config.platform.value
        
        # 获取平台处理器
        if platform == 'web':
            platform_handler = execution_engine.web_executor
        elif platform == 'android':
            platform_handler = execution_engine.android_executor
        elif platform == 'ios':
            platform_handler = execution_engine.ios_executor
        else:
            logger.warning(f"不支持的平台: {platform}")
            return [], []
        
        if not platform_handler:
            logger.warning(f"平台处理器未初始化: {platform}")
            return [], []
        
        try:
            # 使用安全探索策略
            exploration_result = await safe_exploration_strategy.explore_safely(
                platform_handler=platform_handler,
                start_url=config.target,
                credentials=config.credentials,
                max_depth=3,
                max_pages=30
            )
            
            elements_data = exploration_result.get('elements', [])
            skipped_operations = exploration_result.get('skipped_operations', [])
            
            logger.info(f"安全探索完成，获取 {len(elements_data)} 个元素，跳过 {len(skipped_operations)} 个危险操作")
            
            return elements_data, skipped_operations
            
        except Exception as e:
            logger.error(f"安全探索失败: {e}，回退到传统方式")
            return await self._get_elements_data(config), []
    
    async def _generate_consistency_tests(
        self,
        configs: List[TestConfig]
    ) -> Dict[str, str]:
        """
        生成跨平台一致性测试
        
        Args:
            configs: 测试配置列表
            
        Returns:
            一致性测试代码
        """
        consistency_test = f"""\"\"\"
跨平台一致性测试
验证不同平台的功能一致性
\"\"\"
import pytest
from typing import Dict, Any

class TestCrossPlatformConsistency:
    \"\"\"跨平台一致性测试类\"\"\"
    
    def test_feature_consistency(self):
        \"\"\"测试功能一致性\"\"\"
        platforms = {[c.platform.value for c in configs]}
        
        # 这里应该实现跨平台功能对比逻辑
        # 例如：验证登录流程在不同平台上的一致性
        pass
    
    def test_ui_consistency(self):
        \"\"\"测试UI一致性\"\"\"
        # 验证关键UI元素在不同平台上的存在性
        pass
"""
        return {"consistency": consistency_test}
    
    async def generate_and_export(
        self,
        configs: List[TestConfig],
        suite_name: str,
        project_id: Optional[int] = None,
        export_to_file: bool = True
    ) -> Dict[str, Any]:
        """
        生成并导出测试套件
        借鉴示例代码的完整流程
        
        Args:
            configs: 测试配置列表
            suite_name: 套件名称
            project_id: 项目ID
            export_to_file: 是否导出到文件
            
        Returns:
            生成和导出结果
        """
        # 1. 验证配置
        self.config_manager.configs = configs
        validation = self.config_manager.validate_configs()
        
        if not validation["valid"]:
            logger.error(f"配置验证失败: {validation['errors']}")
            return {
                "success": False,
                "errors": validation["errors"],
                "warnings": validation["warnings"]
            }
        
        # 2. 生成测试套件
        test_suite = await self.generate_cross_platform_tests(configs, project_id)
        
        # 3. 导出到文件（如果启用）
        exported_files = {}
        if export_to_file:
            try:
                exported_files = await test_suite_exporter.export_cross_platform_suite(
                    test_suite=test_suite,
                    suite_name=suite_name,
                    project_id=project_id
                )
                logger.info(f"📁 测试套件已导出到: {exported_files.get('readme', 'N/A')}")
            except Exception as e:
                logger.error(f"导出测试套件失败: {e}")
        
        return {
            "success": True,
            "test_suite": test_suite,
            "exported_files": exported_files,
            "warnings": validation["warnings"],
            "summary": self.config_manager.get_summary()
        }


# 创建全局实例
cross_platform_generator = CrossPlatformTestGenerator()

