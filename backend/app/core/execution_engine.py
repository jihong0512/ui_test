"""
统一执行引擎
整合Web、Android、iOS三端的测试执行逻辑
"""
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger
from enum import Enum

from app.models.test_task import TestTask, TaskStatus
from app.models.project import PlatformEnum
from app.services.web_automation import web_automation_service
from app.services.android_automation import android_automation_service
from app.core.exception_handler import exception_handler
from app.scenarios.home_recovery import home_recovery_system
from app.core.safe_exploration_strategy import safe_exploration_strategy


class ExecutionStatus(str, Enum):
    """执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class UnifiedExecutionEngine:
    """统一执行引擎"""
    
    def __init__(self):
        """初始化执行引擎"""
        self.web_executor = web_automation_service
        self.android_executor = android_automation_service
        self.ios_executor = None  # iOS执行器待实现
        self.safe_exploration = safe_exploration_strategy  # 安全探索策略
        
    async def execute_test_task(
        self,
        task: TestTask,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        执行测试任务
        
        Args:
            task: 测试任务对象
            progress_callback: 进度回调函数
            
        Returns:
            执行结果
        """
        try:
            logger.info(f"Starting test task execution: {task.id}, platform: {task.platform}")
            
            # 根据平台选择执行器
            if task.platform == PlatformEnum.WEB:
                result = await self._execute_web_task(task, progress_callback)
            elif task.platform == PlatformEnum.ANDROID:
                result = await self._execute_android_task(task, progress_callback)
            elif task.platform == PlatformEnum.IOS:
                result = await self._execute_ios_task(task, progress_callback)
            else:
                raise ValueError(f"Unsupported platform: {task.platform}")
            
            logger.info(f"Test task {task.id} completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Test task {task.id} failed: {e}")
            return {
                "status": ExecutionStatus.FAILED,
                "error": str(e),
                "task_id": task.id
            }
    
    async def _execute_web_task(
        self,
        task: TestTask,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        执行Web测试任务
        
        Args:
            task: 测试任务
            progress_callback: 进度回调
            
        Returns:
            执行结果
        """
        logger.info(f"Executing Web task: {task.id}")
        
        # 更新进度: 10%
        if progress_callback:
            await progress_callback(10, "开始Web自动化测试")
        
        # 1. 获取任务配置
        config = self._parse_task_config(task)
        home_url = config.get('url')  # 保存首页URL
        
        # 2. 确保从首页开始（场景隔离）
        try:
            # 这里需要在web_executor中集成，暂时跳过
            logger.info("场景隔离：确保从首页开始")
        except Exception as e:
            logger.warning(f"首页恢复检查失败: {e}")
        
        # 3. 执行Web遍历和截图（带异常处理和安全探索）
        if progress_callback:
            await progress_callback(20, "开始安全页面遍历")
        
        # 检查是否启用安全探索模式
        use_safe_exploration = config.get('safe_exploration', True)
        
        try:
            if use_safe_exploration:
                # 使用安全探索策略
                logger.info("🛡️ 启用安全探索模式")
                exploration_result = await self.safe_exploration.explore_safely(
                    platform_handler=self.web_executor,
                    start_url=config.get('url'),
                    credentials={
                        'username': config.get('username'),
                        'password': config.get('password')
                    } if config.get('username') else None,
                    max_depth=config.get('max_depth', 3),
                    max_pages=config.get('max_pages', 30)
                )
                screenshots = exploration_result.get('screenshots', [])
                elements_data = exploration_result.get('elements', [])
                logger.info(f"安全探索完成，跳过 {len(exploration_result.get('skipped_operations', []))} 个危险操作")
            else:
                # 使用传统遍历方式
                screenshots = await self.web_executor.crawl_and_screenshot(
                    url=config.get('url'),
                    username=config.get('username'),
                    password=config.get('password'),
                    project_id=task.project_id
                )
                elements_data = []
        except Exception as e:
            # 使用异常处理器处理异常
            logger.error(f"页面遍历异常: {e}")
            context = {"home_url": home_url}
            recovery_result = await exception_handler.handle_exception(
                e, context, "web"
            )
            if not recovery_result.get("recovered"):
                raise
            # 如果恢复成功，继续执行（这里简化处理）
            screenshots = []
            elements_data = []
        
        # 3. 分析截图（如果还没有元素数据）
        if progress_callback:
            await progress_callback(50, f"已截图{len(screenshots)}个页面，开始分析")
        
        # 如果安全探索模式已经提供了元素数据，就不需要重新分析
        if not elements_data:
            elements_data = await self._analyze_screenshots(screenshots)
        
        # 4. 生成测试脚本
        if progress_callback:
            await progress_callback(70, "生成测试脚本")
        
        test_scripts = await self._generate_test_scripts(
            elements_data,
            platform=PlatformEnum.WEB
        )
        
        # 5. 执行测试
        if progress_callback:
            await progress_callback(80, "执行测试用例")
        
        test_results = await self._run_tests(test_scripts, PlatformEnum.WEB)
        
        # 6. 生成报告
        if progress_callback:
            await progress_callback(90, "生成测试报告")
        
        report = await self._generate_report(test_results, screenshots)
        
        if progress_callback:
            await progress_callback(100, "测试完成")
        
        # 7. 场景结束后恢复到首页（场景隔离）
        try:
            logger.info("场景结束，恢复到首页")
            # 这里需要在web_executor中集成，暂时跳过
        except Exception as e:
            logger.warning(f"首页恢复失败: {e}")
        
        return {
            "status": ExecutionStatus.COMPLETED,
            "screenshots": screenshots,
            "elements": elements_data,
            "test_scripts": test_scripts,
            "test_results": test_results,
            "report": report
        }
    
    async def _execute_android_task(
        self,
        task: TestTask,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        执行Android测试任务
        
        Args:
            task: 测试任务
            progress_callback: 进度回调
            
        Returns:
            执行结果
        """
        logger.info(f"Executing Android task: {task.id}")
        
        if progress_callback:
            await progress_callback(10, "开始Android自动化测试")
        
        # 1. 获取任务配置
        config = self._parse_task_config(task)
        
        # 2. 执行Android遍历和截图
        if progress_callback:
            await progress_callback(20, "开始应用遍历")
        
        screenshots = self.android_executor.crawl_and_screenshot(
            package=config.get('package'),
            activity=config.get('activity'),
            username=config.get('username'),
            password=config.get('password'),
            project_id=task.project_id
        )
        
        # 3. 分析截图
        if progress_callback:
            await progress_callback(50, f"已截图{len(screenshots)}个页面，开始分析")
        
        elements_data = await self._analyze_screenshots(screenshots)
        
        # 4. 生成测试脚本
        if progress_callback:
            await progress_callback(70, "生成测试脚本")
        
        test_scripts = await self._generate_test_scripts(
            elements_data,
            platform=PlatformEnum.ANDROID
        )
        
        # 5. 执行测试
        if progress_callback:
            await progress_callback(80, "执行测试用例")
        
        test_results = await self._run_tests(test_scripts, PlatformEnum.ANDROID)
        
        # 6. 生成报告
        if progress_callback:
            await progress_callback(90, "生成测试报告")
        
        report = await self._generate_report(test_results, screenshots)
        
        if progress_callback:
            await progress_callback(100, "测试完成")
        
        # 7. 场景结束后恢复到首页（场景隔离）
        try:
            logger.info("场景结束，恢复到首页")
            # 这里需要在android_executor中集成，暂时跳过
        except Exception as e:
            logger.warning(f"首页恢复失败: {e}")
        
        return {
            "status": ExecutionStatus.COMPLETED,
            "screenshots": screenshots,
            "elements": elements_data,
            "test_scripts": test_scripts,
            "test_results": test_results,
            "report": report
        }
    
    async def _execute_ios_task(
        self,
        task: TestTask,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        执行iOS测试任务
        
        Args:
            task: 测试任务
            progress_callback: 进度回调
            
        Returns:
            执行结果
        """
        logger.info(f"Executing iOS task: {task.id}")
        
        if progress_callback:
            await progress_callback(10, "iOS自动化测试暂未完全实现")
        
        # iOS执行器待实现
        return {
            "status": ExecutionStatus.FAILED,
            "error": "iOS automation not fully implemented yet",
            "message": "请手动上传截图进行分析"
        }
    
    def _parse_task_config(self, task: TestTask) -> Dict[str, Any]:
        """
        解析任务配置
        
        Args:
            task: 测试任务
            
        Returns:
            配置字典
        """
        # 从任务的result字段或其他地方获取配置
        # 这里简化处理，实际应该从数据库或配置中获取
        return {}
    
    async def _analyze_screenshots(
        self,
        screenshots: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        分析截图，提取UI元素
        
        Args:
            screenshots: 截图列表
            
        Returns:
            元素数据列表
        """
        from app.utils.ai_models import qwen_vl_client
        
        elements_data = []
        
        for screenshot in screenshots:
            try:
                # 使用Qwen-VL分析截图
                elements = qwen_vl_client.extract_elements(
                    screenshot.get('file_path')
                )
                
                elements_data.append({
                    "screenshot_id": screenshot.get('id'),
                    "screenshot_url": screenshot.get('minio_path'),
                    "elements": elements,
                    "page_info": {
                        "title": screenshot.get('page_title'),
                        "url": screenshot.get('page_url')
                    }
                })
            except Exception as e:
                logger.error(f"Failed to analyze screenshot: {e}")
                continue
        
        return elements_data
    
    async def _generate_test_scripts(
        self,
        elements_data: List[Dict[str, Any]],
        platform: PlatformEnum
    ) -> List[str]:
        """
        生成测试脚本
        
        Args:
            elements_data: 元素数据
            platform: 平台类型
            
        Returns:
            测试脚本列表
        """
        from app.utils.ai_models import deepseek_client
        
        test_scripts = []
        
        for data in elements_data:
            try:
                script = deepseek_client.generate_test_script(
                    platform=platform.value,
                    elements=data.get('elements', []),
                    test_scenario="自动生成的功能测试"
                )
                test_scripts.append(script)
            except Exception as e:
                logger.error(f"Failed to generate test script: {e}")
                continue
        
        return test_scripts
    
    async def _run_tests(
        self,
        test_scripts: List[str],
        platform: PlatformEnum
    ) -> Dict[str, Any]:
        """
        执行测试脚本
        
        Args:
            test_scripts: 测试脚本列表
            platform: 平台类型
            
        Returns:
            测试结果
        """
        # 这里简化处理，实际应该调用pytest执行
        return {
            "total": len(test_scripts),
            "passed": 0,
            "failed": 0,
            "skipped": len(test_scripts),
            "message": "Test execution not implemented in this version"
        }
    
    async def _generate_report(
        self,
        test_results: Dict[str, Any],
        screenshots: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        生成测试报告
        
        Args:
            test_results: 测试结果
            screenshots: 截图列表
            
        Returns:
            报告数据
        """
        return {
            "summary": test_results,
            "screenshots_count": len(screenshots),
            "timestamp": datetime.now().isoformat()
        }


# 创建全局执行引擎实例
execution_engine = UnifiedExecutionEngine()

