"""
Android UI自动化测试服务
集成Appium、ADB和Midscene
"""
import os
import time
import subprocess
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
from loguru import logger

from app.core.config import settings
from app.utils.minio_client import minio_client
from app.utils.ai_models import qwen_vl_client


class AndroidAutomationService:
    """Android自动化测试服务"""
    
    def __init__(self):
        """初始化服务"""
        self.screenshots_dir = Path("./screenshots/android")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.visited_activities = set()
        self.max_depth = 3
        self.max_screenshots = 50
    
    def get_connected_devices(self) -> List[str]:
        """
        获取已连接的Android设备
        
        Returns:
            设备ID列表
        """
        try:
            result = subprocess.run(
                ["adb", "devices"],
                capture_output=True,
                text=True,
                check=True
            )
            
            devices = []
            lines = result.stdout.strip().split('\n')[1:]  # 跳过第一行标题
            for line in lines:
                if '\tdevice' in line:
                    device_id = line.split('\t')[0]
                    devices.append(device_id)
            
            logger.info(f"Found {len(devices)} connected devices: {devices}")
            return devices
            
        except Exception as e:
            logger.error(f"Error getting connected devices: {e}")
            return []
    
    def start_app(
        self,
        device_id: str,
        package: str,
        activity: str
    ) -> bool:
        """
        启动应用
        
        Args:
            device_id: 设备ID
            package: 应用包名
            activity: 启动Activity
            
        Returns:
            是否启动成功
        """
        try:
            cmd = [
                "adb", "-s", device_id,
                "shell", "am", "start",
                "-n", f"{package}/{activity}"
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            
            logger.info(f"Started app: {package}/{activity}")
            time.sleep(3)  # 等待应用启动
            return True
            
        except Exception as e:
            logger.error(f"Error starting app: {e}")
            return False
    
    def take_screenshot(
        self,
        device_id: str,
        project_id: int,
        activity_name: str = "unknown",
        screen_name: Optional[str] = None,
        source_action: Optional[str] = None,
        depth: int = 0
    ) -> Optional[Dict[str, Any]]:
        """
        截图并上传（增强版）
        
        Args:
            device_id: 设备ID
            project_id: 项目ID
            activity_name: Activity名称（保留向后兼容）
            screen_name: 屏幕名称
            source_action: 来源操作
            depth: 遍历深度
            
        Returns:
            截图信息
        """
        try:
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"android_{project_id}_{timestamp}.png"
            device_path = f"/sdcard/{filename}"
            local_path = self.screenshots_dir / filename
            
            # 在设备上截图
            subprocess.run(
                ["adb", "-s", device_id, "shell", "screencap", "-p", device_path],
                check=True,
                capture_output=True
            )
            
            # 拉取到本地
            subprocess.run(
                ["adb", "-s", device_id, "pull", device_path, str(local_path)],
                check=True,
                capture_output=True
            )
            
            # 删除设备上的截图
            subprocess.run(
                ["adb", "-s", device_id, "shell", "rm", device_path],
                check=True,
                capture_output=True
            )
            
            logger.info(f"Screenshot saved: {local_path}")
            
            # 上传到MinIO
            minio_path = minio_client.upload_file_from_path(
                str(local_path),
                f"android/{project_id}/{filename}",
                content_type="image/png"
            )
            
            # 获取当前Activity
            current_activity = self.get_current_activity(device_id)
            
            # 如果没有提供屏幕名称，使用Activity名称
            if not screen_name:
                screen_name = activity_name or current_activity or "未知屏幕"
            
            return {
                "file_path": str(local_path),
                "minio_path": minio_path,
                "page_title": screen_name,
                "page_url": current_activity,
                "platform": "android",
                "project_id": project_id,
                "screen_name": screen_name,
                "source_action": source_action,
                "navigation_path": f"深度{depth}",
                "metadata": {
                    "device_id": device_id,
                    "activity": current_activity,
                    "timestamp": timestamp,
                    "depth": depth,
                    "original_activity": activity_name
                }
            }
            
        except Exception as e:
            logger.error(f"Error taking screenshot: {e}")
            return None
    
    def get_current_activity(self, device_id: str) -> str:
        """
        获取当前Activity

        Args:
            device_id: 设备ID

        Returns:
            Activity名称
        """
        try:
            result = subprocess.run(
                ["adb", "-s", device_id, "shell", "dumpsys", "window", "windows"],
                capture_output=True,
                text=True,
                check=True
            )

            for line in result.stdout.split('\n'):
                if 'mCurrentFocus' in line or 'mFocusedApp' in line:
                    # 提取Activity名称
                    parts = line.split()
                    for part in parts:
                        if '/' in part and not part.startswith('Window'):
                            return part.strip('}')

            return "unknown"

        except Exception as e:
            logger.error(f"Error getting current activity: {e}")
            return "unknown"

    def get_screen_signature(self, device_id: str) -> str:
        """
        获取屏幕特征签名

        Args:
            device_id: 设备ID

        Returns:
            屏幕签名
        """
        import hashlib

        try:
            # 获取当前Activity和UI层次结构的哈希值
            activity = self.get_current_activity(device_id)

            # 获取UI层次结构
            subprocess.run(
                ["adb", "-s", device_id, "shell", "uiautomator", "dump", "/sdcard/ui_temp.xml"],
                check=True,
                capture_output=True
            )

            result = subprocess.run(
                ["adb", "-s", device_id, "shell", "cat", "/sdcard/ui_temp.xml"],
                capture_output=True,
                text=True,
                check=True
            )

            ui_xml = result.stdout
            signature = f"{activity}_{hashlib.md5(ui_xml.encode()).hexdigest()[:8]}"
            return signature

        except Exception as e:
            logger.error(f"Error getting screen signature: {e}")
            return f"unknown_{int(time.time())}"
    
    def _identify_screen(self, device_id: str) -> str:
        """
        智能识别屏幕名称
        
        Args:
            device_id: 设备ID
            
        Returns:
            屏幕名称
        """
        try:
            # 1. 获取Activity名称
            activity = self.get_current_activity(device_id)
            
            # 2. 获取UI层次结构中的关键文本
            try:
                # 导出UI层次结构
                subprocess.run(
                    ["adb", "-s", device_id, "shell", "uiautomator", "dump", "/sdcard/ui_temp.xml"],
                    check=True,
                    capture_output=True
                )
                
                result = subprocess.run(
                    ["adb", "-s", device_id, "shell", "cat", "/sdcard/ui_temp.xml"],
                    capture_output=True,
                    text=True,
                    check=True
                )
                
                # 解析XML查找关键文本（标题、h1等）
                import xml.etree.ElementTree as ET
                tree = ET.fromstring(result.stdout)
                
                # 查找可能的标题元素
                title_candidates = []
                for node in tree.iter():
                    text = node.get('text', '')
                    content_desc = node.get('content-desc', '')
                    class_name = node.get('class', '')
                    
                    # 查找TextView且文本较短的（可能是标题）
                    if 'TextView' in class_name and text and len(text) < 50:
                        title_candidates.append(text)
                    
                    # 查找content-desc
                    if content_desc and len(content_desc) < 50:
                        title_candidates.append(content_desc)
                
                # 优先使用第一个候选标题
                if title_candidates:
                    screen_name = title_candidates[0]
                else:
                    # 使用Activity名称的简化版本
                    screen_name = activity.split('.')[-1] if activity else "未知屏幕"
                
            except Exception as e:
                logger.warning(f"Error extracting screen title: {e}")
                # 回退到Activity名称
                screen_name = activity.split('.')[-1] if activity else "未知屏幕"
            
            # 限制长度
            screen_name = screen_name[:50]
            
            return screen_name
            
        except Exception as e:
            logger.error(f"Error identifying screen: {e}")
            return "未知屏幕"
    
    def get_clickable_elements(self, device_id: str) -> List[Dict[str, Any]]:
        """
        获取可点击的元素（增强版：返回详细信息）
        
        Args:
            device_id: 设备ID
            
        Returns:
            元素列表（包含详细信息）
        """
        try:
            # 导出UI层次结构
            subprocess.run(
                ["adb", "-s", device_id, "shell", "uiautomator", "dump", "/sdcard/ui.xml"],
                check=True,
                capture_output=True
            )
            
            # 拉取到本地
            local_xml = self.screenshots_dir / "ui.xml"
            subprocess.run(
                ["adb", "-s", device_id, "pull", "/sdcard/ui.xml", str(local_xml)],
                check=True,
                capture_output=True
            )
            
            # 解析XML获取可点击元素
            import xml.etree.ElementTree as ET
            import re
            tree = ET.parse(local_xml)
            root = tree.getroot()
            
            elements = []
            for node in root.iter():
                if node.get('clickable') == 'true':
                    bounds = node.get('bounds', '')
                    if bounds:
                        # 解析bounds: [x1,y1][x2,y2]
                        coords = re.findall(r'\[(\d+),(\d+)\]', bounds)
                        if len(coords) == 2:
                            x1, y1 = map(int, coords[0])
                            x2, y2 = map(int, coords[1])
                            center_x = (x1 + x2) // 2
                            center_y = (y1 + y2) // 2
                            
                            # 增强的元素信息
                            element = self._analyze_element_detailed(node, bounds, center_x, center_y)
                            elements.append(element)
            
            logger.info(f"Found {len(elements)} clickable elements")
            return elements
            
        except Exception as e:
            logger.error(f"Error getting clickable elements: {e}")
            return []
    
    def _analyze_element_detailed(
        self,
        node,
        bounds: str,
        center_x: int,
        center_y: int
    ) -> Dict[str, Any]:
        """
        详细分析Android元素
        
        Args:
            node: XML节点
            bounds: 边界字符串
            center_x: 中心X坐标
            center_y: 中心Y坐标
            
        Returns:
            详细的元素信息
        """
        import re
        
        # 解析bounds获取位置和大小
        coords = re.findall(r'\[(\d+),(\d+)\]', bounds)
        if len(coords) == 2:
            x1, y1 = map(int, coords[0])
            x2, y2 = map(int, coords[1])
            width = x2 - x1
            height = y2 - y1
        else:
            x1, y1, width, height = 0, 0, 0, 0
        
        return {
            'text': node.get('text', ''),
            'resource_id': node.get('resource-id', ''),
            'content_desc': node.get('content-desc', ''),
            'class': node.get('class', ''),
            'bounds': bounds,
            'center': (center_x, center_y),
            'location': {'x': x1, 'y': y1},
            'size': {'width': width, 'height': height},
            'clickable': node.get('clickable', 'false') == 'true',
            'enabled': node.get('enabled', 'false') == 'true',
            'focused': node.get('focused', 'false') == 'true',
            'scrollable': node.get('scrollable', 'false') == 'true',
            'long_clickable': node.get('long-clickable', 'false') == 'true',
            'checkable': node.get('checkable', 'false') == 'true',
            'checked': node.get('checked', 'false') == 'true',
            'selected': node.get('selected', 'false') == 'true',
            'focusable': node.get('focusable', 'false') == 'true'
        }
    
    def tap_element(
        self,
        device_id: str,
        x: int,
        y: int
    ) -> bool:
        """
        点击元素
        
        Args:
            device_id: 设备ID
            x: X坐标
            y: Y坐标
            
        Returns:
            是否点击成功
        """
        try:
            subprocess.run(
                ["adb", "-s", device_id, "shell", "input", "tap", str(x), str(y)],
                check=True
            )
            time.sleep(1)  # 等待页面响应
            return True
        except Exception as e:
            logger.error(f"Error tapping element: {e}")
            return False
    
    def go_back(self, device_id: str) -> bool:
        """
        返回上一页
        
        Args:
            device_id: 设备ID
            
        Returns:
            是否成功
        """
        try:
            subprocess.run(
                ["adb", "-s", device_id, "shell", "input", "keyevent", "KEYCODE_BACK"],
                check=True
            )
            time.sleep(1)
            return True
        except Exception as e:
            logger.error(f"Error going back: {e}")
            return False
    
    def crawl_and_screenshot(
        self,
        package: str,
        activity: str,
        username: Optional[str] = None,
        password: Optional[str] = None,
        project_id: int = 1
    ) -> List[Dict[str, Any]]:
        """
        遍历应用并截图
        
        Args:
            package: 应用包名
            activity: 启动Activity
            username: 登录用户名
            password: 登录密码
            project_id: 项目ID
            
        Returns:
            截图信息列表
        """
        screenshots = []
        
        # 获取设备
        devices = self.get_connected_devices()
        if not devices:
            logger.error("No connected devices found")
            return screenshots
        
        device_id = devices[0]
        logger.info(f"Using device: {device_id}")
        
        # 启动应用
        if not self.start_app(device_id, package, activity):
            return screenshots
        
        # 如果提供了登录信息，尝试登录
        if username and password:
            self._try_login(device_id, username, password)
        
        # 开始遍历
        screenshots = self._crawl_recursive(
            device_id,
            project_id,
            depth=0
        )
        
        return screenshots
    
    def _try_login(
        self,
        device_id: str,
        username: str,
        password: str
    ):
        """
        尝试登录
        
        Args:
            device_id: 设备ID
            username: 用户名
            password: 密码
        """
        try:
            time.sleep(2)
            
            # 获取可点击元素
            elements = self.get_clickable_elements(device_id)
            
            # 查找用户名输入框（通常包含"username", "email", "phone"等关键词）
            for elem in elements:
                text = elem.get('text', '').lower()
                resource_id = elem.get('resource_id', '').lower()
                
                if any(keyword in text or keyword in resource_id 
                       for keyword in ['username', 'email', 'phone', '用户', '邮箱', '手机']):
                    # 点击输入框
                    x, y = elem['center']
                    self.tap_element(device_id, x, y)
                    time.sleep(0.5)
                    
                    # 输入用户名
                    subprocess.run(
                        ["adb", "-s", device_id, "shell", "input", "text", username],
                        check=True
                    )
                    break
            
            time.sleep(1)
            
            # 查找密码输入框
            elements = self.get_clickable_elements(device_id)
            for elem in elements:
                text = elem.get('text', '').lower()
                resource_id = elem.get('resource_id', '').lower()
                
                if any(keyword in text or keyword in resource_id 
                       for keyword in ['password', '密码']):
                    # 点击输入框
                    x, y = elem['center']
                    self.tap_element(device_id, x, y)
                    time.sleep(0.5)
                    
                    # 输入密码
                    subprocess.run(
                        ["adb", "-s", device_id, "shell", "input", "text", password],
                        check=True
                    )
                    break
            
            time.sleep(1)
            
            # 查找登录按钮
            elements = self.get_clickable_elements(device_id)
            for elem in elements:
                text = elem.get('text', '').lower()
                
                if any(keyword in text for keyword in ['login', 'signin', '登录', '登入']):
                    x, y = elem['center']
                    self.tap_element(device_id, x, y)
                    time.sleep(3)
                    break
            
            logger.info("Login attempt completed")
            
        except Exception as e:
            logger.warning(f"Login attempt failed: {e}")
    
    def _crawl_recursive(
        self,
        device_id: str,
        project_id: int,
        depth: int
    ) -> List[Dict[str, Any]]:
        """
        递归遍历应用（保留用于向后兼容，实际使用BFS）
        
        Args:
            device_id: 设备ID
            project_id: 项目ID
            depth: 当前深度
            
        Returns:
            截图信息列表
        """
        return self._crawl_bfs(device_id, project_id)
    
    def _crawl_bfs(
        self,
        device_id: str,
        project_id: int
    ) -> List[Dict[str, Any]]:
        """
        使用BFS队列遍历应用（广度优先搜索）
        
        Args:
            device_id: 设备ID
            project_id: 项目ID
            
        Returns:
            截图信息列表
        """
        screenshots = []
        visited_screens = set()  # 基于屏幕特征去重
        
        # BFS队列: (screen_signature, source_action, depth)
        # 从当前屏幕开始
        initial_screen = self.get_screen_signature(device_id)
        queue = [(initial_screen, "initial", 0)]
        
        while queue and len(visited_screens) < self.max_screenshots:
            screen_sig, source_action, depth = queue.pop(0)
            
            # 检查深度限制
            if depth > self.max_depth:
                continue
            
            # 检查是否已访问
            if screen_sig in visited_screens:
                continue
            
            visited_screens.add(screen_sig)
            
            try:
                # 识别当前屏幕
                screen_name = self._identify_screen(device_id)
                
                # 截图
                screenshot_info = self.take_screenshot(
                    device_id,
                    project_id,
                    screen_name=screen_name,
                    source_action=source_action,
                    depth=depth
                )
                if screenshot_info:
                    screenshots.append(screenshot_info)
                
                # 获取可点击元素
                elements = self.get_clickable_elements(device_id)
                
                # 智能过滤和排序元素
                elements = self._filter_and_prioritize_elements(elements)
                
                # 限制每层点击的元素数量
                elements = elements[:8]
                
                # 遍历点击元素
                for elem in elements:
                    if not self.should_explore_element(elem):
                        continue
                    
                    x, y = elem['center']
                    
                    # 点击元素
                    if self.tap_element(device_id, x, y):
                        time.sleep(2)
                        
                        # 获取新屏幕
                        new_screen_sig = self.get_screen_signature(device_id)
                        
                        # 如果发现新屏幕，加入队列
                        if new_screen_sig not in visited_screens:
                            element_desc = elem.get('text') or elem.get('resource_id', 'element')[:20]
                            source_action_desc = f"click_{element_desc}"
                            queue.append((new_screen_sig, source_action_desc, depth + 1))
                        
                        # 返回上一页
                        self.go_back(device_id)
                        time.sleep(1)
                
            except Exception as e:
                logger.error(f"Error during BFS crawling: {e}")
        
        logger.info(f"BFS遍历完成，访问了 {len(visited_screens)} 个屏幕，截图 {len(screenshots)} 个")
        return screenshots

    def _filter_and_prioritize_elements(
        self,
        elements: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        智能过滤和排序元素

        Args:
            elements: 元素列表

        Returns:
            过滤和排序后的元素列表
        """
        def get_element_priority(elem: Dict[str, Any]) -> int:
            """获取元素优先级"""
            text = elem.get('text', '').lower()
            resource_id = elem.get('resource_id', '').lower()
            class_name = elem.get('class', '').lower()

            # 过滤掉不需要的元素
            exclude_keywords = [
                'back', 'close', 'cancel', 'exit',
                '返回', '关闭', '取消', '退出'
            ]

            for keyword in exclude_keywords:
                if keyword in text or keyword in resource_id:
                    return -1  # 最低优先级

            # 高优先级：功能按钮
            high_priority_keywords = [
                'button', 'submit', 'confirm', 'save', 'add', 'create',
                '按钮', '提交', '确认', '保存', '添加', '创建'
            ]

            # 中优先级：导航元素
            medium_priority_keywords = [
                'tab', 'menu', 'nav', 'item',
                '标签', '菜单', '导航', '项目'
            ]

            # 检查高优先级
            for keyword in high_priority_keywords:
                if keyword in text or keyword in resource_id or keyword in class_name:
                    return 3

            # 检查中优先级
            for keyword in medium_priority_keywords:
                if keyword in text or keyword in resource_id or keyword in class_name:
                    return 2

            # 有文本的元素优先级高于无文本的
            if text:
                return 1

            return 0

        # 过滤和排序
        filtered = [elem for elem in elements if get_element_priority(elem) >= 0]
        return sorted(filtered, key=get_element_priority, reverse=True)

    def should_explore_element(self, element: Dict[str, Any]) -> bool:
        """
        判断是否应该探索该元素

        Args:
            element: 元素信息

        Returns:
            是否探索
        """
        text = element.get('text', '').lower()
        resource_id = element.get('resource_id', '').lower()

        # 排除的关键词
        exclude_keywords = [
            'ad', 'advertisement', 'banner',  # 广告
            'share', 'feedback',  # 分享、反馈
            'back', 'close', 'cancel',  # 返回、关闭
            '广告', '分享', '反馈', '返回', '关闭'
        ]

        for keyword in exclude_keywords:
            if keyword in text or keyword in resource_id:
                return False

        return True


# 创建全局实例
android_automation_service = AndroidAutomationService()

