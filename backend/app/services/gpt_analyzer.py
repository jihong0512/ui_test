"""
GPT分析服务 - 用于分析测试失败原因
"""
import os
from typing import Dict, Any, List, Optional
from loguru import logger

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    logger.warning("OpenAI library not available, GPT analysis will be disabled")


class GPTAnalyzer:
    """GPT分析器 - 分析测试失败原因并提供优化建议"""
    
    def __init__(self):
        """初始化GPT分析器"""
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.client = None
        
        if OPENAI_AVAILABLE and self.api_key:
            try:
                self.client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.base_url
                )
                logger.info("GPT Analyzer initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
                self.client = None
        else:
            logger.warning("GPT Analyzer not available: API key not set or library not installed")
    
    def is_available(self) -> bool:
        """检查GPT分析器是否可用"""
        return self.client is not None
    
    def analyze_failure(
        self,
        test_case_name: str,
        error_message: str,
        error_trace: str,
        script_content: Optional[str] = None,
        screenshot_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        分析测试失败原因
        
        Args:
            test_case_name: 测试用例名称
            error_message: 错误信息
            error_trace: 错误堆栈
            script_content: 测试脚本内容（可选）
            screenshot_path: 失败截图路径（可选）
            
        Returns:
            分析结果，包含失败原因和优化建议
        """
        if not self.is_available():
            return {
                "available": False,
                "failure_reason": "GPT分析服务不可用",
                "suggestions": ["请检查OpenAI API配置"],
                "optimized_script": None
            }
        
        try:
            # 构建提示词
            prompt = self._build_analysis_prompt(
                test_case_name=test_case_name,
                error_message=error_message,
                error_trace=error_trace,
                script_content=script_content
            )
            
            # 调用GPT API（同步调用，因为OpenAI客户端是同步的）
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的自动化测试专家，擅长分析测试失败原因并提供优化建议。"
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            # 解析响应
            content = response.choices[0].message.content
            
            # 解析JSON格式的响应
            import json
            try:
                # 尝试解析JSON
                result = json.loads(content)
            except:
                # 如果不是JSON，尝试提取关键信息
                result = self._parse_text_response(content)
            
            return {
                "available": True,
                "failure_reason": result.get("failure_reason", "分析失败"),
                "suggestions": result.get("suggestions", []),
                "optimized_script": result.get("optimized_script"),
                "analysis_details": result.get("analysis_details", content)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing failure with GPT: {e}")
            return {
                "available": False,
                "failure_reason": f"分析过程出错: {str(e)}",
                "suggestions": ["请检查错误日志"],
                "optimized_script": None
            }
    
    def _build_analysis_prompt(
        self,
        test_case_name: str,
        error_message: str,
        error_trace: str,
        script_content: Optional[str] = None
    ) -> str:
        """构建分析提示词"""
        prompt = f"""请分析以下测试用例的失败原因，并提供优化建议。

测试用例名称: {test_case_name}

错误信息:
{error_message}

错误堆栈:
{error_trace}
"""
        
        if script_content:
            prompt += f"""
测试脚本内容:
```python
{script_content}
```
"""
        
        prompt += """
请以JSON格式返回分析结果，包含以下字段：
1. failure_reason: 失败原因分析（简要说明）
2. suggestions: 优化建议列表（数组）
3. optimized_script: 优化后的脚本内容（如果可能，提供关键部分的优化代码）
4. analysis_details: 详细分析说明

JSON格式示例:
{
  "failure_reason": "元素定位失败，可能是选择器不稳定或页面加载时间不足",
  "suggestions": [
    "使用更稳定的定位策略，如ID或data-testid",
    "增加显式等待，确保元素加载完成",
    "检查页面结构是否发生变化"
  ],
  "optimized_script": "// 优化后的关键代码片段",
  "analysis_details": "详细分析说明..."
}
"""
        
        return prompt
    
    def _parse_text_response(self, text: str) -> Dict[str, Any]:
        """解析文本响应（当GPT返回的不是JSON时）"""
        # 简单的文本解析逻辑
        lines = text.split('\n')
        failure_reason = ""
        suggestions = []
        optimized_script = None
        
        current_section = None
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            if "失败原因" in line or "failure_reason" in line.lower():
                current_section = "reason"
                failure_reason = line.split(":")[-1].strip() if ":" in line else ""
            elif "建议" in line or "suggestions" in line.lower():
                current_section = "suggestions"
            elif "优化" in line or "optimized" in line.lower():
                current_section = "script"
            elif line.startswith("-") or line.startswith("*") or line.startswith("1."):
                if current_section == "suggestions":
                    suggestions.append(line.lstrip("-*123456789. ").strip())
            elif current_section == "reason" and not failure_reason:
                failure_reason = line
            elif current_section == "script":
                if optimized_script is None:
                    optimized_script = ""
                optimized_script += line + "\n"
        
        return {
            "failure_reason": failure_reason or "无法解析失败原因",
            "suggestions": suggestions if suggestions else ["请查看错误日志获取更多信息"],
            "optimized_script": optimized_script,
            "analysis_details": text
        }


# 创建全局实例
gpt_analyzer = GPTAnalyzer()

