"""
组件分析工具函数
"""
from typing import Dict, List, Any
from collections import defaultdict


def merge_components(components_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    合并多个截图的组件分析结果
    
    Args:
        components_list: 组件分析结果列表
    
    Returns:
        合并后的组件信息
    """
    merged = {
        "可操作组件": defaultdict(list),
        "操作类型": {},
        "唯一标识": {},
        "界面结构": defaultdict(list),
        "数据区域": []
    }
    
    for components in components_list:
        if not components:
            continue
        
        # 合并可操作组件
        for comp_type, items in components.get("可操作组件", {}).items():
            for item in items:
                if item not in merged["可操作组件"][comp_type]:
                    merged["可操作组件"][comp_type].append(item)
        
        # 合并操作类型
        merged["操作类型"].update(components.get("操作类型", {}))
        
        # 合并唯一标识
        merged["唯一标识"].update(components.get("唯一标识", {}))
        
        # 合并界面结构
        for struct_type, items in components.get("界面结构", {}).items():
            for item in items:
                if item and item not in merged["界面结构"][struct_type]:
                    merged["界面结构"][struct_type].append(item)
        
        # 合并数据区域
        for region in components.get("数据区域", []):
            if region not in merged["数据区域"]:
                merged["数据区域"].append(region)
    
    # 转换defaultdict为普通dict
    merged["可操作组件"] = dict(merged["可操作组件"])
    merged["界面结构"] = dict(merged["界面结构"])
    
    return merged


def extract_key_components(components: Dict[str, Any], max_items: int = 10) -> Dict[str, Any]:
    """
    提取关键组件（用于精简提示词）
    
    Args:
        components: 组件分析结果
        max_items: 每种类型最多保留的项数
    
    Returns:
        精简后的组件信息
    """
    key_components = {
        "可操作组件": {},
        "操作类型": components.get("操作类型", {}),
        "唯一标识": {},
        "数据区域": components.get("数据区域", [])[:3]  # 最多3个数据区域
    }
    
    # 提取关键可操作组件
    for comp_type, items in components.get("可操作组件", {}).items():
        key_components["可操作组件"][comp_type] = items[:max_items]
    
    # 提取关键唯一标识
    all_locators = components.get("唯一标识", {})
    count = 0
    for name, locator in all_locators.items():
        if count >= max_items:
            break
        key_components["唯一标识"][name] = locator
        count += 1
    
    return key_components


def build_navigation_tree(scenarios: List[Dict[str, Any]]) -> str:
    """
    构建导航树结构
    
    Args:
        scenarios: 场景列表
    
    Returns:
        导航树字符串
    """
    lines = ["导航结构:"]
    
    for scenario in scenarios:
        scenario_name = scenario.get('scenario_name', 'Unknown')
        screenshots = scenario.get('screenshots', [])
        
        lines.append(f"\n{scenario_name}")
        
        for i, screenshot in enumerate(screenshots):
            page_title = screenshot.get('page_title', 'Page')
            indent = "    " if i < len(screenshots) - 1 else "    "
            prefix = "├──" if i < len(screenshots) - 1 else "└──"
            lines.append(f"{indent}{prefix} {page_title}")
    
    return "\n".join(lines)


def analyze_page_transitions(scenarios: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    分析页面跳转关系
    
    Args:
        scenarios: 场景列表
    
    Returns:
        页面跳转关系列表
    """
    transitions = []
    
    for scenario in scenarios:
        screenshots = scenario.get('screenshots', [])
        
        for i in range(len(screenshots) - 1):
            current_page = screenshots[i].get('page_title', 'Page')
            next_page = screenshots[i + 1].get('page_title', 'Page')
            
            # 分析跳转类型
            transition_type = _infer_transition_type(screenshots[i], screenshots[i + 1])
            
            transitions.append({
                'from': current_page,
                'to': next_page,
                'type': transition_type,
                'scenario': scenario.get('scenario_name', 'Unknown')
            })
    
    return transitions


def _infer_transition_type(from_screenshot: Dict, to_screenshot: Dict) -> str:
    """
    推断页面跳转类型
    
    Args:
        from_screenshot: 源页面截图
        to_screenshot: 目标页面截图
    
    Returns:
        跳转类型
    """
    from_url = from_screenshot.get('page_url', '')
    to_url = to_screenshot.get('page_url', '')
    
    # 基于URL判断
    if from_url and to_url:
        if from_url == to_url:
            return 'same_page'  # 同一页面
        elif to_url.startswith(from_url):
            return 'drill_down'  # 向下钻取
        elif from_url.startswith(to_url):
            return 'back'  # 返回
        else:
            return 'navigate'  # 导航
    
    # 基于相似度判断
    similarity = from_screenshot.get('similarity_score', 0)
    if similarity > 0.8:
        return 'same_page'
    elif similarity > 0.5:
        return 'partial_update'  # 部分更新
    else:
        return 'navigate'

