"""
多设备并行测试执行系统
借鉴示例代码：设备池管理、测试用例分配策略、并行执行、资源管理
"""
import asyncio
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from loguru import logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import json

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class DevicePool:
    """
    设备池管理器
    借鉴示例代码：设备池管理
    """
    
    def __init__(self):
        """初始化设备池"""
        self.devices = {}  # device_id -> device_info
        self.available_devices = set()
        self.busy_devices = set()
        self.device_lock = asyncio.Lock()
    
    async def register_device(
        self,
        device_id: str,
        device_info: Dict[str, Any]
    ) -> bool:
        """
        注册设备
        
        Args:
            device_id: 设备ID
            device_info: 设备信息
            
        Returns:
            是否成功注册
        """
        async with self.device_lock:
            self.devices[device_id] = {
                **device_info,
                'registered_at': datetime.now().isoformat(),
                'status': 'available'
            }
            self.available_devices.add(device_id)
            logger.info(f"✅ 设备已注册: {device_id}")
            return True
    
    async def unregister_device(self, device_id: str) -> bool:
        """注销设备"""
        async with self.device_lock:
            if device_id in self.devices:
                del self.devices[device_id]
                self.available_devices.discard(device_id)
                self.busy_devices.discard(device_id)
                logger.info(f"❌ 设备已注销: {device_id}")
                return True
            return False
    
    async def acquire_device(
        self,
        platform: Optional[str] = None,
        capabilities: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """
        获取可用设备
        
        Args:
            platform: 平台类型（可选）
            capabilities: 设备能力要求（可选）
            
        Returns:
            设备ID，如果没有可用设备则返回None
        """
        async with self.device_lock:
            # 筛选可用设备
            candidates = []
            for device_id in self.available_devices:
                device = self.devices.get(device_id)
                if not device:
                    continue
                
                # 平台匹配
                if platform and device.get('platform') != platform:
                    continue
                
                # 能力匹配
                if capabilities:
                    device_caps = device.get('capabilities', {})
                    if not all(
                        device_caps.get(k) == v
                        for k, v in capabilities.items()
                    ):
                        continue
                
                candidates.append(device_id)
            
            if candidates:
                device_id = candidates[0]  # 简单选择第一个
                self.available_devices.remove(device_id)
                self.busy_devices.add(device_id)
                self.devices[device_id]['status'] = 'busy'
                logger.info(f"🔒 设备已占用: {device_id}")
                return device_id
            
            return None
    
    async def release_device(self, device_id: str) -> bool:
        """释放设备"""
        async with self.device_lock:
            if device_id in self.busy_devices:
                self.busy_devices.remove(device_id)
                self.available_devices.add(device_id)
                if device_id in self.devices:
                    self.devices[device_id]['status'] = 'available'
                logger.info(f"🔓 设备已释放: {device_id}")
                return True
            return False
    
    async def get_device_info(self, device_id: str) -> Optional[Dict[str, Any]]:
        """获取设备信息"""
        return self.devices.get(device_id)
    
    async def list_devices(
        self,
        platform: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """列出设备"""
        devices = []
        for device_id, device_info in self.devices.items():
            if platform and device_info.get('platform') != platform:
                continue
            if status and device_info.get('status') != status:
                continue
            devices.append({
                'device_id': device_id,
                **device_info
            })
        return devices


class TestScheduler:
    """
    测试调度器
    借鉴示例代码：测试用例分配策略
    """
    
    def __init__(self, device_pool: DevicePool):
        """
        初始化测试调度器
        
        Args:
            device_pool: 设备池
        """
        self.device_pool = device_pool
    
    async def schedule_tests(
        self,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        调度测试用例
        
        Args:
            test_cases: 测试用例列表
            execution_config: 执行配置
            
        Returns:
            调度结果
        """
        logger.info(f"📋 开始调度 {len(test_cases)} 个测试用例...")
        
        strategy = execution_config.get('allocation_strategy', 'round_robin')
        
        if strategy == 'round_robin':
            assignments = await self._round_robin_allocation(test_cases, execution_config)
        elif strategy == 'load_balanced':
            assignments = await self._load_balanced_allocation(test_cases, execution_config)
        elif strategy == 'priority_based':
            assignments = await self._priority_based_allocation(test_cases, execution_config)
        else:
            assignments = await self._round_robin_allocation(test_cases, execution_config)
        
        return {
            'assignments': assignments,
            'total_tests': len(test_cases),
            'total_devices': len(assignments)
        }
    
    async def _round_robin_allocation(
        self,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """轮询分配策略"""
        assignments = {}
        available_devices = await self.device_pool.list_devices(
            platform=execution_config.get('platform'),
            status='available'
        )
        
        if not available_devices:
            logger.warning("⚠️ 没有可用设备")
            return {}
        
        device_index = 0
        for test_case in test_cases:
            device_id = available_devices[device_index % len(available_devices)]['device_id']
            
            if device_id not in assignments:
                assignments[device_id] = []
            
            assignments[device_id].append(test_case)
            device_index += 1
        
        return assignments
    
    async def _load_balanced_allocation(
        self,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """负载均衡分配策略"""
        assignments = {}
        available_devices = await self.device_pool.list_devices(
            platform=execution_config.get('platform'),
            status='available'
        )
        
        if not available_devices:
            return {}
        
        # 按设备负载排序
        device_loads = [
            {
                'device_id': d['device_id'],
                'load': len(assignments.get(d['device_id'], []))
            }
            for d in available_devices
        ]
        
        for test_case in test_cases:
            # 选择负载最小的设备
            device_loads.sort(key=lambda x: x['load'])
            device_id = device_loads[0]['device_id']
            
            if device_id not in assignments:
                assignments[device_id] = []
            
            assignments[device_id].append(test_case)
            device_loads[0]['load'] += 1
        
        return assignments
    
    async def _priority_based_allocation(
        self,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """基于优先级的分配策略"""
        # 按优先级排序
        sorted_tests = sorted(
            test_cases,
            key=lambda x: x.get('priority', 0),
            reverse=True
        )
        
        # 使用负载均衡策略分配
        return await self._load_balanced_allocation(sorted_tests, execution_config)


class DistributedTestExecutor:
    """
    分布式测试执行器
    借鉴示例代码：并行执行、资源管理
    """
    
    def __init__(self, device_pool: Optional[DevicePool] = None):
        """
        初始化分布式测试执行器
        
        Args:
            device_pool: 设备池（可选）
        """
        self.device_pool = device_pool or DevicePool()
        self.scheduler = TestScheduler(self.device_pool)
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.execution_history = []
    
    async def execute_distributed_tests(
        self,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any],
        test_executor: Callable
    ) -> Dict[str, Any]:
        """
        执行分布式测试
        
        Args:
            test_cases: 测试用例列表
            execution_config: 执行配置
            test_executor: 测试执行函数
            
        Returns:
            执行结果
        """
        logger.info(f"🚀 开始分布式测试执行，共 {len(test_cases)} 个测试用例")
        
        start_time = datetime.now()
        
        # 1. 调度测试用例
        schedule_result = await self.scheduler.schedule_tests(test_cases, execution_config)
        assignments = schedule_result['assignments']
        
        if not assignments:
            return {
                'success': False,
                'error': '没有可用设备或无法分配测试用例',
                'test_results': []
            }
        
        # 2. 并行执行
        execution_results = await self._execute_on_resources(
            assignments, execution_config, test_executor
        )
        
        # 3. 汇总结果
        total_tests = len(test_cases)
        passed_tests = sum(1 for r in execution_results if r.get('success', False))
        failed_tests = total_tests - passed_tests
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        result = {
            'success': failed_tests == 0,
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'success_rate': passed_tests / total_tests if total_tests > 0 else 0,
            'execution_time': execution_time,
            'resource_results': execution_results,
            'schedule_info': schedule_result
        }
        
        self.execution_history.append(result)
        logger.info(f"✅ 分布式测试执行完成: {passed_tests}/{total_tests} 通过")
        
        return result
    
    async def _execute_on_resources(
        self,
        assignments: Dict[str, List[Dict[str, Any]]],
        execution_config: Dict[str, Any],
        test_executor: Callable
    ) -> List[Dict[str, Any]]:
        """在资源上执行测试"""
        all_results = []
        
        # 为每个设备创建执行任务
        tasks = []
        for device_id, test_cases in assignments.items():
            task = self._execute_on_resource(
                device_id, test_cases, execution_config, test_executor
            )
            tasks.append(task)
        
        # 并行执行所有任务
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"执行异常: {result}")
                all_results.append({
                    'success': False,
                    'error': str(result),
                    'test_results': []
                })
            else:
                all_results.append(result)
        
        return all_results
    
    async def _execute_on_resource(
        self,
        device_id: str,
        test_cases: List[Dict[str, Any]],
        execution_config: Dict[str, Any],
        test_executor: Callable
    ) -> Dict[str, Any]:
        """在特定资源上执行测试"""
        logger.info(f"📱 在设备 {device_id} 上执行 {len(test_cases)} 个测试用例")
        
        # 获取设备
        device = await self.device_pool.acquire_device()
        if not device:
            return {
                'resource_id': device_id,
                'success': False,
                'error': '无法获取设备',
                'test_results': []
            }
        
        try:
            test_results = []
            
            for test_case in test_cases:
                try:
                    # 执行测试用例
                    result = await test_executor(test_case, execution_config, device_id)
                    test_results.append(result)
                except Exception as e:
                    logger.error(f"测试用例执行失败: {e}")
                    test_results.append({
                        'name': test_case.get('name', '未知'),
                        'success': False,
                        'error': str(e)
                    })
            
            passed = sum(1 for r in test_results if r.get('success', False))
            
            return {
                'resource_id': device_id,
                'success': passed == len(test_results),
                'total_tests': len(test_results),
                'passed_tests': passed,
                'success_rate': passed / len(test_results) if test_results else 0,
                'test_results': test_results
            }
            
        finally:
            # 释放设备
            await self.device_pool.release_device(device_id)
    
    async def register_device(
        self,
        device_id: str,
        device_info: Dict[str, Any]
    ) -> bool:
        """注册设备"""
        return await self.device_pool.register_device(device_id, device_info)
    
    async def list_devices(
        self,
        platform: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """列出设备"""
        return await self.device_pool.list_devices(platform, status)


# 创建全局实例
distributed_test_executor = DistributedTestExecutor()













