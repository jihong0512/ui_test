"""
AI模型工具类
"""
import os
import json
import base64
from typing import List, Dict, Any, Optional
from openai import OpenAI
from loguru import logger

from app.core.config import settings


class QwenVLClient:
    """Qwen-VL-Plus客户端"""

    def __init__(self):
        """初始化Qwen-VL客户端"""
        self.client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0  # 增加到 180 秒超时，适配复杂iOS截图分析
        )
        self.model = settings.VISION_MODEL  # 使用 qwen-vl-plus

        # 设置环境变量
        os.environ["OPENAI_API_KEY"] = settings.QWEN_API_KEY
        os.environ["OPENAI_BASE_URL"] = settings.QWEN_BASE_URL
        os.environ["MIDSCENE_MODEL_NAME"] = settings.VISION_MODEL
        os.environ["MIDSCENE_USE_QWEN3_VL"] = str(settings.MIDSCENE_USE_QWEN3_VL)
    
    def analyze_image(
        self,
        image_path: str,
        prompt: str = "请详细描述这张图片中的UI元素，包括按钮、输入框、文本等，并给出它们的位置和功能。"
    ) -> Dict[str, Any]:
        """
        分析图片中的UI元素
        
        Args:
            image_path: 图片路径
            prompt: 提示词
            
        Returns:
            分析结果
        """
        try:
            # 读取图片并转换为base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")
            
            # 调用API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2000
            )
            
            result = response.choices[0].message.content
            logger.info(f"Image analysis completed for: {image_path}")
            
            return {
                "success": True,
                "analysis": result,
                "model": self.model
            }
        except Exception as e:
            logger.error(f"Error analyzing image: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def extract_elements(
        self,
        image_path: str,
        platform: str = "web"
    ) -> List[Dict[str, Any]]:
        """
        从图片中提取UI元素（增强版，支持精确定位）
        
        Args:
            image_path: 图片路径
            platform: 平台类型 (web, android, ios)
            
        Returns:
            元素列表
        """
        prompt = f"""
        请详细分析这张{platform}平台的UI截图，提取所有可交互的元素和UI组件。
        
        对于每个元素，请提供以下信息（以JSON格式）：
        {{
            "type": "元素类型（button, input, link, text, image, list_item, card, navigation等）",
            "text": "元素上的文本内容（如果有）",
            "position": {{
                "x": "元素中心X坐标（像素）",
                "y": "元素中心Y坐标（像素）",
                "width": "元素宽度（像素）",
                "height": "元素高度（像素）",
                "region": "元素所在区域（top-left, top-center, top-right, center-left, center, center-right, bottom-left, bottom-center, bottom-right）"
            }},
            "description": "元素的功能描述",
            "interactive": "是否可交互（true/false）",
            "possible_actions": ["可能的操作列表，如click, fill, scroll, swipe等"],
            "selector_hints": ["建议的选择器或定位方式"],
            "visual_features": ["视觉特征描述，如颜色、图标、形状等"]
        }}
        
        请以JSON数组格式返回结果，确保每个元素都有完整的定位信息。
        特别关注：
        1. 按钮和可点击元素
        2. 输入框和表单元素
        3. 列表项和卡片
        4. 导航元素
        5. 无文本的图标按钮
        """
        
        result = self.analyze_image(image_path, prompt)
        
        if result["success"]:
            try:
                # 尝试从响应中提取JSON
                analysis_text = result["analysis"]
                
                # 尝试找到JSON数组
                import re
                json_match = re.search(r'\[.*\]', analysis_text, re.DOTALL)
                if json_match:
                    elements = json.loads(json_match.group())
                    # 验证和规范化元素数据
                    normalized_elements = []
                    for elem in elements:
                        if isinstance(elem, dict):
                            normalized_elements.append(self._normalize_element(elem, platform))
                    return normalized_elements
                else:
                    # 如果不是JSON格式，尝试解析文本描述
                    return self._parse_text_analysis(analysis_text)
            except Exception as e:
                logger.warning(f"Failed to parse JSON from Qwen-VL response: {e}")
                # 返回原始分析结果
                return [{"raw_analysis": result["analysis"], "type": "unknown"}]
        else:
            return []
    
    def _normalize_element(self, elem: Dict[str, Any], platform: str) -> Dict[str, Any]:
        """规范化元素数据"""
        normalized = {
            "type": elem.get("type", "unknown"),
            "text": elem.get("text", ""),
            "description": elem.get("description", ""),
            "interactive": elem.get("interactive", True),
            "possible_actions": elem.get("possible_actions", []),
            "selector_hints": elem.get("selector_hints", []),
            "visual_features": elem.get("visual_features", []),
            "platform": platform
        }
        
        # 处理位置信息
        position = elem.get("position", {})
        if isinstance(position, dict):
            normalized["position"] = position
            normalized["region"] = position.get("region", "center")
        else:
            normalized["position"] = {}
            normalized["region"] = str(position) if position else "center"
        
        # 根据类型推断可能的操作
        if not normalized["possible_actions"]:
            elem_type = normalized["type"].lower()
            if "button" in elem_type or "click" in elem_type:
                normalized["possible_actions"] = ["click", "tap"]
            elif "input" in elem_type or "text" in elem_type:
                normalized["possible_actions"] = ["fill", "send_keys", "click"]
            elif "list" in elem_type or "item" in elem_type:
                normalized["possible_actions"] = ["click", "scroll", "swipe"]
            elif "scroll" in elem_type:
                normalized["possible_actions"] = ["scroll", "swipe"]
            else:
                normalized["possible_actions"] = ["click"]
        
        return normalized
    
    def _parse_text_analysis(self, text: str) -> List[Dict[str, Any]]:
        """解析文本分析结果"""
        elements = []
        # 简单的文本解析逻辑
        lines = text.split("\n")
        current_element = {}
        
        for line in lines:
            line = line.strip()
            if not line:
                if current_element:
                    elements.append(current_element)
                    current_element = {}
                continue
            
            # 尝试提取元素信息
            if "按钮" in line or "button" in line.lower():
                current_element["type"] = "button"
            elif "输入" in line or "input" in line.lower():
                current_element["type"] = "input"
            elif "文本" in line or "text" in line.lower():
                current_element["type"] = "text"
        
        if current_element:
            elements.append(current_element)
        
        return elements if elements else [{"raw_analysis": text, "type": "unknown"}]
    
    async def identify_element_with_screenshot(
        self,
        screenshot_path: str,
        element_description: str,
        platform: str = "web"
    ) -> Dict[str, Any]:
        """
        通过截图识别特定元素（用于无文本界面操作）
        
        Args:
            screenshot_path: 截图路径
            element_description: 元素描述（如"右上角的返回按钮"）
            platform: 平台类型
            
        Returns:
            元素识别结果
        """
        prompt = f"""
        请在这张{platform}平台的UI截图中定位以下元素：
        "{element_description}"
        
        请提供以下信息（JSON格式）：
        {{
            "found": true/false,
            "position": {{
                "x": "元素中心X坐标",
                "y": "元素中心Y坐标",
                "width": "宽度",
                "height": "高度"
            }},
            "type": "元素类型",
            "description": "元素详细描述",
            "selector_suggestions": ["建议的选择器"],
            "confidence": "识别置信度（0-1）"
        }}
        """
        
        result = self.analyze_image(screenshot_path, prompt)
        
        if result["success"]:
            try:
                import re
                json_match = re.search(r'\{.*\}', result["analysis"], re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            except:
                pass
        
        return {
            "found": False,
            "error": result.get("error", "Failed to identify element")
        }


class QwenOCRClient:
    """Qwen-VL-OCR客户端"""

    def __init__(self):
        """初始化Qwen-OCR客户端"""
        self.client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0  # 增加到 180 秒超时，适配复杂iOS截图分析
        )
        self.model = settings.OCR_MODEL  # 使用 qwen-vl-ocr

    def extract_text(
        self,
        image_path: str,
        prompt: str = "请识别并提取图片中的所有文本内容，保持原有的布局和格式。"
    ) -> Dict[str, Any]:
        """
        从图片中提取文本

        Args:
            image_path: 图片路径
            prompt: 提示词

        Returns:
            提取的文本结果
        """
        try:
            # 读取图片并转换为base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=2000,
                temperature=0.1  # 低温度确保准确性
            )

            result = response.choices[0].message.content

            return {
                "success": True,
                "text": result,
                "model": self.model
            }

        except Exception as e:
            logger.error(f"Error extracting text from image: {e}")
            return {
                "success": False,
                "error": str(e)
            }


class DeepSeekClient:
    """DeepSeek 客户端（用于生成自动化测试脚本）"""

    def __init__(self):
        """初始化 DeepSeek 客户端"""
        self.client = OpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            timeout=180.0  # 增加到 180 秒超时，适配复杂iOS截图分析
        )
        # 使用 DeepSeek 的代码生成模型
        self.model = "deepseek-chat"
        # 兜底模型：当主模型返回 5xx 或不可用时使用更稳定的轻量模型
        self.fallback_model = "deepseek-coder"
        # API 调用超时时间（秒）
        self.request_timeout = 180.0
    
    async def generate(
        self,
        prompt: str,
        max_tokens: int = 4000,
        temperature: float = 0.7,
        timeout: float | None = None
    ) -> str:
        """
        生成文本（通用方法，带超时保护）

        Args:
            prompt: 提示词
            max_tokens: 最大token数
            temperature: 温度参数
            timeout: 超时时间（秒），默认使用 self.request_timeout

        Returns:
            生成的文本
        """
        import asyncio
        import concurrent.futures

        actual_timeout = timeout or self.request_timeout
        last_error: Exception | None = None
        # 按顺序尝试主模型 -> 兜底模型，避免因为单一模型 5xx 导致任务直接失败
        for model_name in (self.model, self.fallback_model):
            try:
                # 使用线程池执行同步的 OpenAI 调用，以支持 asyncio 超时
                loop = asyncio.get_event_loop()
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = loop.run_in_executor(
                        executor,
                        lambda mn=model_name: self.client.chat.completions.create(
                            model=mn,
                            messages=[
                                {
                                    "role": "system",
                                    "content": "你是一个专业的自动化测试工程师，擅长编写高质量的测试脚本。"
                                },
                                {
                                    "role": "user",
                                    "content": prompt
                                }
                            ],
                            max_tokens=max_tokens,
                            temperature=temperature
                        )
                    )
                    response = await asyncio.wait_for(future, timeout=actual_timeout)

                result = response.choices[0].message.content

                # 清理代码块标记
                if result.startswith("```python"):
                    result = result[9:]
                elif result.startswith("```"):
                    result = result[3:]
                if result.endswith("```"):
                    result = result[:-3]

                if model_name != self.model:
                    logger.warning(
                        f"Primary model {self.model} failed, "
                        f"fallback model {model_name} used successfully."
                    )
                return result.strip()

            except asyncio.TimeoutError:
                last_error = TimeoutError(f"API call to {model_name} timed out after {actual_timeout}s")
                logger.error(f"Timeout generating with {model_name} after {actual_timeout}s")
                if model_name == self.fallback_model:
                    break
                logger.info(f"Trying fallback model {self.fallback_model} due to timeout.")

            except Exception as e:  # noqa: PERF203 - 需要保存第一次异常
                last_error = e
                logger.error(f"Error generating with {model_name}: {e}")
                # 如果是主模型失败，尝试 fallback；否则抛出
                if model_name == self.fallback_model:
                    break
                logger.info(
                    f"Trying fallback model {self.fallback_model} due to primary model error."
                )

        raise RuntimeError(
            f"Failed to generate script with models "
            f"{self.model}/{self.fallback_model}: {last_error}"
        )
    
    def generate_test_script(
        self,
        platform: str,
        elements: List[Dict[str, Any]],
        test_scenario: str = "基本功能测试"
    ) -> str:
        """
        生成测试脚本
        
        Args:
            platform: 平台类型（web, android, ios）
            elements: UI元素列表
            test_scenario: 测试场景描述
            
        Returns:
            测试脚本代码
        """
        try:
            # 构建提示词
            if platform == "web":
                framework = "Playwright"
                example = """
import pytest
from playwright.sync_api import Page, expect

def test_example(page: Page):
    page.goto("https://example.com")
    page.click("button#login")
    expect(page).to_have_title("Dashboard")
"""
            elif platform == "android":
                framework = "Appium"
                example = """
import pytest
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy

def test_example(driver):
    el = driver.find_element(AppiumBy.ID, "com.example:id/button")
    el.click()
    assert driver.find_element(AppiumBy.ID, "com.example:id/title").text == "Success"
"""
            else:  # ios
                framework = "Appium + WDA"
                example = """
import pytest
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy

def test_example(driver):
    el = driver.find_element(AppiumBy.ACCESSIBILITY_ID, "LoginButton")
    el.click()
    assert driver.find_element(AppiumBy.ACCESSIBILITY_ID, "WelcomeText").text == "Welcome"
"""
            
            element_summary = []
            for elem in elements[:10]:
                selector_value = ""
                selector = elem.get('selector')
                if isinstance(selector, dict):
                    selector_value = selector.get('locator', '')
                elif isinstance(selector, str):
                    selector_value = selector
                elif elem.get('selector_candidates'):
                    selector_value = elem['selector_candidates'][0].get('locator', '')
                
                element_summary.append({
                    "type": elem.get('type'),
                    "text": (elem.get('text') or '')[:40],
                    "actions": elem.get('possible_actions', [])[:3],
                    "region": elem.get('region'),
                    "selector": selector_value,
                    "assertion_hint": elem.get('assertion_hint')
                })
            
            prompt = f"""
你是一个专业的自动化测试工程师。请根据以下信息生成{platform}平台的自动化测试脚本。

测试框架: {framework} + Pytest + Allure
测试场景: {test_scenario}

UI元素信息:
{json.dumps(element_summary, ensure_ascii=False, indent=2)}

要求:
1. 使用pytest框架编写测试用例
2. 添加allure报告装饰器
3. 包含适当的断言
4. 添加必要的等待和异常处理
5. 代码要清晰、可维护
6. 添加中文注释说明

参考示例:
{example}

请直接生成完整的Python测试脚本代码，不要包含其他解释。
"""
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的自动化测试工程师，擅长编写高质量的测试脚本。"
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=4000,
                temperature=0.7
            )
            
            script = response.choices[0].message.content
            logger.info(f"Test script generated for platform: {platform}")
            
            # 清理代码块标记
            if script.startswith("```python"):
                script = script[9:]
            if script.startswith("```"):
                script = script[3:]
            if script.endswith("```"):
                script = script[:-3]
            
            return script.strip()
            
        except Exception as e:
            logger.error(f"Error generating test script: {e}")
            return f"# Error generating script: {str(e)}"
    
    def optimize_test_script(
        self,
        script: str,
        feedback: str
    ) -> str:
        """
        优化测试脚本
        
        Args:
            script: 原始脚本
            feedback: 优化建议
            
        Returns:
            优化后的脚本
        """
        try:
            prompt = f"""
请根据以下反馈优化这个测试脚本:

原始脚本:
```python
{script}
```

优化建议:
{feedback}

请直接返回优化后的完整脚本代码，不要包含其他解释。
"""
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个专业的自动化测试工程师，擅长优化测试脚本。"
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=4000,
                temperature=0.7
            )
            
            optimized_script = response.choices[0].message.content
            
            # 清理代码块标记
            if optimized_script.startswith("```python"):
                optimized_script = optimized_script[9:]
            if optimized_script.startswith("```"):
                optimized_script = optimized_script[3:]
            if optimized_script.endswith("```"):
                optimized_script = optimized_script[:-3]
            
            return optimized_script.strip()
            
        except Exception as e:
            logger.error(f"Error optimizing test script: {e}")
            return script


class DeepSeekOCRClient:
    """DeepSeek OCR客户端（替代PaddleOCR）"""
    
    def __init__(self):
        """初始化DeepSeek OCR客户端"""
        self.client = OpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL
        )
        self.model = "deepseek-ocr"
    
    def recognize_text(
        self,
        image_path: str,
        language: str = "ch"
    ) -> Dict[str, Any]:
        """
        识别图片中的文字
        
        Args:
            image_path: 图片路径
            language: 语言代码（ch=中文，en=英文）
            
        Returns:
            OCR识别结果，包含文本和位置信息
        """
        try:
            # 读取图片并转换为base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")
            
            prompt = f"请识别这张图片中的所有文字，返回JSON格式，包含每个文字块的内容和位置坐标（x, y, width, height）。语言：{language}"
            
            # 调用API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=4000
            )
            
            result = response.choices[0].message.content
            logger.info(f"OCR recognition completed for: {image_path}")
            
            # 尝试解析JSON结果
            try:
                import re
                json_match = re.search(r'\{.*\}', result, re.DOTALL)
                if json_match:
                    ocr_data = json.loads(json_match.group())
                    return {
                        "success": True,
                        "text_blocks": ocr_data.get("text_blocks", []),
                        "full_text": ocr_data.get("full_text", ""),
                        "raw_result": result
                    }
            except:
                pass
            
            return {
                "success": True,
                "text_blocks": [],
                "full_text": result,
                "raw_result": result
            }
            
        except Exception as e:
            logger.error(f"Error in OCR recognition: {e}")
            return {
                "success": False,
                "error": str(e),
                "text_blocks": [],
                "full_text": ""
            }
    
    def extract_text_with_positions(
        self,
        image_path: str
    ) -> List[Dict[str, Any]]:
        """
        提取文字及其位置信息
        
        Returns:
            文字块列表，每个包含 text, x, y, width, height
        """
        result = self.recognize_text(image_path)
        if result["success"]:
            return result.get("text_blocks", [])
        return []


class VisionModelClient:
    """多模态视觉模型客户端（支持 qwen-vl-plus 和其他模型）"""

    def __init__(self, model_name: str = "qwen-vl-plus"):
        """
        初始化视觉模型客户端

        Args:
            model_name: 模型名称，支持 "qwen-vl-plus", "gemini-2.0-flash" 等
        """
        # qwen-vl-plus 使用阿里云API
        if "qwen" in model_name.lower():
            self.client = OpenAI(
                api_key=settings.QWEN_API_KEY,
                base_url=settings.QWEN_BASE_URL,
                timeout=180.0
            )
        else:
            self.client = OpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url=settings.DEEPSEEK_BASE_URL
            )
        self.model = model_name

    def analyze_layout(
        self,
        image_path: str,
        platform: str = "web"
    ) -> Dict[str, Any]:
        """
        分析UI布局结构

        Args:
            image_path: 图片路径
            platform: 平台类型 (web, android, ios)

        Returns:
            布局分析结果
        """
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # 修改prompt要求JSON格式输出
            prompt = f"""
请分析这张{platform}平台的UI截图，识别所有可操作的UI元素。

请以JSON格式返回分析结果，格式如下：

{{
    "layout_structure": {{
        "page_type": "页面类型",
        "description": "页面描述"
    }},
    "components": [
        {{"type": "input", "text": "用户名", "description": "输入框", "possible_actions": ["type", "clear"]}},
        {{"type": "input", "text": "密码", "description": "密码输入框", "possible_actions": ["type", "clear"]}},
        {{"type": "button", "text": "登录", "description": "登录按钮", "possible_actions": ["click"]}},
        {{"type": "link", "text": "忘记密码", "description": "链接", "possible_actions": ["click"]}}
    ],
    "interactions": [
        {{"type": "click", "target": "登录按钮", "description": "点击登录"}}
    ]
}}

元素类型说明：
- input: 输入框
- button: 按钮
- link: 链接
- checkbox: 复选框
- radio: 单选按钮
- dropdown: 下拉菜单
- text: 文本标签
- image: 图片
- container: 容器

请识别截图中的所有可操作元素，确保每个元素都有text字段（元素显示的文本）。
"""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=4000,
                temperature=0.1
            )

            result = response.choices[0].message.content
            logger.info(f"Layout analysis completed for: {image_path}")
            logger.debug(f"Raw vision result: {result[:500]}...")

            # 解析JSON结果
            try:
                import re
                # 尝试提取JSON（可能被代码块包裹）
                json_match = re.search(r'```json\s*(\{.*?\})\s*```', result, re.DOTALL)
                if not json_match:
                    json_match = re.search(r'```\s*(\{.*?\})\s*```', result, re.DOTALL)
                if not json_match:
                    json_match = re.search(r'\{.*\}', result, re.DOTALL)

                if json_match:
                    json_str = json_match.group(1) if json_match.lastindex else json_match.group()
                    analysis_data = json.loads(json_str)

                    components = analysis_data.get("components", [])
                    interactions = analysis_data.get("interactions", [])
                    layout = analysis_data.get("layout_structure", {})

                    logger.info(f"Parsed vision result: {len(components)} components, {len(interactions)} interactions")

                    return {
                        "success": True,
                        "layout_structure": layout,
                        "components": components,
                        "interactions": interactions,
                        "operation_suggestions": analysis_data.get("operation_suggestions", []),
                        "raw_result": result
                    }
                else:
                    logger.warning(f"No JSON found in vision model response")

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON from vision model response: {e}")
                logger.debug(f"Response that failed to parse: {result}")
            except Exception as e:
                logger.error(f"Unexpected error parsing vision result: {e}")

            # 如果解析失败，返回空结果
            logger.warning("Returning empty vision result due to parsing failure")
            return {
                "success": True,
                "layout_structure": {},
                "components": [],
                "interactions": [],
                "operation_suggestions": [],
                "raw_result": result
            }

        except Exception as e:
            logger.error(f"Error in layout analysis: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return {
                "success": False,
                "error": str(e),
                "layout_structure": {},
                "components": [],
                "interactions": [],
                "operation_suggestions": []
            }
    
    def identify_components(
        self,
        image_path: str,
        platform: str = "web"
    ) -> List[Dict[str, Any]]:
        """
        识别UI组件
        
        Returns:
            组件列表
        """
        result = self.analyze_layout(image_path, platform)
        if result["success"]:
            return result.get("components", [])
        return []
    
    def get_interaction_suggestions(
        self,
        image_path: str,
        platform: str = "web"
    ) -> List[Dict[str, Any]]:
        """
        获取交互操作建议
        
        Returns:
            操作建议列表
        """
        result = self.analyze_layout(image_path, platform)
        if result["success"]:
            return result.get("operation_suggestions", [])
        return []


# 创建全局实例
qwen_vl_client = QwenVLClient()
qwen_ocr_client = QwenOCRClient()
deepseek_client = DeepSeekClient()
gemini_vision_client = VisionModelClient("gemini-2.0-flash")  # 保留用于兼容性
gpt4_vision_client = VisionModelClient("qwen-vl-plus")  # 更新为Qwen模型
