"""
截图识别服务
使用 Midscene + Qwen-VL-Plus 实现截图识别、元素识别和UI组件操作
"""
from typing import Dict, Any, Optional, List
from pathlib import Path
from loguru import logger

from app.services.midscene_service import midscene_service
from app.utils.ai_models import qwen_vl_client
from app.core.config import settings


class ScreenshotRecognitionService:
    """截图识别服务"""
    
    def __init__(self):
        self.midscene_service = midscene_service
        self.qwen_vl_client = qwen_vl_client
    
    async def recognize_screenshot(
        self,
        screenshot_path: str,
        recognition_type: str = "full"
    ) -> Dict[str, Any]:
        """
        识别截图内容
        
        Args:
            screenshot_path: 截图路径
            recognition_type: 识别类型 (full, elements, text, ui_components)
            
        Returns:
            识别结果
        """
        try:
            if recognition_type == "full":
                # 完整识别：文本、元素、UI组件
                return await self._full_recognition(screenshot_path)
            elif recognition_type == "elements":
                # 仅识别元素
                return await self._recognize_elements(screenshot_path)
            elif recognition_type == "text":
                # 仅识别文本
                return await self._recognize_text(screenshot_path)
            elif recognition_type == "ui_components":
                # 仅识别UI组件
                return await self._recognize_ui_components(screenshot_path)
            else:
                return {
                    "success": False,
                    "error": f"Unknown recognition type: {recognition_type}"
                }
        
        except Exception as e:
            logger.error(f"Error recognizing screenshot: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _full_recognition(self, screenshot_path: str) -> Dict[str, Any]:
        """完整识别"""
        prompt = """请详细分析这张截图，识别以下内容：
1. 页面中的所有文本内容
2. 所有可交互的UI元素（按钮、输入框、链接等）及其位置
3. UI组件的类型和属性
4. 页面的整体布局结构

请以JSON格式返回结果，包含：
- text: 文本内容列表
- elements: 元素列表（包含type, text, position, attributes）
- ui_components: UI组件列表
- layout: 布局信息
"""
        
        try:
            # 使用Qwen-VL进行识别
            response = self.qwen_vl_client.analyze_image(
                image_path=screenshot_path,
                prompt=prompt
            )
            
            return {
                "success": True,
                "recognition_result": response,
                "recognition_type": "full"
            }
        
        except Exception as e:
            logger.error(f"Error in full recognition: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _recognize_elements(self, screenshot_path: str) -> Dict[str, Any]:
        """识别元素"""
        prompt = """请识别这张截图中的所有可交互元素，包括：
- 按钮（button）
- 输入框（input）
- 链接（link）
- 选择框（select）
- 复选框（checkbox）
- 单选框（radio）

对于每个元素，请提供：
- 元素类型
- 元素文本或标签
- 元素位置（坐标）
- 元素属性（如是否可点击、是否可见等）

请以JSON格式返回。"""
        
        try:
            response = self.qwen_vl_client.analyze_image(
                image_path=screenshot_path,
                prompt=prompt
            )
            
            return {
                "success": True,
                "elements": response,
                "recognition_type": "elements"
            }
        
        except Exception as e:
            logger.error(f"Error recognizing elements: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _recognize_text(self, screenshot_path: str) -> Dict[str, Any]:
        """识别文本（OCR）"""
        prompt = """请提取这张截图中的所有文本内容，包括：
- 标题
- 正文
- 按钮文字
- 标签文字
- 任何可见的文本

请以列表形式返回所有文本，并标注每个文本的位置。"""
        
        try:
            response = self.qwen_vl_client.analyze_image(
                image_path=screenshot_path,
                prompt=prompt
            )
            
            return {
                "success": True,
                "text": response,
                "recognition_type": "text"
            }
        
        except Exception as e:
            logger.error(f"Error recognizing text: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _recognize_ui_components(self, screenshot_path: str) -> Dict[str, Any]:
        """识别UI组件"""
        prompt = """请识别这张截图中的UI组件，包括：
- 导航栏（navigation bar）
- 工具栏（toolbar）
- 侧边栏（sidebar）
- 卡片（card）
- 列表（list）
- 表格（table）
- 表单（form）
- 对话框（dialog）
- 菜单（menu）

对于每个组件，请提供：
- 组件类型
- 组件位置
- 组件包含的元素
- 组件的功能描述

请以JSON格式返回。"""
        
        try:
            response = self.qwen_vl_client.analyze_image(
                image_path=screenshot_path,
                prompt=prompt
            )
            
            return {
                "success": True,
                "ui_components": response,
                "recognition_type": "ui_components"
            }
        
        except Exception as e:
            logger.error(f"Error recognizing UI components: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def locate_element_in_screenshot(
        self,
        screenshot_path: str,
        element_description: str
    ) -> Dict[str, Any]:
        """
        在截图中定位元素
        
        Args:
            screenshot_path: 截图路径
            element_description: 元素描述（自然语言）
            
        Returns:
            定位结果
        """
        try:
            prompt = f"""请在截图中定位以下元素：{element_description}

请返回：
- 元素是否找到
- 元素的位置坐标（x, y, width, height）
- 元素的类型和属性
- 元素的文本内容

请以JSON格式返回。"""
            
            response = self.qwen_vl_client.analyze_image(
                image_path=screenshot_path,
                prompt=prompt
            )
            
            return {
                "success": True,
                "element_location": response,
                "element_description": element_description
            }
        
        except Exception as e:
            logger.error(f"Error locating element: {e}")
            return {
                "success": False,
                "error": str(e)
            }


# 创建全局实例
screenshot_recognition_service = ScreenshotRecognitionService()

