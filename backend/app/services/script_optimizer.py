"""
脚本优化建议服务
分析脚本性能瓶颈，提供优化建议
"""
import ast
import re
from typing import Dict, Any, List, Optional
from loguru import logger


class ScriptOptimizer:
    """脚本优化器"""
    
    def analyze_script(self, script_content: str) -> Dict[str, Any]:
        """
        分析脚本并提供优化建议
        
        Args:
            script_content: 脚本内容
            
        Returns:
            分析结果和优化建议
        """
        suggestions = []
        performance_issues = []
        code_quality_issues = []
        
        if not script_content or not script_content.strip():
            return {
                "suggestions": [],
                "performance_issues": [],
                "code_quality_issues": [],
                "optimization_score": 0,
                "message": "Script content is empty"
            }
        
        # 1. 检查硬编码的等待时间
        hardcoded_sleeps = self._find_hardcoded_sleeps(script_content)
        if hardcoded_sleeps:
            suggestions.append({
                "type": "hardcoded_sleep",
                "severity": "medium",
                "count": len(hardcoded_sleeps),
                "suggestion": "使用显式等待（如WebDriverWait）替代固定sleep，提高测试稳定性和执行速度",
                "examples": hardcoded_sleeps[:3]  # 只显示前3个示例
            })
            performance_issues.append("hardcoded_sleep")
        
        # 2. 检查选择器效率
        inefficient_selectors = self._find_inefficient_selectors(script_content)
        if inefficient_selectors:
            suggestions.append({
                "type": "inefficient_selector",
                "severity": "low",
                "count": len(inefficient_selectors),
                "suggestion": "优化选择器策略：优先使用ID、name等稳定属性，避免使用复杂的XPath或CSS选择器",
                "examples": inefficient_selectors[:3]
            })
            performance_issues.append("inefficient_selector")
        
        # 3. 检查重复代码
        duplicate_code = self._find_duplicate_code(script_content)
        if duplicate_code:
            suggestions.append({
                "type": "duplicate_code",
                "severity": "medium",
                "count": len(duplicate_code),
                "suggestion": "提取公共方法或使用fixture减少代码重复，提高可维护性",
                "examples": duplicate_code[:3]
            })
            code_quality_issues.append("duplicate_code")
        
        # 4. 检查缺少等待
        missing_waits = self._find_missing_waits(script_content)
        if missing_waits:
            suggestions.append({
                "type": "missing_wait",
                "severity": "high",
                "count": len(missing_waits),
                "suggestion": "在元素操作前添加显式等待，确保元素已加载，提高测试稳定性",
                "examples": missing_waits[:3]
            })
            code_quality_issues.append("missing_wait")
        
        # 5. 检查异常处理
        missing_exception_handling = self._find_missing_exception_handling(script_content)
        if missing_exception_handling:
            suggestions.append({
                "type": "missing_exception_handling",
                "severity": "medium",
                "count": len(missing_exception_handling),
                "suggestion": "添加适当的异常处理，提高错误信息的可读性和调试效率",
                "examples": missing_exception_handling[:3]
            })
            code_quality_issues.append("missing_exception_handling")
        
        # 6. 检查断言质量
        weak_assertions = self._find_weak_assertions(script_content)
        if weak_assertions:
            suggestions.append({
                "type": "weak_assertion",
                "severity": "low",
                "count": len(weak_assertions),
                "suggestion": "使用更具体的断言，提供清晰的错误信息，便于问题定位",
                "examples": weak_assertions[:3]
            })
            code_quality_issues.append("weak_assertion")
        
        # 计算优化分数（0-100）
        optimization_score = self._calculate_optimization_score(
            len(suggestions),
            len(performance_issues),
            len(code_quality_issues)
        )
        
        return {
            "suggestions": suggestions,
            "performance_issues": performance_issues,
            "code_quality_issues": code_quality_issues,
            "optimization_score": optimization_score,
            "total_issues": len(suggestions),
            "summary": self._generate_summary(suggestions, optimization_score)
        }
    
    def _find_hardcoded_sleeps(self, script_content: str) -> List[Dict[str, Any]]:
        """查找硬编码的sleep"""
        issues = []
        
        # 查找 time.sleep() 调用
        sleep_pattern = r'time\.sleep\s*\(\s*(\d+(?:\.\d+)?)\s*\)'
        matches = re.finditer(sleep_pattern, script_content)
        
        for match in matches:
            line_num = script_content[:match.start()].count('\n') + 1
            sleep_time = match.group(1)
            issues.append({
                "line": line_num,
                "code": match.group(0),
                "sleep_time": sleep_time,
                "message": f"硬编码sleep {sleep_time}秒"
            })
        
        # 查找 asyncio.sleep() 调用
        asyncio_sleep_pattern = r'asyncio\.sleep\s*\(\s*(\d+(?:\.\d+)?)\s*\)'
        matches = re.finditer(asyncio_sleep_pattern, script_content)
        
        for match in matches:
            line_num = script_content[:match.start()].count('\n') + 1
            sleep_time = match.group(1)
            issues.append({
                "line": line_num,
                "code": match.group(0),
                "sleep_time": sleep_time,
                "message": f"硬编码asyncio.sleep {sleep_time}秒"
            })
        
        return issues
    
    def _find_inefficient_selectors(self, script_content: str) -> List[Dict[str, Any]]:
        """查找低效的选择器"""
        issues = []
        
        # 查找复杂的XPath（包含多个/或//）
        xpath_pattern = r'xpath\s*=\s*["\']([^"\']+)["\']'
        matches = re.finditer(xpath_pattern, script_content, re.IGNORECASE)
        
        for match in matches:
            xpath = match.group(1)
            # 如果XPath包含多个层级或复杂表达式
            if xpath.count('/') > 5 or '//' in xpath or 'contains(' in xpath:
                line_num = script_content[:match.start()].count('\n') + 1
                issues.append({
                    "line": line_num,
                    "code": match.group(0),
                    "selector": xpath,
                    "message": "复杂的XPath选择器，可能影响性能"
                })
        
        # 查找CSS选择器中的复杂选择
        css_pattern = r'css\s*=\s*["\']([^"\']+)["\']'
        matches = re.finditer(css_pattern, script_content, re.IGNORECASE)
        
        for match in matches:
            css = match.group(1)
            # 如果CSS选择器包含多个层级
            if css.count('>') > 3 or css.count(' ') > 5:
                line_num = script_content[:match.start()].count('\n') + 1
                issues.append({
                    "line": line_num,
                    "code": match.group(0),
                    "selector": css,
                    "message": "复杂的CSS选择器，可能影响性能"
                })
        
        return issues
    
    def _find_duplicate_code(self, script_content: str) -> List[Dict[str, Any]]:
        """查找重复代码"""
        issues = []
        
        # 简单的重复代码检测：查找重复的函数调用模式
        lines = script_content.split('\n')
        
        # 查找连续重复的代码块（至少3行相同）
        for i in range(len(lines) - 2):
            block = '\n'.join(lines[i:i+3])
            # 检查后续是否有相同的块
            for j in range(i + 3, len(lines) - 2):
                next_block = '\n'.join(lines[j:j+3])
                if block.strip() == next_block.strip() and block.strip():
                    issues.append({
                        "line": i + 1,
                        "code": block[:100],  # 截断
                        "message": "发现重复代码块"
                    })
                    break
        
        return issues[:10]  # 限制返回数量
    
    def _find_missing_waits(self, script_content: str) -> List[Dict[str, Any]]:
        """查找缺少等待的操作"""
        issues = []
        
        # 查找直接的元素操作（没有等待）
        # 模式：直接调用 click(), send_keys() 等，前面没有 wait
        patterns = [
            (r'\.click\s*\(', 'click操作'),
            (r'\.send_keys\s*\(', 'send_keys操作'),
            (r'\.clear\s*\(', 'clear操作'),
        ]
        
        lines = script_content.split('\n')
        for i, line in enumerate(lines):
            for pattern, op_name in patterns:
                if re.search(pattern, line):
                    # 检查前面几行是否有等待
                    has_wait = False
                    for j in range(max(0, i - 5), i):
                        if 'wait' in lines[j].lower() or 'WebDriverWait' in lines[j]:
                            has_wait = True
                            break
                    
                    if not has_wait:
                        issues.append({
                            "line": i + 1,
                            "code": line.strip()[:100],
                            "message": f"{op_name}前缺少显式等待"
                        })
        
        return issues[:10]
    
    def _find_missing_exception_handling(self, script_content: str) -> List[Dict[str, Any]]:
        """查找缺少异常处理的代码"""
        issues = []
        
        # 简单的检查：查找可能抛出异常的操作，但没有try-except
        risky_patterns = [
            (r'\.find_element', '元素查找'),
            (r'\.click\s*\(', '点击操作'),
            (r'\.send_keys\s*\(', '输入操作'),
        ]
        
        lines = script_content.split('\n')
        in_try_block = False
        try_depth = 0
        
        for i, line in enumerate(lines):
            # 跟踪try-except块
            if 'try:' in line or 'try ' in line:
                in_try_block = True
                try_depth += 1
            elif 'except' in line:
                try_depth -= 1
                if try_depth == 0:
                    in_try_block = False
            
            # 检查是否有风险操作但不在try块中
            if not in_try_block:
                for pattern, op_name in risky_patterns:
                    if re.search(pattern, line):
                        issues.append({
                            "line": i + 1,
                            "code": line.strip()[:100],
                            "message": f"{op_name}缺少异常处理"
                        })
                        break
        
        return issues[:10]
    
    def _find_weak_assertions(self, script_content: str) -> List[Dict[str, Any]]:
        """查找弱断言"""
        issues = []
        
        # 查找简单的assert True/False
        weak_patterns = [
            (r'assert\s+True', 'assert True'),
            (r'assert\s+False', 'assert False'),
            (r'assert\s+\w+\s*$', '简单的assert语句'),
        ]
        
        lines = script_content.split('\n')
        for i, line in enumerate(lines):
            for pattern, msg in weak_patterns:
                if re.search(pattern, line):
                    issues.append({
                        "line": i + 1,
                        "code": line.strip()[:100],
                        "message": f"弱断言：{msg}，建议使用更具体的断言"
                    })
                    break
        
        return issues[:5]
    
    def _calculate_optimization_score(
        self,
        total_suggestions: int,
        performance_issues: int,
        code_quality_issues: int
    ) -> int:
        """
        计算优化分数（0-100）
        分数越高，脚本质量越好
        """
        base_score = 100
        
        # 每个建议扣分
        score_deduction = min(total_suggestions * 5, 50)  # 最多扣50分
        
        # 性能问题额外扣分
        performance_deduction = min(performance_issues * 3, 20)  # 最多扣20分
        
        # 代码质量问题额外扣分
        quality_deduction = min(code_quality_issues * 2, 20)  # 最多扣20分
        
        final_score = max(0, base_score - score_deduction - performance_deduction - quality_deduction)
        
        return final_score
    
    def _generate_summary(self, suggestions: List[Dict], score: int) -> str:
        """生成摘要"""
        if not suggestions:
            return f"脚本质量优秀（优化分数：{score}/100），未发现明显问题。"
        
        high_severity = [s for s in suggestions if s.get("severity") == "high"]
        medium_severity = [s for s in suggestions if s.get("severity") == "medium"]
        low_severity = [s for s in suggestions if s.get("severity") == "low"]
        
        summary = f"脚本优化分数：{score}/100。"
        summary += f"发现{len(suggestions)}个优化建议："
        
        if high_severity:
            summary += f" {len(high_severity)}个高优先级问题，"
        if medium_severity:
            summary += f" {len(medium_severity)}个中优先级问题，"
        if low_severity:
            summary += f" {len(low_severity)}个低优先级问题。"
        
        return summary


# 全局实例
script_optimizer = ScriptOptimizer()



