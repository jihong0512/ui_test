"""
多模态特征提取器
整合OCR、布局分析、组件识别等多种特征
"""
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger
import numpy as np

from app.utils.ai_models import qwen_vl_client
from app.ai.cost_controller import cost_controller


class MultiModalFeatureExtractor:
    """多模态特征提取器"""
    
    def __init__(self):
        """初始化提取器"""
        self.cost_controller = cost_controller
    
    async def extract_ui_features(
        self,
        screenshot_path: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        多模态UI特征提取
        
        Args:
            screenshot_path: 截图路径
            platform: 平台类型
            
        Returns:
            特征字典
        """
        logger.info(f"Extracting UI features from: {screenshot_path}")
        
        features = {
            'platform': platform,
            'screenshot_path': screenshot_path,
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            # 并行执行不同分析任务
            tasks = [
                self._extract_text_features(screenshot_path),
                self._extract_layout_features(screenshot_path),
                self._extract_component_features(screenshot_path, platform),
                self._extract_business_context(screenshot_path)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 合并特征结果
            features.update({
                'text_elements': results[0] if not isinstance(results[0], Exception) else {},
                'layout_structure': results[1] if not isinstance(results[1], Exception) else {},
                'ui_components': results[2] if not isinstance(results[2], Exception) else {},
                'business_context': results[3] if not isinstance(results[3], Exception) else {}
            })
            
            logger.info(f"Successfully extracted features from {screenshot_path}")
            
        except Exception as e:
            logger.error(f"Error extracting UI features: {e}")
        
        return features
    
    async def _extract_text_features(
        self,
        screenshot_path: str
    ) -> Dict[str, Any]:
        """
        提取文本特征（使用OCR）
        
        Args:
            screenshot_path: 截图路径
            
        Returns:
            文本特征
        """
        try:
            # 这里可以集成PaddleOCR
            # 暂时使用Qwen-VL提取文本
            elements = qwen_vl_client.extract_elements(screenshot_path)
            
            text_elements = []
            for elem in elements:
                if elem.get('text'):
                    text_elements.append({
                        'text': elem['text'],
                        'bbox': elem.get('bbox', {}),
                        'confidence': elem.get('confidence', 1.0),
                        'type': self._classify_text_type(elem['text'])
                    })
            
            # 文本布局分析
            layout_analysis = self._analyze_text_layout(text_elements)
            
            return {
                'elements': text_elements,
                'layout': layout_analysis,
                'total_count': len(text_elements)
            }
            
        except Exception as e:
            logger.error(f"Error extracting text features: {e}")
            return {'elements': [], 'layout': {}, 'total_count': 0}
    
    async def _extract_layout_features(
        self,
        screenshot_path: str
    ) -> Dict[str, Any]:
        """
        提取布局特征
        
        Args:
            screenshot_path: 截图路径
            
        Returns:
            布局特征
        """
        try:
            # 使用Qwen-VL分析布局
            elements = qwen_vl_client.extract_elements(screenshot_path)
            
            # 分析布局网格
            grid_analysis = self._analyze_layout_grid(elements)
            
            # 分析视觉层次
            hierarchy = self._analyze_visual_hierarchy(elements)
            
            return {
                'regions': self._identify_regions(elements),
                'grid_structure': grid_analysis,
                'visual_hierarchy': hierarchy,
                'element_count': len(elements)
            }
            
        except Exception as e:
            logger.error(f"Error extracting layout features: {e}")
            return {'regions': [], 'grid_structure': {}, 'visual_hierarchy': {}}
    
    async def _extract_component_features(
        self,
        screenshot_path: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        提取UI组件特征
        
        Args:
            screenshot_path: 截图路径
            platform: 平台类型
            
        Returns:
            组件特征
        """
        try:
            # 基础组件识别
            base_components = qwen_vl_client.extract_elements(screenshot_path)
            
            # 复杂组件深度分析（成本控制）
            complex_components = []
            if self._needs_deep_analysis(base_components):
                if await self.cost_controller.can_use_qwen_vl():
                    complex_components = await self._analyze_complex_components(
                        screenshot_path, base_components
                    )
                    await self.cost_controller.record_qwen_vl_usage()
            
            # 组件操作类型推断
            all_components = base_components + complex_components
            components_with_actions = []
            
            for component in all_components:
                action_types = self._infer_component_actions(component, platform)
                component['possible_actions'] = action_types
                components_with_actions.append(
                    self._enrich_component_metadata(component, platform)
                )
            
            return {
                'components': components_with_actions,
                'interactive_elements': [
                    c for c in components_with_actions
                    if c.get('interactive', False)
                ],
                'component_clusters': self._cluster_components(components_with_actions)
            }
            
        except Exception as e:
            logger.error(f"Error extracting component features: {e}")
            return {'components': [], 'interactive_elements': [], 'component_clusters': []}
    
    async def _extract_business_context(
        self,
        screenshot_path: str
    ) -> Dict[str, Any]:
        """
        提取业务上下文
        
        Args:
            screenshot_path: 截图路径
            
        Returns:
            业务上下文
        """
        try:
            elements = qwen_vl_client.extract_elements(screenshot_path)
            
            # 识别业务场景
            scenario = self._identify_business_scenario(elements)
            
            # 识别业务流程
            flow = self._identify_business_flow(elements)
            
            return {
                'scenario': scenario,
                'flow': flow,
                'page_type': self._identify_page_type(elements)
            }
            
        except Exception as e:
            logger.error(f"Error extracting business context: {e}")
            return {'scenario': 'unknown', 'flow': [], 'page_type': 'unknown'}
    
    def _classify_text_type(self, text: str) -> str:
        """分类文本类型"""
        text_lower = text.lower()
        
        if any(keyword in text_lower for keyword in ['button', '按钮', 'submit', '提交']):
            return 'button_text'
        elif any(keyword in text_lower for keyword in ['label', '标签', 'title', '标题']):
            return 'label'
        elif any(keyword in text_lower for keyword in ['error', '错误', 'warning', '警告']):
            return 'error_message'
        elif any(keyword in text_lower for keyword in ['success', '成功', 'complete', '完成']):
            return 'success_message'
        else:
            return 'general_text'
    
    def _analyze_text_layout(
        self,
        text_elements: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """分析文本布局"""
        if not text_elements:
            return {}
        
        # 计算文本分布
        y_positions = [elem.get('bbox', {}).get('y', 0) for elem in text_elements]
        
        return {
            'text_density': len(text_elements),
            'vertical_distribution': {
                'min': min(y_positions) if y_positions else 0,
                'max': max(y_positions) if y_positions else 0,
                'mean': np.mean(y_positions) if y_positions else 0
            }
        }
    
    def _analyze_layout_grid(
        self,
        elements: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """分析布局网格"""
        if not elements:
            return {}
        
        # 简单的网格分析
        x_positions = [elem.get('bbox', {}).get('x', 0) for elem in elements]
        y_positions = [elem.get('bbox', {}).get('y', 0) for elem in elements]
        
        return {
            'columns': len(set(x_positions)),
            'rows': len(set(y_positions)),
            'alignment': 'grid' if len(set(x_positions)) > 1 else 'single_column'
        }
    
    def _analyze_visual_hierarchy(
        self,
        elements: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """分析视觉层次"""
        # 基于元素大小和位置分析层次
        hierarchy_levels = []
        
        for elem in elements:
            bbox = elem.get('bbox', {})
            area = bbox.get('width', 0) * bbox.get('height', 0)
            
            if area > 10000:
                level = 'primary'
            elif area > 5000:
                level = 'secondary'
            else:
                level = 'tertiary'
            
            hierarchy_levels.append(level)
        
        return {
            'levels': list(set(hierarchy_levels)),
            'primary_count': hierarchy_levels.count('primary'),
            'secondary_count': hierarchy_levels.count('secondary'),
            'tertiary_count': hierarchy_levels.count('tertiary')
        }
    
    def _identify_regions(
        self,
        elements: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """识别页面区域"""
        # 简单的区域识别
        regions = []
        
        # 按Y坐标分组
        y_groups = {}
        for elem in elements:
            y = elem.get('bbox', {}).get('y', 0)
            y_group = y // 100  # 每100像素一组
            
            if y_group not in y_groups:
                y_groups[y_group] = []
            y_groups[y_group].append(elem)
        
        # 创建区域
        for y_group, group_elements in y_groups.items():
            regions.append({
                'y_position': y_group * 100,
                'element_count': len(group_elements),
                'types': list(set(elem.get('type') for elem in group_elements))
            })
        
        return regions
    
    def _needs_deep_analysis(
        self,
        components: List[Dict[str, Any]]
    ) -> bool:
        """判断是否需要深度分析"""
        # 复杂组件类型
        complex_types = ['dropdown', 'slider', 'date_picker', 'file_upload', 'chart']
        
        return any(
            comp.get('type') in complex_types
            for comp in components
        )
    
    async def _analyze_complex_components(
        self,
        screenshot_path: str,
        base_components: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """分析复杂组件"""
        # 使用Qwen-VL进行深度分析
        # 这里简化处理
        return []
    
    def _infer_component_actions(
        self,
        component: Dict[str, Any],
        platform: str
    ) -> List[str]:
        """推断组件可能的操作（增强版：支持更多操作类型）"""
        component_type = component.get('type', '').lower()
        actions = []
        
        # 基于组件类型的操作映射（增强版）
        action_mapping = {
            'button': ['click', 'tap', 'longclick', 'long_press'],
            'input': ['click', 'input', 'input_text', 'clear', 'fill'],
            'text_field': ['click', 'input', 'input_text', 'clear', 'fill'],
            'checkbox': ['click', 'tap', 'longclick'],
            'radio': ['click', 'tap'],
            'slider': ['slide', 'drag', 'swipe_left', 'swipe_right'],
            'dropdown': ['click', 'select_option', 'tap'],
            'list': ['scroll', 'scroll_up', 'scroll_down', 'swipe', 'swipe_up', 'swipe_down', 'swipe_left', 'swipe_right'],
            'image': ['click', 'tap', 'longclick', 'pinch_zoom', 'zoom_in', 'zoom_out', 'drag'],
            'map': ['drag', 'pinch_zoom', 'zoom_in', 'zoom_out', 'swipe'],
            'video': ['click', 'tap', 'play', 'pause'],
            'card': ['click', 'tap', 'swipe_left', 'swipe_right'],
            'tab': ['click', 'tap', 'swipe_left', 'swipe_right'],
        }
        
        if component_type in action_mapping:
            actions.extend(action_mapping[component_type])
        
        # 平台特定操作
        if platform == 'web':
            actions.extend(['click', 'double_click', 'right_click', 'hover', 'scroll', 'drag'])
        elif platform == 'android':
            actions.extend(['tap', 'long_press', 'swipe', 'swipe_up', 'swipe_down', 'swipe_left', 'swipe_right', 
                          'pinch_zoom', 'zoom_in', 'zoom_out', 'drag'])
        elif platform == 'ios':
            actions.extend(['tap', 'long_press', 'swipe', 'swipe_up', 'swipe_down', 'swipe_left', 'swipe_right',
                          'pinch_zoom', 'zoom_in', 'zoom_out', 'drag'])
        
        # 根据组件描述推断操作
        description = (component.get('description', '') or '').lower()
        text = (component.get('text', '') or '').lower()
        
        if any(keyword in description or keyword in text for keyword in ['滑动', 'swipe', 'scroll']):
            if '左' in description or 'left' in description:
                actions.append('swipe_left')
            elif '右' in description or 'right' in description:
                actions.append('swipe_right')
            elif '上' in description or 'up' in description:
                actions.append('swipe_up')
            elif '下' in description or 'down' in description:
                actions.append('swipe_down')
        
        if any(keyword in description or keyword in text for keyword in ['放大', '缩小', 'zoom', 'pinch']):
            actions.extend(['pinch_zoom', 'zoom_in', 'zoom_out'])
        
        if any(keyword in description or keyword in text for keyword in ['拖拽', 'drag']):
            actions.append('drag')
        
        return list(set(actions))
    
    def _cluster_components(
        self,
        components: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """组件聚类"""
        # 简单的基于类型的聚类
        clusters = {}
        
        for comp in components:
            comp_type = comp.get('type', 'unknown')
            if comp_type not in clusters:
                clusters[comp_type] = []
            clusters[comp_type].append(comp)
        
        return [
            {'type': comp_type, 'components': comps}
            for comp_type, comps in clusters.items()
        ]

    def _enrich_component_metadata(
        self,
        component: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """补充selector/region元数据，便于脚本生成"""
        enriched = dict(component)
        enriched['platform'] = platform
        bbox = enriched.get('bbox', {}) or {}
        enriched['region'] = self._infer_region(bbox, enriched.get('position'))
        selectors = self._build_selector_candidates(enriched)
        enriched['selector'] = selectors[0] if selectors else {}
        enriched['selector_candidates'] = selectors
        enriched['interaction_priority'] = self._estimate_interaction_priority(enriched)
        enriched['assertion_hint'] = self._infer_assertion_hint(enriched)
        return enriched

    def _infer_region(
        self,
        bbox: Dict[str, Any],
        fallback_position: Optional[str] = None
    ) -> str:
        """根据坐标推断所在区域"""
        if not bbox:
            return fallback_position or 'unknown'
        
        page_width = bbox.get('page_width') or 1920
        page_height = bbox.get('page_height') or 1080
        center_x = bbox.get('x', 0) + bbox.get('width', 0) / 2
        center_y = bbox.get('y', 0) + bbox.get('height', 0) / 2
        
        horizontal = 'center'
        if center_x < page_width * 0.33:
            horizontal = 'left'
        elif center_x > page_width * 0.66:
            horizontal = 'right'
        
        vertical = 'middle'
        if center_y < page_height * 0.33:
            vertical = 'top'
        elif center_y > page_height * 0.66:
            vertical = 'bottom'
        
        return f"{vertical}-{horizontal}"

    def _build_selector_candidates(
        self,
        component: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """构建选择器候选（增强版：支持xpath, css, id, text, class等多种定位方式）"""
        candidates: List[Dict[str, Any]] = []
        comp_type = (component.get('type') or 'element').lower()
        text = (component.get('text') or '').strip()
        description = (component.get('description') or '').strip()
        region = component.get('region', 'middle-center')
        component_id = component.get('id', '')
        component_class = component.get('class', '')
        xpath = component.get('xpath', '')
        css_selector = component.get('css_selector', '')
        platform = component.get('platform', 'web')
        
        def wrap(locator: str, strategy: str, confidence: float, selector_type: str = 'playwright') -> Dict[str, Any]:
            return {
                'locator': locator,
                'strategy': strategy,
                'confidence': round(confidence, 3),
                'region': region,
                'label': text or description or comp_type,
                'selector_type': selector_type  # playwright, xpath, css, id, class, text
            }
        
        # 1. ID定位（最高优先级）
        if component_id:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator('#{component_id}')", 'id', 0.95, 'id')
                )
                candidates.append(
                    wrap(f"page.get_by_test_id('{component_id}')", 'test-id', 0.9, 'id')
                )
            elif platform in ['android', 'ios']:
                candidates.append(
                    wrap(f"driver.find_element(AppiumBy.ID, '{component_id}')", 'id', 0.95, 'id')
                )
        
        # 2. CSS选择器
        if css_selector:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator('{css_selector}')", 'css', 0.9, 'css')
                )
        
        # 3. XPath定位
        if xpath:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator('xpath={xpath}')", 'xpath', 0.85, 'xpath')
                )
            elif platform in ['android', 'ios']:
                candidates.append(
                    wrap(f"driver.find_element(AppiumBy.XPATH, '{xpath}')", 'xpath', 0.85, 'xpath')
                )
        elif text:  # 基于文本生成xpath
            safe_text = text.replace("'", "\\'")
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator('xpath=//*[text()=\\'{safe_text}\\']')", 'xpath-text', 0.75, 'xpath')
                )
                candidates.append(
                    wrap(f"page.locator('xpath=//*[contains(text(), \\'{safe_text}\\')]')", 'xpath-contains', 0.7, 'xpath')
                )
        
        # 4. Class定位
        if component_class:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator('.{component_class}')", 'class', 0.8, 'class')
                )
                candidates.append(
                    wrap(f"page.locator('[class*=\\'{component_class}\\']')", 'class-contains', 0.7, 'class')
                )
        
        # 5. 文本定位（Playwright方式）
        if text:
            safe_text = text.replace("'", "\\'")
            if comp_type in {'button', 'primary_button', 'link', 'tab'}:
                if platform == 'web':
                    candidates.append(
                        wrap(f"page.get_by_role('button', name='{safe_text}')", 'role', 0.82, 'text')
                    )
                elif platform in ['android', 'ios']:
                    candidates.append(
                        wrap(f"driver.find_element(AppiumBy.ANDROID_UIAUTOMATOR, 'text(\\\"{safe_text}\\\")')", 'uiautomator-text', 0.8, 'text')
                    )
            
            if platform == 'web':
                candidates.append(
                    wrap(f"page.get_by_text('{safe_text}')", 'text', 0.78, 'text')
                )
                candidates.append(
                    wrap(f"page.locator('text={safe_text}')", 'text-locator', 0.75, 'text')
                )
        
        # 6. Placeholder定位（输入框）
        if comp_type in {'input', 'text_field', 'search'}:
            placeholder = safe_text if text else description.replace("'", "\\'")
            if placeholder and platform == 'web':
                candidates.append(
                    wrap(f"page.get_by_placeholder('{placeholder}')", 'placeholder', 0.65, 'placeholder')
                )
            # 通用输入框定位
            if platform == 'web':
                candidates.append(
                    wrap("page.locator('input').first", 'generic-input', 0.4, 'css')
                )
            elif platform in ['android', 'ios']:
                candidates.append(
                    wrap("driver.find_element(AppiumBy.CLASS_NAME, 'android.widget.EditText')", 'class-name', 0.5, 'class')
                )
        
        # 7. 语义化定位
        if comp_type in {'table', 'grid', 'list'}:
            if platform == 'web':
                candidates.append(
                    wrap("page.locator('table').first", 'semantic-table', 0.55, 'css')
                )
        
        if comp_type in {'modal', 'dialog'} and text:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.get_by_role('dialog', name='{safe_text}')", 'role-dialog', 0.7, 'text')
                )
        
        # 8. 区域定位（兜底方案）
        if not candidates:
            if platform == 'web':
                candidates.append(
                    wrap(f"page.locator(\"[data-region='{region}']\").first", 'region-hint', 0.3, 'css')
                )
        
        # 按置信度排序
        candidates.sort(key=lambda x: x['confidence'], reverse=True)
        
        return candidates

    def _estimate_interaction_priority(
        self,
        component: Dict[str, Any]
    ) -> float:
        """估算组件交互优先级（0-1）"""
        weight = 0.4
        comp_type = (component.get('type') or '').lower()
        if comp_type in {'button', 'primary_button'}:
            weight += 0.3
        if comp_type in {'input', 'text_field', 'form'}:
            weight += 0.2
        if component.get('region', '').startswith('top'):
            weight += 0.05
        if 'click' in component.get('possible_actions', []):
            weight += 0.05
        return round(min(weight, 1.0), 3)

    def _infer_assertion_hint(
        self,
        component: Dict[str, Any]
    ) -> str:
        """提供断言提示，指导脚本生成"""
        comp_type = (component.get('type') or '').lower()
        text = component.get('text') or component.get('description') or ''
        if comp_type in {'table', 'grid', 'list'}:
            return 'table_rows_visible'
        if comp_type in {'modal', 'dialog'}:
            return 'modal_visible'
        if comp_type in {'toast', 'notification'}:
            return f"toast::{text[:20]}"
        if comp_type in {'form', 'wizard'}:
            return 'form_submit_success'
        if comp_type in {'button'} and any(
            keyword in text.lower() for keyword in ['保存', 'submit', '登录', '确认']
        ):
            return 'action_succeeds'
        return 'visible'
    
    def _identify_business_scenario(
        self,
        elements: List[Dict[str, Any]]
    ) -> str:
        """识别业务场景"""
        texts = [elem.get('text', '').lower() for elem in elements]
        all_text = ' '.join(texts)
        
        if any(keyword in all_text for keyword in ['login', 'signin', '登录']):
            return 'login'
        elif any(keyword in all_text for keyword in ['register', 'signup', '注册']):
            return 'register'
        elif any(keyword in all_text for keyword in ['search', '搜索']):
            return 'search'
        elif any(keyword in all_text for keyword in ['cart', 'checkout', '购物车', '结算']):
            return 'ecommerce'
        else:
            return 'general'
    
    def _identify_business_flow(
        self,
        elements: List[Dict[str, Any]]
    ) -> List[str]:
        """识别业务流程"""
        # 基于按钮文本识别流程步骤
        buttons = [elem for elem in elements if elem.get('type') == 'button']
        flow = [btn.get('text', '') for btn in buttons if btn.get('text')]
        return flow[:5]  # 最多5个步骤
    
    def _identify_page_type(
        self,
        elements: List[Dict[str, Any]]
    ) -> str:
        """识别页面类型"""
        # 基于元素组成识别页面类型
        has_form = any(elem.get('type') in ['input', 'text_field'] for elem in elements)
        has_list = any(elem.get('type') == 'list' for elem in elements)
        has_buttons = any(elem.get('type') == 'button' for elem in elements)
        
        if has_form and has_buttons:
            return 'form_page'
        elif has_list:
            return 'list_page'
        elif has_buttons:
            return 'action_page'
        else:
            return 'content_page'


# 创建全局实例
feature_extractor = MultiModalFeatureExtractor()
