"""
iOS UI自动化测试服务
集成WDA、Appium和Midscene
"""
import os
import time
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
from loguru import logger

from app.core.config import settings
from app.utils.minio_client import minio_client
from app.utils.ai_models import qwen_vl_client


class IOSAutomationService:
    """iOS自动化测试服务"""
    
    def __init__(self):
        """初始化服务"""
        self.screenshots_dir = Path("./screenshots/ios")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.wda_client = None
    
    def check_ios_device(self) -> bool:
        """
        检查是否有iOS设备连接
        
        Returns:
            是否有设备连接
        """
        try:
            import subprocess
            result = subprocess.run(
                ["idevice_id", "-l"],
                capture_output=True,
                text=True,
                timeout=5
            )
            devices = result.stdout.strip().split('\n')
            return len(devices) > 0 and devices[0] != ''
        except Exception as e:
            logger.warning(f"Failed to check iOS devices: {e}")
            return False
    
    async def analyze_uploaded_screenshots(
        self,
        screenshot_files: List[str],
        project_id: int
    ) -> List[Dict[str, Any]]:
        """
        分析上传的iOS截图
        
        Args:
            screenshot_files: 截图文件路径列表
            project_id: 项目ID
            
        Returns:
            分析结果列表
        """
        results = []
        
        for screenshot_file in screenshot_files:
            try:
                # 生成文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                filename = f"ios_{project_id}_{timestamp}.png"
                
                # 上传到MinIO
                minio_path = minio_client.upload_file_from_path(
                    screenshot_file,
                    f"ios/{project_id}/{filename}",
                    content_type="image/png"
                )
                
                # 使用Qwen-VL分析截图
                elements = qwen_vl_client.extract_elements(screenshot_file)
                
                results.append({
                    "file_path": screenshot_file,
                    "minio_path": minio_path,
                    "platform": "ios",
                    "project_id": project_id,
                    "elements": elements,
                    "metadata": {
                        "timestamp": timestamp,
                        "analysis_method": "qwen-vl-plus"
                    }
                })
                
                logger.info(f"Analyzed iOS screenshot: {screenshot_file}")
                
            except Exception as e:
                logger.error(f"Error analyzing iOS screenshot {screenshot_file}: {e}")
                continue
        
        return results
    
    async def generate_ios_test_script(
        self,
        elements_data: List[Dict[str, Any]],
        test_scenario: str = "iOS功能测试"
    ) -> str:
        """
        生成iOS测试脚本
        
        Args:
            elements_data: 元素数据列表
            test_scenario: 测试场景描述
            
        Returns:
            测试脚本代码
        """
        from app.utils.ai_models import deepseek_client
        
        # 合并所有元素
        all_elements = []
        for data in elements_data:
            all_elements.extend(data.get('elements', []))
        
        # 使用DeepSeek生成测试脚本
        script = deepseek_client.generate_test_script(
            platform="ios",
            elements=all_elements,
            test_scenario=test_scenario
        )
        
        return script
    
    def connect_wda(self, device_udid: Optional[str] = None) -> bool:
        """
        连接WDA (WebDriverAgent)
        
        Args:
            device_udid: 设备UDID
            
        Returns:
            是否连接成功
        """
        try:
            import wda
            
            if device_udid:
                self.wda_client = wda.Client(f'http://localhost:8100')
            else:
                self.wda_client = wda.Client()
            
            # 测试连接
            status = self.wda_client.status()
            logger.info(f"WDA connected successfully: {status}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect WDA: {e}")
            return False
    
    def take_screenshot_wda(
        self,
        project_id: int,
        screen_name: str = "unknown"
    ) -> Optional[Dict[str, Any]]:
        """
        使用WDA截图
        
        Args:
            project_id: 项目ID
            screen_name: 屏幕名称
            
        Returns:
            截图信息
        """
        if not self.wda_client:
            logger.error("WDA client not connected")
            return None
        
        try:
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"ios_{project_id}_{timestamp}.png"
            local_path = self.screenshots_dir / filename
            
            # 截图
            screenshot_data = self.wda_client.screenshot()
            
            # 保存到本地
            with open(local_path, 'wb') as f:
                f.write(screenshot_data)
            
            logger.info(f"Screenshot saved: {local_path}")
            
            # 上传到MinIO
            minio_path = minio_client.upload_file_from_path(
                str(local_path),
                f"ios/{project_id}/{filename}",
                content_type="image/png"
            )
            
            return {
                "file_path": str(local_path),
                "minio_path": minio_path,
                "page_title": screen_name,
                "platform": "ios",
                "project_id": project_id,
                "metadata": {
                    "timestamp": timestamp,
                    "capture_method": "wda"
                }
            }
            
        except Exception as e:
            logger.error(f"Error taking screenshot with WDA: {e}")
            return None
    
    def get_page_source_wda(self) -> Optional[str]:
        """
        获取页面源码
        
        Returns:
            页面源码XML
        """
        if not self.wda_client:
            return None
        
        try:
            return self.wda_client.source()
        except Exception as e:
            logger.error(f"Error getting page source: {e}")
            return None
    
    def find_elements_wda(
        self,
        by: str = "xpath",
        value: str = "//*"
    ) -> List[Dict[str, Any]]:
        """
        查找元素（增强版：返回详细信息）
        
        Args:
            by: 查找方式
            value: 查找值
            
        Returns:
            元素列表（包含详细信息）
        """
        if not self.wda_client:
            return []
        
        try:
            elements = []
            
            if by == "xpath":
                wda_elements = self.wda_client.xpath(value).all()
            else:
                return []
            
            for elem in wda_elements:
                try:
                    # 增强的元素信息
                    element = self._analyze_ios_element_detailed(elem)
                    elements.append(element)
                except Exception as e:
                    logger.warning(f"Error analyzing element: {e}")
                    continue
            
            return elements
            
        except Exception as e:
            logger.error(f"Error finding elements: {e}")
            return []
    
    def _analyze_ios_element_detailed(self, elem) -> Dict[str, Any]:
        """
        详细分析iOS元素
        
        Args:
            elem: WDA元素对象
            
        Returns:
            详细的元素信息
        """
        try:
            bounds = elem.bounds if hasattr(elem, 'bounds') else {}
            
            return {
                'label': getattr(elem, 'label', '') or '',
                'name': getattr(elem, 'name', '') or '',
                'value': getattr(elem, 'value', '') or '',
                'type': getattr(elem, 'type', '') or '',
                'visible': getattr(elem, 'visible', False),
                'enabled': getattr(elem, 'enabled', False),
                'selected': getattr(elem, 'selected', False),
                'focused': getattr(elem, 'focused', False),
                'bounds': bounds,
                'location': {
                    'x': bounds.get('x', 0) if isinstance(bounds, dict) else 0,
                    'y': bounds.get('y', 0) if isinstance(bounds, dict) else 0
                },
                'size': {
                    'width': bounds.get('width', 0) if isinstance(bounds, dict) else 0,
                    'height': bounds.get('height', 0) if isinstance(bounds, dict) else 0
                },
                'center': (
                    (bounds.get('x', 0) + bounds.get('width', 0) / 2) if isinstance(bounds, dict) else 0,
                    (bounds.get('y', 0) + bounds.get('height', 0) / 2) if isinstance(bounds, dict) else 0
                )
            }
        except Exception as e:
            logger.warning(f"Error in detailed element analysis: {e}")
            # 返回基础信息
            return {
                'label': getattr(elem, 'label', '') or '',
                'name': getattr(elem, 'name', '') or '',
                'value': getattr(elem, 'value', '') or '',
                'visible': getattr(elem, 'visible', False),
                'enabled': getattr(elem, 'enabled', False),
                'bounds': getattr(elem, 'bounds', {})
            }
    
    async def smart_ios_traversal(
        self,
        project_id: int,
        max_depth: int = 3
    ) -> List[Dict[str, Any]]:
        """
        智能iOS应用遍历
        
        Args:
            project_id: 项目ID
            max_depth: 最大深度
            
        Returns:
            截图信息列表
        """
        if not self.wda_client:
            logger.error("WDA client not connected")
            return []
        
        screenshots = []
        visited_screens = set()
        
        def explore_screen(depth: int = 0):
            """递归探索屏幕"""
            if depth > max_depth:
                return
            
            # 获取当前屏幕特征
            screen_signature = self._get_screen_signature()
            
            if screen_signature in visited_screens:
                return
            
            visited_screens.add(screen_signature)
            
            # 截图
            screenshot_info = self.take_screenshot_wda(project_id, screen_signature)
            if screenshot_info:
                screenshots.append(screenshot_info)
            
            # 获取可点击元素
            elements = self.find_elements_wda()
            
            # 智能过滤元素
            clickable_elements = [
                elem for elem in elements
                if elem.get('enabled') and elem.get('visible')
            ]
            
            # 限制点击数量
            for elem in clickable_elements[:5]:
                try:
                    # 点击元素
                    x = elem['bounds']['x'] + elem['bounds']['width'] / 2
                    y = elem['bounds']['y'] + elem['bounds']['height'] / 2
                    self.wda_client.click(x, y)
                    
                    time.sleep(2)
                    
                    # 递归探索
                    explore_screen(depth + 1)
                    
                    # 返回
                    self.wda_client.press("back")
                    time.sleep(1)
                    
                except Exception as e:
                    logger.warning(f"Error clicking element: {e}")
                    continue
        
        explore_screen()
        return screenshots
    
    def _get_screen_signature(self) -> str:
        """
        获取屏幕特征签名
        
        Returns:
            屏幕签名
        """
        import hashlib
        
        try:
            source = self.get_page_source_wda()
            if source:
                return hashlib.md5(source.encode()).hexdigest()[:16]
        except:
            pass
        
        return f"screen_{int(time.time())}"
    
    def _identify_ios_screen(self) -> str:
        """
        智能识别iOS屏幕名称
        
        Returns:
            屏幕名称
        """
        try:
            if not self.wda_client:
                return "未知屏幕"
            
            # 1. 获取页面源码
            source = self.get_page_source_wda()
            if not source:
                return "未知屏幕"
            
            # 2. 尝试从源码中提取视图控制器名称
            import xml.etree.ElementTree as ET
            try:
                tree = ET.fromstring(source)
                
                # 查找可能的标题元素
                title_candidates = []
                for node in tree.iter():
                    # 查找label属性
                    label = node.get('label', '')
                    name = node.get('name', '')
                    value = node.get('value', '')
                    
                    # 查找可能的标题（文本较短且非空）
                    if label and len(label) < 50:
                        title_candidates.append(label)
                    if name and len(name) < 50 and name not in title_candidates:
                        title_candidates.append(name)
                    if value and len(value) < 50 and value not in title_candidates:
                        title_candidates.append(value)
                
                # 优先使用第一个候选标题
                if title_candidates:
                    screen_name = title_candidates[0]
                else:
                    # 尝试从视图控制器名称提取
                    screen_name = "未知屏幕"
                    
            except Exception as e:
                logger.warning(f"Error parsing iOS screen source: {e}")
                screen_name = "未知屏幕"
            
            # 限制长度
            screen_name = screen_name[:50]
            
            return screen_name
            
        except Exception as e:
            logger.error(f"Error identifying iOS screen: {e}")
            return "未知屏幕"


# 创建全局实例
ios_automation_service = IOSAutomationService()

