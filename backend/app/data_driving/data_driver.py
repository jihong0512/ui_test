"""
智能数据驱动生成器
自动创建数据驱动测试和YAML配置
"""
import re
import ast
import yaml
from typing import Dict, Any, List, Optional
from pathlib import Path
from loguru import logger


class SmartDataDriver:
    """智能数据驱动生成器"""
    
    def __init__(self):
        """初始化数据驱动生成器"""
        self.data_dir = Path("test_data")
        self.data_dir.mkdir(exist_ok=True)
    
    async def create_data_driven_test(
        self,
        base_script: str,
        scenario_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建数据驱动测试
        
        Args:
            base_script: 基础测试脚本
            scenario_data: 场景数据
            
        Returns:
            数据驱动测试配置
        """
        logger.info("Creating data-driven test")
        
        try:
            # 1. 分析测试用例结构
            analysis = self._analyze_test_structure(base_script)
            
            # 2. 生成测试数据
            test_data = self._generate_test_data(
                analysis['parameters'],
                scenario_data
            )
            
            # 3. 创建数据驱动配置
            data_config = {
                'test_name': analysis['test_name'],
                'parameters': analysis['parameters'],
                'data_sets': test_data,
                'data_file': f"test_data_{analysis['test_name']}.yaml"
            }
            
            # 4. 生成YAML数据文件
            yaml_path = self._create_data_file(data_config)
            
            # 5. 修改脚本支持数据驱动
            data_driven_script = self._convert_to_data_driven(
                base_script, data_config
            )
            
            return {
                'script': data_driven_script,
                'data_config': data_config,
                'data_file': str(yaml_path)
            }
            
        except Exception as e:
            logger.error(f"Failed to create data-driven test: {e}")
            return {
                'script': base_script,
                'data_config': {},
                'data_file': None,
                'error': str(e)
            }
    
    def _analyze_test_structure(self, script: str) -> Dict[str, Any]:
        """
        分析测试用例结构
        
        Args:
            script: 测试脚本
            
        Returns:
            分析结果
        """
        analysis = {
            'test_name': 'unknown',
            'parameters': [],
            'test_functions': []
        }
        
        try:
            tree = ast.parse(script)
            
            # 查找测试函数
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    if node.name.startswith('test_'):
                        analysis['test_name'] = node.name
                        analysis['test_functions'].append(node.name)
                        
                        # 提取函数参数
                        for arg in node.args.args:
                            if arg.arg not in ['self', 'page', 'driver']:
                                analysis['parameters'].append(arg.arg)
            
            # 如果没有找到参数，尝试从脚本中提取常见的测试数据
            if not analysis['parameters']:
                analysis['parameters'] = self._extract_implicit_parameters(script)
            
        except Exception as e:
            logger.error(f"Failed to analyze test structure: {e}")
        
        return analysis
    
    def _extract_implicit_parameters(self, script: str) -> List[str]:
        """
        提取隐式参数
        
        Args:
            script: 测试脚本
            
        Returns:
            参数列表
        """
        parameters = []
        
        # 查找常见的测试数据模式
        patterns = {
            'username': r'username\s*=\s*["\']([^"\']+)["\']',
            'password': r'password\s*=\s*["\']([^"\']+)["\']',
            'email': r'email\s*=\s*["\']([^"\']+)["\']',
            'url': r'goto\(["\']([^"\']+)["\']\)',
        }
        
        for param_name, pattern in patterns.items():
            if re.search(pattern, script):
                parameters.append(param_name)
        
        return parameters
    
    def _generate_test_data(
        self,
        parameters: List[str],
        scenario_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        生成测试数据
        
        Args:
            parameters: 参数列表
            scenario_data: 场景数据
            
        Returns:
            测试数据集
        """
        test_data = []
        
        # 从场景数据中提取
        if 'test_data' in scenario_data:
            test_data = scenario_data['test_data']
        else:
            # 生成默认测试数据
            test_data = self._generate_default_test_data(parameters)
        
        return test_data
    
    def _generate_default_test_data(
        self,
        parameters: List[str]
    ) -> List[Dict[str, Any]]:
        """
        生成默认测试数据
        
        Args:
            parameters: 参数列表
            
        Returns:
            默认测试数据
        """
        default_data = []
        
        # 生成正向测试数据
        positive_case = {}
        for param in parameters:
            if param == 'username':
                positive_case[param] = 'test_user'
            elif param == 'password':
                positive_case[param] = 'Test@123'
            elif param == 'email':
                positive_case[param] = 'test@example.com'
            elif param == 'url':
                positive_case[param] = 'https://example.com'
            else:
                positive_case[param] = f'test_{param}'
        
        positive_case['expected'] = True
        positive_case['description'] = '正向测试用例'
        default_data.append(positive_case)
        
        # 生成负向测试数据
        negative_case = {}
        for param in parameters:
            if param == 'username':
                negative_case[param] = 'invalid_user'
            elif param == 'password':
                negative_case[param] = 'wrong_pass'
            elif param == 'email':
                negative_case[param] = 'invalid@email'
            else:
                negative_case[param] = f'invalid_{param}'
        
        negative_case['expected'] = False
        negative_case['description'] = '负向测试用例'
        default_data.append(negative_case)
        
        return default_data
    
    def _create_data_file(self, data_config: Dict[str, Any]) -> Path:
        """
        创建YAML数据文件
        
        Args:
            data_config: 数据配置
            
        Returns:
            文件路径
        """
        yaml_path = self.data_dir / data_config['data_file']
        
        yaml_data = {
            'test_name': data_config['test_name'],
            'parameters': data_config['parameters'],
            'test_data': data_config['data_sets']
        }
        
        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(yaml_data, f, allow_unicode=True, default_flow_style=False)
        
        logger.info(f"Created data file: {yaml_path}")
        return yaml_path
    
    def _convert_to_data_driven(
        self,
        script: str,
        data_config: Dict[str, Any]
    ) -> str:
        """
        转换为数据驱动格式
        
        Args:
            script: 原始脚本
            data_config: 数据配置
            
        Returns:
            数据驱动脚本
        """
        lines = script.split('\n')
        result_lines = []
        
        # 添加必要的导入
        imports_added = False
        for i, line in enumerate(lines):
            if not imports_added and (line.startswith('import ') or line.startswith('from ')):
                if 'import yaml' not in script:
                    result_lines.append('import yaml')
                if 'import pytest' not in script:
                    result_lines.append('import pytest')
                imports_added = True
            
            # 在测试函数前添加参数化装饰器
            if line.strip().startswith('def test_'):
                # 构建参数化装饰器
                params = ', '.join(data_config['parameters'])
                decorator = f'@pytest.mark.parametrize("{params}", '
                decorator += f'yaml.safe_load(open("{data_config["data_file"]}", "r"))["test_data"])'
                
                result_lines.append(decorator)
            
            result_lines.append(line)
        
        return '\n'.join(result_lines)


# 创建全局实例
data_driver = SmartDataDriver()

