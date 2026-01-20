"""
增强的UI组件分析器
基于示例案例的最佳实践，系统地分析每个界面的UI组件、操作类型、唯一标识
"""
from typing import Dict, List, Any, Optional
from loguru import logger
import re


class ComponentAnalyzer:
    """UI组件分析器"""
    
    # 操作类型映射
    OPERATION_TYPES = {
        "button": "click",
        "link": "click",
        "menu": "click",
        "input": "input",
        "textarea": "input",
        "select": "select",
        "checkbox": "check",
        "radio": "check",
        "table": "scroll",
        "list": "scroll",
        "tab": "click",
        "dialog": "handle_dialog",
        "alert": "handle_alert"
    }
    
    # 常见组件关键词
    COMPONENT_KEYWORDS = {
        "菜单": ["菜单", "menu", "nav", "导航"],
        "按钮": ["按钮", "button", "btn", "提交", "确定", "取消"],
        "输入框": ["输入", "input", "搜索", "search", "文本框"],
        "表格": ["表格", "table", "列表", "list"],
        "弹窗": ["弹窗", "dialog", "modal", "提示"],
        "标签页": ["标签", "tab", "选项卡"]
    }
    
    def __init__(self):
        self.logger = logger
    
    async def analyze_screenshot_components(
        self,
        screenshot_path: str,
        ocr_result: Dict,
        qwen_vl_result: Dict,
        platform: str
    ) -> Dict[str, Any]:
        """
        系统地分析界面组件
        
        Args:
            screenshot_path: 截图路径
            ocr_result: OCR识别结果
            qwen_vl_result: Qwen-VL分析结果
            platform: 平台类型
        
        Returns:
            组件分析结果
        """
        components = {
            "可操作组件": {},
            "操作类型": {},
            "唯一标识": {},
            "界面结构": {},
            "数据区域": []
        }
        
        # 1. 分析可操作组件
        components["可操作组件"] = self._extract_interactive_components(
            ocr_result, qwen_vl_result
        )
        
        # 2. 确定操作类型
        components["操作类型"] = self._determine_operation_types(
            components["可操作组件"]
        )
        
        # 3. 生成唯一标识（XPath、文本、属性等）
        components["唯一标识"] = self._generate_unique_locators(
            components["可操作组件"], platform
        )
        
        # 4. 分析界面结构
        components["界面结构"] = self._analyze_page_structure(
            ocr_result, qwen_vl_result
        )
        
        # 5. 识别数据区域（表格、列表等）
        components["数据区域"] = self._identify_data_regions(
            qwen_vl_result
        )
        
        return components
    
    def _extract_interactive_components(
        self,
        ocr_result: Dict,
        qwen_vl_result: Dict
    ) -> Dict[str, List[str]]:
        """提取可操作组件"""
        components = {
            "菜单项": [],
            "按钮": [],
            "输入框": [],
            "表格": [],
            "链接": [],
            "其他": []
        }
        
        # 从OCR结果提取文本元素
        texts = ocr_result.get("texts", [])
        
        # 从Qwen-VL结果提取UI元素
        ui_elements = qwen_vl_result.get("elements", [])
        
        for element in ui_elements:
            element_type = element.get("type", "").lower()
            element_text = element.get("text", "")
            
            # 分类组件
            if any(kw in element_text for kw in ["管理", "菜单", "导航"]):
                components["菜单项"].append(element_text)
            elif any(kw in element_text for kw in ["按钮", "提交", "确定", "取消", "下载", "编辑"]):
                components["按钮"].append(element_text)
            elif "input" in element_type or "搜索" in element_text:
                components["输入框"].append(element_text)
            elif "table" in element_type or "表格" in element_text:
                components["表格"].append(element_text)
            elif "link" in element_type or element.get("clickable"):
                components["链接"].append(element_text)
            else:
                components["其他"].append(element_text)
        
        return components
    
    def _determine_operation_types(
        self,
        interactive_components: Dict[str, List[str]]
    ) -> Dict[str, str]:
        """确定每种组件的操作类型"""
        operation_types = {}
        
        for component_type, items in interactive_components.items():
            if component_type in ["菜单项", "按钮", "链接"]:
                operation_types[component_type] = "click"
            elif component_type == "输入框":
                operation_types[component_type] = "input"
            elif component_type == "表格":
                operation_types[component_type] = "scroll"
            else:
                operation_types[component_type] = "interact"
        
        return operation_types
    
    def _generate_unique_locators(
        self,
        interactive_components: Dict[str, List[str]],
        platform: str
    ) -> Dict[str, str]:
        """生成唯一定位器"""
        locators = {}
        
        for component_type, items in interactive_components.items():
            for item in items:
                if not item:
                    continue
                
                # 生成多种定位策略
                if platform == "web":
                    # Web平台：XPath、CSS、文本
                    locators[item] = {
                        "xpath": f"//span[text()='{item}']",
                        "xpath_contains": f"//span[contains(text(),'{item}')]",
                        "css": f"span:has-text('{item}')",
                        "text": item,
                        "midscene": f"点击{item}"  # Midscene AI定位
                    }
                else:
                    # Android/iOS：resource-id、text、accessibility-id
                    locators[item] = {
                        "text": item,
                        "contains_text": item,
                        "accessibility_id": self._to_accessibility_id(item),
                        "midscene": f"点击{item}"
                    }
        
        return locators
    
    def _analyze_page_structure(
        self,
        ocr_result: Dict,
        qwen_vl_result: Dict
    ) -> Dict[str, Any]:
        """分析页面结构"""
        structure = {
            "顶部菜单": [],
            "侧边菜单": [],
            "主内容区": [],
            "底部区域": []
        }
        
        # 基于位置信息分析结构
        elements = qwen_vl_result.get("elements", [])
        
        for element in elements:
            position = element.get("position", {})
            y_pos = position.get("y", 0)
            x_pos = position.get("x", 0)
            
            # 简单的区域划分逻辑
            if y_pos < 0.15:  # 顶部15%
                structure["顶部菜单"].append(element.get("text"))
            elif x_pos < 0.2:  # 左侧20%
                structure["侧边菜单"].append(element.get("text"))
            elif y_pos > 0.85:  # 底部15%
                structure["底部区域"].append(element.get("text"))
            else:
                structure["主内容区"].append(element.get("text"))
        
        return structure
    
    def _identify_data_regions(
        self,
        qwen_vl_result: Dict
    ) -> List[Dict[str, Any]]:
        """识别数据区域（表格、列表等）"""
        data_regions = []
        
        elements = qwen_vl_result.get("elements", [])
        
        for element in elements:
            element_type = element.get("type", "").lower()
            
            if "table" in element_type:
                data_regions.append({
                    "type": "table",
                    "columns": element.get("columns", []),
                    "has_pagination": element.get("has_pagination", False),
                    "scrollable": True
                })
            elif "list" in element_type:
                data_regions.append({
                    "type": "list",
                    "items_count": element.get("items_count", 0),
                    "scrollable": True
                })
        
        return data_regions
    
    def _to_accessibility_id(self, text: str) -> str:
        """将文本转换为accessibility ID格式"""
        # 移除特殊字符，转换为小写，用下划线连接
        return re.sub(r'[^\w\s]', '', text).lower().replace(' ', '_')
    
    def generate_component_summary(
        self,
        components: Dict[str, Any]
    ) -> str:
        """生成组件分析摘要（用于提示词）"""
        summary_lines = []
        
        # 可操作组件
        summary_lines.append("**可操作组件**:")
        for comp_type, items in components.get("可操作组件", {}).items():
            if items:
                summary_lines.append(f"- {comp_type}: {', '.join(items[:5])}")  # 只取前5个
        
        # 操作类型
        summary_lines.append("\n**操作类型**:")
        for comp_type, op_type in components.get("操作类型", {}).items():
            summary_lines.append(f"- {comp_type}: {op_type}")
        
        # 数据区域
        data_regions = components.get("数据区域", [])
        if data_regions:
            summary_lines.append("\n**数据区域**:")
            for region in data_regions:
                summary_lines.append(f"- {region['type']}: 可滚动={region.get('scrollable', False)}")
        
        return "\n".join(summary_lines)

