"""
列表操作验证系统
借鉴示例代码：验证列表的添加/删除操作是否成功
"""
import json
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger
from urllib.parse import urlparse

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class ListOperationValidator:
    """
    列表操作验证系统
    借鉴示例代码：验证列表的添加/删除操作是否成功
    """
    
    def __init__(self, llm_client=None):
        """
        初始化列表操作验证器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.list_state_history = []
    
    async def validate_list_operation(
        self,
        platform_handler,
        operation_type: str,
        item_info: Optional[Dict] = None,
        list_identifier: Optional[str] = None
    ) -> bool:
        """
        验证列表操作（添加/删除）是否成功
        
        Args:
            platform_handler: 平台处理器（包含page或driver）
            operation_type: 操作类型（'add'或'delete'）
            item_info: 操作项信息
            list_identifier: 列表标识符（选择器）
            
        Returns:
            是否成功
        """
        logger.info(f"📋 验证列表{operation_type}操作...")
        
        # 记录操作前的列表状态
        before_state = await self._capture_list_state(platform_handler, list_identifier)
        
        # 执行操作（添加或删除）
        operation_success = await self._perform_list_operation(
            platform_handler, operation_type, item_info, list_identifier
        )
        
        if not operation_success:
            return False
        
        # 记录操作后的列表状态
        await asyncio.sleep(2)  # 等待操作生效
        after_state = await self._capture_list_state(platform_handler, list_identifier)
        
        # 分析状态变化
        validation_result = await self._analyze_list_changes(
            before_state, after_state, operation_type, item_info
        )
        
        # 记录验证历史
        self.list_state_history.append({
            'operation': operation_type,
            'item_info': item_info,
            'before_state': before_state,
            'after_state': after_state,
            'result': validation_result,
            'timestamp': datetime.now().isoformat()
        })
        
        return validation_result['success']
    
    async def _capture_list_state(
        self,
        platform_handler,
        list_identifier: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        捕获列表当前状态
        
        Args:
            platform_handler: 平台处理器
            list_identifier: 列表标识符
            
        Returns:
            列表状态字典
        """
        state = {
            'item_count': 0,
            'items': [],
            'item_texts': [],
            'visible_items': [],
            'list_metadata': {}
        }
        
        if platform_handler.platform == 'web':
            return await self._capture_web_list_state(platform_handler.page, list_identifier)
        else:
            return await self._capture_mobile_list_state(platform_handler.driver, list_identifier)
    
    async def _capture_web_list_state(
        self,
        page,
        list_selector: Optional[str] = None
    ) -> Dict[str, Any]:
        """捕获Web列表状态"""
        state = {
            'item_count': 0,
            'items': [],
            'item_texts': [],
            'visible_items': [],
            'list_metadata': {}
        }
        
        try:
            # 查找列表容器
            list_container = await self._find_list_container(page, list_selector)
            if not list_container:
                return state
            
            # 获取所有列表项
            list_items = await self._find_list_items(page, list_container)
            state['item_count'] = len(list_items)
            
            # 分析每个列表项
            for item in list_items:
                item_info = await self._analyze_web_list_item(item)
                if item_info:
                    state['items'].append(item_info)
                    state['item_texts'].append(item_info.get('text', ''))
                    
                    if item_info.get('visible', False):
                        state['visible_items'].append(item_info)
            
            # 获取列表元数据
            state['list_metadata'] = await self._get_list_metadata(list_container)
            
            return state
            
        except Exception as e:
            logger.error(f"捕获Web列表状态失败: {e}")
            return state
    
    async def _capture_mobile_list_state(
        self,
        driver,
        list_identifier: Optional[str] = None
    ) -> Dict[str, Any]:
        """捕获移动端列表状态"""
        state = {
            'item_count': 0,
            'items': [],
            'item_texts': [],
            'visible_items': [],
            'list_metadata': {}
        }
        
        try:
            from appium.webdriver.common.appiumby import AppiumBy
            
            # 查找列表元素
            list_elements = []
            
            # 常见的列表项选择器
            list_item_selectors = [
                "//android.widget.ListView//android.widget.TextView",
                "//androidx.recyclerview.widget.RecyclerView//android.widget.TextView",
                "//XCUIElementTypeTable//XCUIElementTypeCell",
                "//XCUIElementTypeCollectionView//XCUIElementTypeCell"
            ]
            
            for xpath in list_item_selectors:
                try:
                    elements = driver.find_elements(AppiumBy.XPATH, xpath)
                    if elements:
                        list_elements.extend(elements)
                except:
                    continue
            
            state['item_count'] = len(list_elements)
            
            # 分析每个列表项
            for element in list_elements:
                item_info = await self._analyze_mobile_list_item(element)
                if item_info:
                    state['items'].append(item_info)
                    state['item_texts'].append(item_info.get('text', ''))
                    
                    if item_info.get('visible', False):
                        state['visible_items'].append(item_info)
            
            return state
            
        except Exception as e:
            logger.error(f"捕获移动端列表状态失败: {e}")
            return state
    
    async def _find_list_container(self, page, list_selector: Optional[str] = None):
        """查找列表容器"""
        try:
            if list_selector:
                return await page.query_selector(list_selector)
            else:
                # 尝试常见的选择器
                common_selectors = [
                    'ul', 'ol', '[role="list"]', '.list', '#list',
                    '[class*="list"]', '[class*="List"]'
                ]
                for selector in common_selectors:
                    container = await page.query_selector(selector)
                    if container:
                        return container
            return None
        except:
            return None
    
    async def _find_list_items(self, page, container):
        """查找列表项"""
        try:
            if container:
                return await container.query_selector_all('li, [role="listitem"], .list-item, [class*="item"]')
            else:
                return await page.query_selector_all('li, [role="listitem"], .list-item')
        except:
            return []
    
    async def _analyze_web_list_item(self, item) -> Optional[Dict]:
        """分析Web列表项"""
        try:
            text = await item.inner_text()
            visible = await item.is_visible()
            return {
                'text': text.strip(),
                'visible': visible,
                'element': item
            }
        except:
            return None
    
    async def _analyze_mobile_list_item(self, element) -> Optional[Dict]:
        """分析移动端列表项"""
        try:
            text = element.text
            visible = element.is_displayed()
            return {
                'text': text.strip() if text else '',
                'visible': visible,
                'element': element
            }
        except:
            return None
    
    async def _get_list_metadata(self, container) -> Dict:
        """获取列表元数据"""
        try:
            if container:
                class_name = await container.get_attribute('class')
                return {
                    'class': class_name,
                    'id': await container.get_attribute('id')
                }
            return {}
        except:
            return {}
    
    async def _perform_list_operation(
        self,
        platform_handler,
        operation_type: str,
        item_info: Optional[Dict],
        list_identifier: Optional[str]
    ) -> bool:
        """执行列表操作（由调用者执行，这里只返回True）"""
        # 实际操作应该由调用者执行，这里只做验证
        return True
    
    async def _analyze_list_changes(
        self,
        before_state: Dict,
        after_state: Dict,
        operation_type: str,
        item_info: Optional[Dict]
    ) -> Dict[str, Any]:
        """分析列表变化"""
        logger.info(f"🔍 分析列表变化: {operation_type}")
        
        # 基础数量验证
        before_count = before_state['item_count']
        after_count = after_state['item_count']
        
        if operation_type == 'add':
            expected_change = 1
            success_by_count = after_count == before_count + expected_change
        elif operation_type == 'delete':
            expected_change = -1
            success_by_count = after_count == before_count + expected_change
        else:
            success_by_count = True  # 其他操作不强制要求数量变化
        
        # 内容验证
        content_validation = await self._validate_content_changes(
            before_state, after_state, operation_type, item_info
        )
        
        # 使用LLM进行智能验证
        llm_validation = await self._llm_validate_list_operation(
            before_state, after_state, operation_type, item_info
        )
        
        # 综合判断
        success = (success_by_count or content_validation['success']) and llm_validation['success']
        confidence = (llm_validation.get('confidence', 0) + content_validation.get('confidence', 0)) / 2
        
        return {
            'success': success,
            'confidence': confidence,
            'count_validation': {
                'before_count': before_count,
                'after_count': after_count,
                'expected_change': expected_change,
                'success': success_by_count
            },
            'content_validation': content_validation,
            'llm_validation': llm_validation,
            'explanation': f"操作类型: {operation_type}, 数量验证: {success_by_count}, 内容验证: {content_validation['success']}"
        }
    
    async def _validate_content_changes(
        self,
        before_state: Dict,
        after_state: Dict,
        operation_type: str,
        item_info: Optional[Dict]
    ) -> Dict[str, Any]:
        """验证内容变化"""
        before_texts = set(before_state['item_texts'])
        after_texts = set(after_state['item_texts'])
        
        if operation_type == 'add' and item_info:
            # 添加操作：检查新项是否出现
            expected_text = item_info.get('text', '')
            text_found = any(expected_text in text for text in after_texts)
            
            return {
                'success': text_found,
                'confidence': 0.9 if text_found else 0.1,
                'explanation': f"期望文本 '{expected_text}' {'已找到' if text_found else '未找到'}"
            }
        
        elif operation_type == 'delete' and item_info:
            # 删除操作：检查指定项是否消失
            target_text = item_info.get('text', '')
            text_removed = not any(target_text in text for text in after_texts)
            
            return {
                'success': text_removed,
                'confidence': 0.9 if text_removed else 0.1,
                'explanation': f"目标文本 '{target_text}' {'已删除' if text_removed else '仍然存在'}"
            }
        
        else:
            # 通用变化检测
            added_items = after_texts - before_texts
            removed_items = before_texts - after_texts
            
            has_changes = len(added_items) > 0 or len(removed_items) > 0
            
            return {
                'success': has_changes,
                'confidence': 0.7 if has_changes else 0.3,
                'explanation': f"添加了 {len(added_items)} 项, 删除了 {len(removed_items)} 项",
                'added_items': list(added_items),
                'removed_items': list(removed_items)
            }
    
    async def _llm_validate_list_operation(
        self,
        before_state: Dict,
        after_state: Dict,
        operation_type: str,
        item_info: Optional[Dict]
    ) -> Dict[str, Any]:
        """使用LLM智能验证列表操作"""
        if not self.llm:
            # 备用验证逻辑
            return {
                'success': True,
                'confidence': 0.5,
                'reasoning': 'LLM不可用，使用基础验证',
                'suggested_additional_checks': []
            }
        
        prompt = f"""
        分析列表操作是否成功：
        
        操作类型: {operation_type}
        操作项信息: {item_info}
        
        操作前状态:
        - 项目数量: {before_state['item_count']}
        - 项目文本: {before_state['item_texts'][:10]}  # 显示前10个
        
        操作后状态:
        - 项目数量: {after_state['item_count']}
        - 项目文本: {after_state['item_texts'][:10]}
        
        请判断操作是否成功，并给出置信度（0-1）。
        
        返回JSON格式：
        {{
            "success": true/false,
            "confidence": 0.95,
            "reasoning": "详细分析原因",
            "suggested_additional_checks": ["建议的额外检查"]
        }}
        """
        
        try:
            if hasattr(self.llm, 'generate'):
                response = await self.llm.generate(prompt)
            else:
                response = await self.llm.analyze_image("", prompt)
            
            # 尝试解析JSON
            if isinstance(response, str):
                # 尝试提取JSON
                json_match = response.find('{')
                if json_match != -1:
                    response = response[json_match:]
                    json_match = response.rfind('}')
                    if json_match != -1:
                        response = response[:json_match + 1]
                
                return json.loads(response)
            else:
                return response
        except Exception as e:
            logger.warning(f"LLM验证失败: {e}")
            # 备用验证逻辑
            return {
                'success': True,  # 默认认为成功
                'confidence': 0.5,
                'reasoning': 'LLM验证失败，使用基础验证',
                'suggested_additional_checks': []
            }


# 创建全局实例
list_operation_validator = ListOperationValidator()



