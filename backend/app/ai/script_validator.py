"""
测试脚本验证器
多层级验证测试脚本的质量和正确性
"""
import ast
import re
from typing import Dict, Any, List
from loguru import logger


class PytestScriptValidator:
    """Pytest脚本验证器"""
    
    def __init__(self):
        """初始化验证器"""
        pass
    
    async def validate_script(
        self,
        script_content: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        多层级脚本校验
        
        Args:
            script_content: 脚本内容
            platform: 平台类型
            
        Returns:
            验证结果
        """
        validation_result = {
            'is_valid': False,
            'errors': [],
            'warnings': [],
            'suggestions': [],
            'score': 0.0
        }
        
        try:
            # 1. 语法校验
            syntax_result = self._validate_syntax(script_content)
            if not syntax_result['is_valid']:
                validation_result['errors'].extend(syntax_result['errors'])
                return validation_result
            
            # 2. AST解析校验
            ast_result = self._validate_ast(script_content, platform)
            validation_result['errors'].extend(ast_result['errors'])
            validation_result['warnings'].extend(ast_result['warnings'])
            
            # 3. 语义校验
            semantic_result = self._validate_semantics(script_content, platform)
            validation_result['errors'].extend(semantic_result['errors'])
            validation_result['warnings'].extend(semantic_result['warnings'])
            
            # 4. 框架特定校验
            framework_result = self._validate_framework_specific(script_content, platform)
            validation_result['errors'].extend(framework_result['errors'])
            validation_result['suggestions'].extend(framework_result['suggestions'])
            
            # 计算质量分数
            validation_result['is_valid'] = len(validation_result['errors']) == 0
            validation_result['score'] = self._calculate_quality_score(validation_result)
            
            logger.info(f"Script validation completed. Score: {validation_result['score']:.2f}")
            
        except Exception as e:
            logger.error(f"Validation error: {e}")
            validation_result['errors'].append(f"验证过程出错: {str(e)}")
        
        return validation_result
    
    def _validate_syntax(self, script_content: str) -> Dict[str, Any]:
        """
        语法校验
        
        Args:
            script_content: 脚本内容
            
        Returns:
            验证结果
        """
        try:
            ast.parse(script_content)
            return {'is_valid': True, 'errors': []}
        except SyntaxError as e:
            return {
                'is_valid': False,
                'errors': [f"语法错误: 第{e.lineno}行 - {e.msg}"]
            }
        except Exception as e:
            return {
                'is_valid': False,
                'errors': [f"解析错误: {str(e)}"]
            }
    
    def _validate_ast(
        self,
        script_content: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        AST解析校验
        
        Args:
            script_content: 脚本内容
            platform: 平台类型
            
        Returns:
            验证结果
        """
        errors = []
        warnings = []
        
        try:
            tree = ast.parse(script_content)
            
            # 检查必要的导入
            imports = self._extract_imports(tree)
            required_imports = ['pytest']
            
            if platform == 'web':
                if 'playwright' in script_content.lower():
                    required_imports.extend(['playwright'])
            elif platform in ['android', 'ios']:
                if 'appium' in script_content.lower():
                    required_imports.extend(['appium'])
            
            missing_imports = [
                imp for imp in required_imports
                if not self._has_import(imports, imp)
            ]
            
            if missing_imports:
                warnings.append(f"建议导入: {', '.join(missing_imports)}")
            
            # 检查测试函数
            test_functions = self._extract_test_functions(tree)
            if not test_functions:
                errors.append("未找到测试函数（函数名应以test_开头）")
            
            # 检查allure装饰器
            has_allure = 'allure' in script_content
            if has_allure:
                for func in test_functions:
                    if not self._has_allure_decorator(func):
                        warnings.append(f"测试函数 '{func.name}' 建议添加allure装饰器")
            
        except Exception as e:
            errors.append(f"AST解析错误: {str(e)}")
        
        return {'errors': errors, 'warnings': warnings}
    
    def _validate_semantics(
        self,
        script_content: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        语义校验
        
        Args:
            script_content: 脚本内容
            platform: 平台类型
            
        Returns:
            验证结果
        """
        errors = []
        warnings = []
        
        # 检查元素定位器稳定性
        unstable_locators = self._find_unstable_locators(script_content)
        if unstable_locators:
            warnings.append(f"发现可能不稳定的定位器: {', '.join(unstable_locators[:3])}")
        
        # 检查硬编码等待
        if 'time.sleep(' in script_content or 'sleep(' in script_content:
            warnings.append("发现硬编码等待，建议使用智能等待机制")
        
        # 检查断言完整性
        has_assert = 'assert ' in script_content
        has_expect = 'expect(' in script_content
        
        if not (has_assert or has_expect):
            errors.append("缺少断言语句，测试无法验证结果")
        
        # 平台特定检查
        if platform == 'web':
            if 'page.goto' not in script_content and 'page.navigate' not in script_content:
                warnings.append("Web测试建议包含页面导航操作")
        elif platform in ['android', 'ios']:
            has_find = 'find_element' in script_content or 'find_elements' in script_content
            if not has_find:
                warnings.append("移动端测试建议包含元素查找操作")
        
        return {'errors': errors, 'warnings': warnings}
    
    def _validate_framework_specific(
        self,
        script_content: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        框架特定校验
        
        Args:
            script_content: 脚本内容
            platform: 平台类型
            
        Returns:
            验证结果
        """
        errors = []
        suggestions = []
        
        # Pytest特定检查
        if '@pytest.fixture' in script_content:
            suggestions.append("使用了fixture，确保fixture定义正确")
        
        if '@pytest.mark.parametrize' in script_content:
            suggestions.append("使用了参数化测试，确保参数格式正确")
        
        # Playwright特定检查
        if platform == 'web' and 'playwright' in script_content.lower():
            if 'page.wait_for_' not in script_content:
                suggestions.append("建议使用page.wait_for_*方法等待元素")
        
        # Appium特定检查
        if platform in ['android', 'ios'] and 'appium' in script_content.lower():
            if 'WebDriverWait' not in script_content:
                suggestions.append("建议使用WebDriverWait进行显式等待")
        
        return {'errors': errors, 'suggestions': suggestions}
    
    def _extract_imports(self, tree: ast.AST) -> List[str]:
        """提取导入语句"""
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)
        return imports
    
    def _has_import(self, imports: List[str], module: str) -> bool:
        """检查是否导入了指定模块"""
        return any(module in imp for imp in imports)
    
    def _extract_test_functions(self, tree: ast.AST) -> List[ast.FunctionDef]:
        """提取测试函数"""
        test_functions = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name.startswith('test_'):
                    test_functions.append(node)
        return test_functions
    
    def _has_allure_decorator(self, func: ast.FunctionDef) -> bool:
        """检查函数是否有allure装饰器"""
        for decorator in func.decorator_list:
            if isinstance(decorator, ast.Attribute):
                if decorator.value.id == 'allure':
                    return True
            elif isinstance(decorator, ast.Name):
                if 'allure' in decorator.id:
                    return True
        return False
    
    def _find_unstable_locators(self, script_content: str) -> List[str]:
        """查找不稳定的定位器"""
        unstable_patterns = [
            r'//\*\[\d+\]',  # XPath索引定位
            r'nth-child\(\d+\)',  # CSS nth-child
            r'\.click\(\d+,\s*\d+\)',  # 坐标点击
        ]
        
        unstable_locators = []
        for pattern in unstable_patterns:
            matches = re.findall(pattern, script_content)
            unstable_locators.extend(matches)
        
        return list(set(unstable_locators))
    
    def _calculate_quality_score(
        self,
        validation_result: Dict[str, Any]
    ) -> float:
        """
        计算质量分数
        
        Args:
            validation_result: 验证结果
            
        Returns:
            质量分数 (0.0-1.0)
        """
        score = 1.0
        
        # 错误严重扣分
        error_count = len(validation_result['errors'])
        score -= error_count * 0.3
        
        # 警告轻微扣分
        warning_count = len(validation_result['warnings'])
        score -= warning_count * 0.1
        
        # 建议不扣分，但记录
        suggestion_count = len(validation_result['suggestions'])
        
        # 确保分数在0-1之间
        score = max(0.0, min(1.0, score))
        
        return score


# 创建全局实例
script_validator = PytestScriptValidator()

