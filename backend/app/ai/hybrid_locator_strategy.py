"""
混合定位策略生成器
结合Midscene AI定位和传统定位方式（XPath、CSS、Text等）
"""
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum


class LocatorType(Enum):
    """定位器类型"""
    XPATH = "xpath"
    CSS = "css"
    TEXT = "text"
    ROLE = "role"
    TEST_ID = "test_id"
    MIDSCENE_AI = "midscene_ai"
    PLAYWRIGHT_LOCATOR = "playwright_locator"


@dataclass
class HybridLocator:
    """混合定位器"""
    element_name: str
    primary_strategy: LocatorType
    primary_value: str
    fallback_strategies: List[Dict[str, str]]
    midscene_description: str
    confidence_score: float = 0.0


class HybridLocatorGenerator:
    """混合定位策略生成器"""
    
    def __init__(self):
        self.locators = []
    
    def generate_locators_for_element(
        self,
        element_name: str,
        element_text: str,
        element_type: str,
        element_attributes: Dict[str, Any] = None,
        platform: str = "web"
    ) -> HybridLocator:
        """
        为单个元素生成混合定位策略
        
        Args:
            element_name: 元素名称（如"登录按钮"）
            element_text: 元素文本内容
            element_type: 元素类型（button、input、link等）
            element_attributes: 元素属性
            platform: 平台类型
        
        Returns:
            混合定位器对象
        """
        element_attributes = element_attributes or {}
        
        # 1. 生成传统定位策略
        traditional_strategies = self._generate_traditional_locators(
            element_text, element_type, element_attributes, platform
        )
        
        # 2. 生成Midscene AI描述
        midscene_desc = self._generate_midscene_description(
            element_name, element_text, element_type
        )
        
        # 3. 选择主定位策略（优先级：test-id > text > xpath > css）
        primary_strategy, primary_value = self._select_primary_strategy(
            traditional_strategies
        )
        
        # 4. 其他策略作为fallback
        fallback_strategies = [
            {"type": strategy["type"], "value": strategy["value"]}
            for strategy in traditional_strategies
            if strategy["type"] != primary_strategy.value
        ]
        
        # 5. 添加Midscene作为最后的fallback
        fallback_strategies.append({
            "type": LocatorType.MIDSCENE_AI.value,
            "value": midscene_desc
        })
        
        return HybridLocator(
            element_name=element_name,
            primary_strategy=primary_strategy,
            primary_value=primary_value,
            fallback_strategies=fallback_strategies,
            midscene_description=midscene_desc,
            confidence_score=self._calculate_confidence(traditional_strategies)
        )
    
    def _generate_traditional_locators(
        self,
        text: str,
        element_type: str,
        attributes: Dict,
        platform: str
    ) -> List[Dict[str, str]]:
        """生成传统定位策略"""
        strategies = []
        
        if platform == "web":
            # Test ID（最优先）
            if attributes.get("data-testid"):
                strategies.append({
                    "type": LocatorType.TEST_ID.value,
                    "value": attributes["data-testid"],
                    "priority": 1
                })
            
            # Text定位（高优先级）
            if text:
                strategies.append({
                    "type": LocatorType.TEXT.value,
                    "value": text,
                    "priority": 2
                })
                
                # XPath text定位
                strategies.append({
                    "type": LocatorType.XPATH.value,
                    "value": f"//{element_type}[text()='{text}']",
                    "priority": 3
                })
                
                # XPath contains定位
                strategies.append({
                    "type": LocatorType.XPATH.value,
                    "value": f"//{element_type}[contains(text(),'{text}')]",
                    "priority": 4
                })
            
            # CSS定位
            if attributes.get("class"):
                css_class = attributes["class"].replace(" ", ".")
                strategies.append({
                    "type": LocatorType.CSS.value,
                    "value": f"{element_type}.{css_class}",
                    "priority": 5
                })
            
            # Role定位（Playwright推荐）
            role_map = {
                "button": "button",
                "a": "link",
                "input": "textbox",
                "select": "combobox"
            }
            if element_type in role_map:
                strategies.append({
                    "type": LocatorType.ROLE.value,
                    "value": f"role={role_map[element_type]}",
                    "priority": 2
                })
        
        else:  # Android/iOS
            # Resource ID
            if attributes.get("resource-id"):
                strategies.append({
                    "type": "resource_id",
                    "value": attributes["resource-id"],
                    "priority": 1
                })
            
            # Text定位
            if text:
                strategies.append({
                    "type": "text",
                    "value": text,
                    "priority": 2
                })
            
            # Accessibility ID
            if attributes.get("accessibility-id"):
                strategies.append({
                    "type": "accessibility_id",
                    "value": attributes["accessibility-id"],
                    "priority": 1
                })
        
        # 按优先级排序
        strategies.sort(key=lambda x: x.get("priority", 999))
        
        return strategies
    
    def _generate_midscene_description(
        self,
        element_name: str,
        text: str,
        element_type: str
    ) -> str:
        """生成Midscene AI描述"""
        action_map = {
            "button": "点击",
            "input": "在...中输入",
            "link": "点击",
            "select": "选择",
            "checkbox": "勾选",
            "radio": "选择"
        }
        
        action = action_map.get(element_type, "操作")
        
        if text:
            return f"{action}'{text}'"
        else:
            return f"{action}{element_name}"
    
    def _select_primary_strategy(
        self,
        strategies: List[Dict[str, str]]
    ) -> tuple:
        """选择主定位策略"""
        if not strategies:
            return LocatorType.MIDSCENE_AI, "AI定位"
        
        # 选择优先级最高的策略
        primary = strategies[0]
        strategy_type = LocatorType(primary["type"])
        
        return strategy_type, primary["value"]
    
    def _calculate_confidence(self, strategies: List[Dict]) -> float:
        """计算定位器置信度"""
        if not strategies:
            return 0.5  # 只有Midscene时置信度为0.5
        
        # 有test-id: 0.95
        if any(s["type"] == LocatorType.TEST_ID.value for s in strategies):
            return 0.95
        
        # 有text: 0.85
        if any(s["type"] == LocatorType.TEXT.value for s in strategies):
            return 0.85
        
        # 有role: 0.80
        if any(s["type"] == LocatorType.ROLE.value for s in strategies):
            return 0.80
        
        # 只有xpath/css: 0.70
        return 0.70

