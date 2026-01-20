"""
页面跳转关系映射器
分析和生成页面之间的导航关系
"""
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum


class NavigationType(Enum):
    """导航类型"""
    MENU_CLICK = "menu_click"          # 菜单点击
    BUTTON_CLICK = "button_click"      # 按钮点击
    LINK_CLICK = "link_click"          # 链接点击
    FORM_SUBMIT = "form_submit"        # 表单提交
    DRILL_DOWN = "drill_down"          # 向下钻取
    BACK = "back"                      # 返回
    TAB_SWITCH = "tab_switch"          # 标签页切换
    POPUP = "popup"                    # 弹窗
    REDIRECT = "redirect"              # 重定向


@dataclass
class PageTransition:
    """页面跳转"""
    from_page: str
    to_page: str
    navigation_type: NavigationType
    trigger_element: str
    trigger_action: str
    expected_result: str
    verification_points: List[str]


class PageNavigationMapper:
    """页面导航关系映射器"""
    
    def __init__(self):
        self.transitions = []
        self.page_hierarchy = {}
    
    def analyze_navigation_flow(
        self,
        screenshots: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分析截图序列的导航流程
        
        Args:
            screenshots: 截图列表（按顺序）
        
        Returns:
            导航流程分析结果
        """
        transitions = []
        
        for i in range(len(screenshots) - 1):
            current = screenshots[i]
            next_page = screenshots[i + 1]
            
            transition = self._analyze_single_transition(current, next_page)
            transitions.append(transition)
        
        # 构建导航树
        nav_tree = self._build_navigation_tree(transitions)
        
        # 生成导航代码
        nav_code = self._generate_navigation_code(transitions)
        
        return {
            "transitions": transitions,
            "navigation_tree": nav_tree,
            "navigation_code": nav_code,
            "total_pages": len(screenshots),
            "total_transitions": len(transitions)
        }
    
    def _analyze_single_transition(
        self,
        from_screenshot: Dict,
        to_screenshot: Dict
    ) -> PageTransition:
        """分析单个页面跳转"""
        from_page = from_screenshot.get('page_title', 'Unknown')
        to_page = to_screenshot.get('page_title', 'Unknown')
        
        # 推断导航类型
        nav_type = self._infer_navigation_type(from_screenshot, to_screenshot)
        
        # 推断触发元素
        trigger_element = self._infer_trigger_element(from_screenshot, to_screenshot, nav_type)
        
        # 生成触发动作
        trigger_action = self._generate_trigger_action(trigger_element, nav_type)
        
        # 生成预期结果
        expected_result = f"成功导航到{to_page}"
        
        # 生成验证点
        verification_points = self._generate_verification_points(to_screenshot)
        
        return PageTransition(
            from_page=from_page,
            to_page=to_page,
            navigation_type=nav_type,
            trigger_element=trigger_element,
            trigger_action=trigger_action,
            expected_result=expected_result,
            verification_points=verification_points
        )
    
    def _infer_navigation_type(
        self,
        from_screenshot: Dict,
        to_screenshot: Dict
    ) -> NavigationType:
        """推断导航类型"""
        from_url = from_screenshot.get('page_url', '')
        to_url = to_screenshot.get('page_url', '')
        
        # 基于URL判断
        if from_url and to_url:
            if '/login' in from_url and '/dashboard' in to_url:
                return NavigationType.FORM_SUBMIT
            elif to_url.startswith(from_url):
                return NavigationType.DRILL_DOWN
            elif from_url.startswith(to_url):
                return NavigationType.BACK
        
        # 基于页面标题判断
        from_title = from_screenshot.get('page_title', '')
        to_title = to_screenshot.get('page_title', '')
        
        if '管理' in from_title and '列表' in to_title:
            return NavigationType.MENU_CLICK
        elif '列表' in from_title and '详情' in to_title:
            return NavigationType.DRILL_DOWN
        elif '编辑' in to_title or '新增' in to_title:
            return NavigationType.BUTTON_CLICK
        
        # 默认为菜单点击
        return NavigationType.MENU_CLICK
    
    def _infer_trigger_element(
        self,
        from_screenshot: Dict,
        to_screenshot: Dict,
        nav_type: NavigationType
    ) -> str:
        """推断触发元素"""
        to_title = to_screenshot.get('page_title', '')
        
        # 从OCR结果或UI元素中查找可能的触发元素
        components = from_screenshot.get('components', {})
        interactive_components = components.get('可操作组件', {})
        
        # 查找与目标页面标题相关的元素
        for comp_type, items in interactive_components.items():
            for item in items:
                if to_title in item or item in to_title:
                    return item
        
        # 如果找不到，使用页面标题
        return to_title
    
    def _generate_trigger_action(
        self,
        trigger_element: str,
        nav_type: NavigationType
    ) -> str:
        """生成触发动作描述"""
        action_map = {
            NavigationType.MENU_CLICK: f"点击菜单项'{trigger_element}'",
            NavigationType.BUTTON_CLICK: f"点击按钮'{trigger_element}'",
            NavigationType.LINK_CLICK: f"点击链接'{trigger_element}'",
            NavigationType.FORM_SUBMIT: f"提交表单",
            NavigationType.DRILL_DOWN: f"点击'{trigger_element}'查看详情",
            NavigationType.BACK: "点击返回按钮",
            NavigationType.TAB_SWITCH: f"切换到标签页'{trigger_element}'",
            NavigationType.POPUP: f"打开弹窗'{trigger_element}'",
            NavigationType.REDIRECT: "自动重定向"
        }
        
        return action_map.get(nav_type, f"操作'{trigger_element}'")
    
    def _generate_verification_points(
        self,
        screenshot: Dict
    ) -> List[str]:
        """生成验证点"""
        verification_points = []
        
        page_title = screenshot.get('page_title', '')
        if page_title:
            verification_points.append(f"页面标题包含'{page_title}'")
        
        page_url = screenshot.get('page_url', '')
        if page_url:
            verification_points.append(f"URL包含'{page_url}'")
        
        # 从组件中提取关键元素作为验证点
        components = screenshot.get('components', {})
        interactive_components = components.get('可操作组件', {})
        
        # 表格验证
        if '表格' in interactive_components:
            verification_points.append("表格数据正确显示")
        
        # 按钮验证
        if '按钮' in interactive_components:
            buttons = interactive_components['按钮'][:3]  # 取前3个
            for button in buttons:
                verification_points.append(f"'{button}'按钮可见")
        
        return verification_points
    
    def _build_navigation_tree(
        self,
        transitions: List[PageTransition]
    ) -> str:
        """构建导航树"""
        lines = ["导航流程:"]
        
        for i, transition in enumerate(transitions):
            indent = "  " * i
            arrow = "└──" if i == len(transitions) - 1 else "├──"
            
            lines.append(
                f"{indent}{arrow} {transition.from_page} "
                f"--[{transition.trigger_action}]--> {transition.to_page}"
            )
        
        return "\n".join(lines)
    
    def _generate_navigation_code(
        self,
        transitions: List[PageTransition]
    ) -> str:
        """生成导航代码"""
        code_lines = []
        
        for i, transition in enumerate(transitions, 1):
            code_lines.append(f"# 步骤{i}: {transition.trigger_action}")
            code_lines.append(f"await page_obj.{self._to_method_name(transition.trigger_action)}()")
            code_lines.append(f"await page_obj.smart_wait('{transition.to_page}页面加载完成')")
            
            # 添加验证
            for verification in transition.verification_points[:2]:  # 只取前2个验证点
                code_lines.append(f"await page_obj.smart_assert('{verification}')")
            
            code_lines.append("")
        
        return "\n".join(code_lines)
    
    def _to_method_name(self, action: str) -> str:
        """将动作描述转换为方法名"""
        # 移除特殊字符，转换为snake_case
        import re
        
        # 提取关键词
        if "点击" in action:
            element = action.replace("点击", "").replace("菜单项", "").replace("按钮", "").replace("'", "").strip()
            return f"click_{self._to_snake_case(element)}"
        elif "提交" in action:
            return "submit_form"
        elif "返回" in action:
            return "go_back"
        else:
            return f"perform_{self._to_snake_case(action)}"
    
    def _to_snake_case(self, text: str) -> str:
        """转换为snake_case"""
        import re
        # 移除特殊字符
        text = re.sub(r'[^\w\s]', '', text)
        # 转换为小写并用下划线连接
        return text.lower().replace(' ', '_').replace('（', '_').replace('）', '')

