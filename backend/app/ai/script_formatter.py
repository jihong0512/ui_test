"""
测试脚本格式化器
自动格式化和修复测试脚本
"""
import re
from typing import Dict, Any, List
from loguru import logger


class PytestScriptFormatter:
    """Pytest脚本格式化器"""
    
    def __init__(self):
        """初始化格式化器"""
        pass
    
    async def format_script(self, script_content: str) -> Dict[str, Any]:
        """
        格式化脚本
        
        Args:
            script_content: 脚本内容
            
        Returns:
            格式化结果
        """
        try:
            formatted = script_content
            
            # 1. 清理markdown标记
            formatted = self._remove_markdown_markers(formatted)
            
            # 2. 标准化导入语句
            formatted = self._standardize_imports(formatted)
            
            # 3. 标准化缩进
            formatted = self._standardize_indentation(formatted)
            
            # 4. 移除多余空行
            formatted = self._remove_extra_blank_lines(formatted)
            
            # 5. 添加必要的空行
            formatted = self._add_necessary_blank_lines(formatted)
            
            return {
                'success': True,
                'formatted_script': formatted,
                'changes_made': formatted != script_content
            }
            
        except Exception as e:
            logger.error(f"Formatting error: {e}")
            return {
                'success': False,
                'error': str(e),
                'formatted_script': script_content,
                'changes_made': False
            }
    
    async def auto_fix_common_issues(
        self,
        script_content: str,
        validation_errors: List[str]
    ) -> str:
        """
        自动修复常见问题
        
        Args:
            script_content: 脚本内容
            validation_errors: 验证错误列表
            
        Returns:
            修复后的脚本
        """
        fixed_script = script_content
        
        try:
            # 自动添加缺失的导入
            if any("建议导入" in err for err in validation_errors):
                fixed_script = self._add_missing_imports(fixed_script, validation_errors)
            
            # 添加allure装饰器
            if any("allure装饰器" in err for err in validation_errors):
                fixed_script = self._add_allure_decorators(fixed_script)
            
            # 修复硬编码等待
            if any("硬编码等待" in err for err in validation_errors):
                fixed_script = self._fix_hard_coded_waits(fixed_script)
            
            logger.info("Auto-fixed common issues")
            
        except Exception as e:
            logger.error(f"Auto-fix error: {e}")
        
        return fixed_script
    
    def _remove_markdown_markers(self, script: str) -> str:
        """移除markdown代码块标记"""
        # 移除```python 和 ```
        script = re.sub(r'```python\s*\n', '', script)
        script = re.sub(r'```\s*$', '', script)
        script = re.sub(r'```', '', script)
        return script.strip()
    
    def _standardize_imports(self, script: str) -> str:
        """标准化导入语句"""
        lines = script.split('\n')
        import_lines = []
        other_lines = []
        
        for line in lines:
            stripped = line.strip()
            if stripped.startswith('import ') or stripped.startswith('from '):
                import_lines.append(line)
            else:
                other_lines.append(line)
        
        # 排序导入语句
        import_lines.sort()
        
        # 重新组合
        if import_lines and other_lines:
            return '\n'.join(import_lines) + '\n\n' + '\n'.join(other_lines)
        
        return script
    
    def _standardize_indentation(self, script: str) -> str:
        """标准化缩进（使用4个空格）"""
        lines = script.split('\n')
        standardized_lines = []
        
        for line in lines:
            # 计算当前缩进级别
            stripped = line.lstrip()
            if not stripped:
                standardized_lines.append('')
                continue
            
            # 计算缩进空格数
            indent_count = len(line) - len(stripped)
            
            # 转换为4空格缩进
            indent_level = indent_count // 4
            new_indent = '    ' * indent_level
            
            standardized_lines.append(new_indent + stripped)
        
        return '\n'.join(standardized_lines)
    
    def _remove_extra_blank_lines(self, script: str) -> str:
        """移除多余的空行（最多保留2个连续空行）"""
        # 替换3个或更多连续空行为2个
        script = re.sub(r'\n\n\n+', '\n\n', script)
        return script
    
    def _add_necessary_blank_lines(self, script: str) -> str:
        """添加必要的空行"""
        lines = script.split('\n')
        result_lines = []
        prev_line = ''
        
        for i, line in enumerate(lines):
            stripped = line.strip()
            
            # 在类定义前添加空行
            if stripped.startswith('class ') and prev_line and not prev_line.isspace():
                result_lines.append('')
            
            # 在函数定义前添加空行
            if stripped.startswith('def ') and prev_line and not prev_line.isspace():
                if not prev_line.strip().startswith('@'):  # 除非前一行是装饰器
                    result_lines.append('')
            
            result_lines.append(line)
            prev_line = line
        
        return '\n'.join(result_lines)
    
    def _add_missing_imports(
        self,
        script: str,
        validation_errors: List[str]
    ) -> str:
        """添加缺失的导入"""
        # 提取需要添加的导入
        missing_imports = []
        
        for error in validation_errors:
            if "建议导入" in error:
                # 提取导入模块名
                match = re.search(r'建议导入:\s*(.+)', error)
                if match:
                    imports_str = match.group(1)
                    missing_imports.extend([imp.strip() for imp in imports_str.split(',')])
        
        if not missing_imports:
            return script
        
        # 构建导入语句
        import_statements = []
        for imp in missing_imports:
            if imp == 'pytest':
                import_statements.append('import pytest')
            elif imp == 'allure':
                import_statements.append('import allure')
            elif imp == 'playwright':
                import_statements.append('from playwright.sync_api import Page, expect')
            elif imp == 'appium':
                import_statements.append('from appium import webdriver')
                import_statements.append('from appium.webdriver.common.appiumby import AppiumBy')
        
        # 添加到脚本开头
        if import_statements:
            existing_imports = []
            other_lines = []
            
            for line in script.split('\n'):
                if line.strip().startswith('import ') or line.strip().startswith('from '):
                    existing_imports.append(line)
                else:
                    other_lines.append(line)
            
            # 合并导入
            all_imports = list(set(existing_imports + import_statements))
            all_imports.sort()
            
            script = '\n'.join(all_imports) + '\n\n' + '\n'.join(other_lines)
        
        return script
    
    def _add_allure_decorators(self, script: str) -> str:
        """添加allure装饰器"""
        lines = script.split('\n')
        result_lines = []
        
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            
            # 检查是否是测试函数定义
            if stripped.startswith('def test_'):
                # 检查前一行是否已有allure装饰器
                has_allure = False
                if i > 0:
                    prev_line = lines[i-1].strip()
                    if 'allure' in prev_line:
                        has_allure = True
                
                # 如果没有，添加allure装饰器
                if not has_allure:
                    indent = len(line) - len(line.lstrip())
                    decorator = ' ' * indent + '@allure.story("自动化测试")'
                    result_lines.append(decorator)
            
            result_lines.append(line)
            i += 1
        
        return '\n'.join(result_lines)
    
    def _fix_hard_coded_waits(self, script: str) -> str:
        """修复硬编码等待"""
        # 替换time.sleep为智能等待
        # 这里简化处理，实际应该根据上下文选择合适的等待方式
        
        # Web (Playwright)
        if 'playwright' in script.lower():
            script = re.sub(
                r'time\.sleep\((\d+)\)',
                r'page.wait_for_timeout(\1 * 1000)',
                script
            )
        
        # Mobile (Appium)
        elif 'appium' in script.lower():
            script = re.sub(
                r'time\.sleep\((\d+)\)',
                r'# TODO: 使用WebDriverWait替代硬编码等待\n    time.sleep(\1)',
                script
            )
        
        return script


# 创建全局实例
script_formatter = PytestScriptFormatter()

