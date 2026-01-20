"""
场景编排和执行引擎
借鉴示例代码：场景编排、执行计划制定、场景执行、结果汇总
"""
import asyncio
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from loguru import logger

from app.core.test_case_organizer import scenario_manager, dependency_analyzer
from app.core.retry_manager import retry_manager, result_aggregator
from app.core.home_page_recovery import home_page_recovery


class ExecutionPlanner:
    """
    执行计划制定器
    借鉴示例代码：执行计划制定
    """
    
    def __init__(self):
        """初始化执行计划制定器"""
        self.plans = {}
    
    async def create_execution_plan(
        self,
        scenarios: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建执行计划
        
        Args:
            scenarios: 场景列表
            execution_config: 执行配置
            
        Returns:
            执行计划
        """
        logger.info(f"📋 创建执行计划，包含 {len(scenarios)} 个场景...")
        
        plan_id = f"plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # 分析场景依赖
        scenario_deps = await self._analyze_scenario_dependencies(scenarios)
        
        # 确定执行顺序
        execution_order = await self._determine_execution_order(
            scenarios, scenario_deps, execution_config
        )
        
        # 分配资源
        resource_allocation = await self._allocate_resources(
            scenarios, execution_config
        )
        
        plan = {
            'plan_id': plan_id,
            'scenarios': scenarios,
            'execution_order': execution_order,
            'resource_allocation': resource_allocation,
            'execution_config': execution_config,
            'created_at': datetime.now().isoformat(),
            'status': 'pending'
        }
        
        self.plans[plan_id] = plan
        
        logger.info(f"✅ 执行计划创建完成: {plan_id}")
        
        return plan
    
    async def _analyze_scenario_dependencies(
        self,
        scenarios: List[Dict[str, Any]]
    ) -> Dict[str, List[str]]:
        """分析场景依赖"""
        dependencies = {}
        
        for scenario in scenarios:
            scenario_name = scenario.get('name')
            deps = []
            
            # 从场景配置中提取依赖
            config = scenario.get('config', {})
            if 'depends_on' in config:
                deps = config['depends_on']
            
            dependencies[scenario_name] = deps
        
        return dependencies
    
    async def _determine_execution_order(
        self,
        scenarios: List[Dict[str, Any]],
        dependencies: Dict[str, List[str]],
        execution_config: Dict[str, Any]
    ) -> List[str]:
        """确定执行顺序"""
        execution_mode = execution_config.get('execution_mode', 'sequential')
        
        if execution_mode == 'parallel':
            # 并行执行：返回所有场景（无顺序要求）
            return [s.get('name') for s in scenarios]
        
        elif execution_mode == 'dependency_based':
            # 基于依赖的执行顺序
            return self._topological_sort_scenarios(scenarios, dependencies)
        
        else:
            # 顺序执行：按场景列表顺序
            return [s.get('name') for s in scenarios]
    
    def _topological_sort_scenarios(
        self,
        scenarios: List[Dict[str, Any]],
        dependencies: Dict[str, List[str]]
    ) -> List[str]:
        """拓扑排序场景"""
        from collections import defaultdict
        
        graph = defaultdict(list)
        in_degree = defaultdict(int)
        
        scenario_names = [s.get('name') for s in scenarios]
        
        # 构建图
        for scenario_name in scenario_names:
            in_degree[scenario_name] = 0
        
        for scenario_name, deps in dependencies.items():
            for dep in deps:
                if dep in scenario_names:
                    graph[dep].append(scenario_name)
                    in_degree[scenario_name] += 1
        
        # 拓扑排序
        queue = [name for name in scenario_names if in_degree[name] == 0]
        result = []
        
        while queue:
            node = queue.pop(0)
            result.append(node)
            
            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # 添加没有依赖的场景
        for scenario_name in scenario_names:
            if scenario_name not in result:
                result.append(scenario_name)
        
        return result
    
    async def _allocate_resources(
        self,
        scenarios: List[Dict[str, Any]],
        execution_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """分配资源"""
        # 简化实现：每个场景分配一个资源
        allocation = {}
        
        for scenario in scenarios:
            scenario_name = scenario.get('name')
            allocation[scenario_name] = {
                'resource_id': f"resource_{scenario_name}",
                'platform': scenario.get('config', {}).get('platform', 'web')
            }
        
        return allocation


class ScenarioOrchestrationEngine:
    """
    场景编排和执行引擎
    借鉴示例代码：场景编排和执行
    """
    
    def __init__(self):
        """初始化场景编排引擎"""
        self.execution_planner = ExecutionPlanner()
        self.execution_history = []
    
    async def orchestrate_test_execution(
        self,
        scenarios: List[Dict[str, Any]],
        execution_config: Dict[str, Any],
        scenario_executor: Callable
    ) -> Dict[str, Any]:
        """
        编排和执行测试场景
        
        Args:
            scenarios: 场景列表
            execution_config: 执行配置
            scenario_executor: 场景执行函数
            
        Returns:
            执行结果
        """
        logger.info(f"🎬 开始场景编排和执行，共 {len(scenarios)} 个场景")
        
        start_time = datetime.now()
        
        # 1. 创建执行计划
        execution_plan = await self.execution_planner.create_execution_plan(
            scenarios, execution_config
        )
        
        # 2. 执行场景
        execution_results = await self._execute_scenarios_by_plan(
            execution_plan, scenario_executor
        )
        
        # 3. 汇总结果
        consolidated_results = await result_aggregator.consolidate_results(
            execution_results,
            execution_plan.get('resource_allocation', {})
        )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        result = {
            'success': consolidated_results.get('overall_success', False),
            'execution_plan': execution_plan,
            'execution_results': execution_results,
            'consolidated_results': consolidated_results,
            'execution_time': execution_time,
            'timestamp': datetime.now().isoformat()
        }
        
        self.execution_history.append(result)
        
        logger.info(f"✅ 场景编排和执行完成，耗时 {execution_time:.2f} 秒")
        
        return result
    
    async def _execute_scenarios_by_plan(
        self,
        execution_plan: Dict[str, Any],
        scenario_executor: Callable
    ) -> List[Dict[str, Any]]:
        """按计划执行场景"""
        execution_order = execution_plan.get('execution_order', [])
        scenarios = execution_plan.get('scenarios', [])
        execution_config = execution_plan.get('execution_config', {})
        execution_mode = execution_config.get('execution_mode', 'sequential')
        
        # 创建场景映射
        scenario_map = {s.get('name'): s for s in scenarios}
        
        if execution_mode == 'parallel':
            # 并行执行
            tasks = []
            for scenario_name in execution_order:
                if scenario_name in scenario_map:
                    scenario = scenario_map[scenario_name]
                    task = self._execute_single_scenario(
                        scenario, execution_config, scenario_executor
                    )
                    tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            execution_results = []
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"场景执行异常: {result}")
                    execution_results.append({
                        'success': False,
                        'error': str(result)
                    })
                else:
                    execution_results.append(result)
            
            return execution_results
        
        else:
            # 顺序执行
            execution_results = []
            for scenario_name in execution_order:
                if scenario_name in scenario_map:
                    scenario = scenario_map[scenario_name]
                    result = await self._execute_single_scenario(
                        scenario, execution_config, scenario_executor
                    )
                    execution_results.append(result)
            
            return execution_results
    
    async def _execute_single_scenario(
        self,
        scenario: Dict[str, Any],
        execution_config: Dict[str, Any],
        scenario_executor: Callable
    ) -> Dict[str, Any]:
        """执行单个场景"""
        scenario_name = scenario.get('name', '未知场景')
        logger.info(f"🎯 执行场景: {scenario_name}")
        
        try:
            # 使用重试管理器执行
            result = await retry_manager.execute_with_retry(
                test_executor=scenario_executor,
                test_case=scenario,
                execution_config=execution_config,
                max_retries=execution_config.get('max_retries', 3)
            )
            
            result['scenario_name'] = scenario_name
            return result
            
        except Exception as e:
            logger.error(f"场景执行失败: {e}")
            return {
                'scenario_name': scenario_name,
                'success': False,
                'error': str(e)
            }
    
    async def create_scenario_from_test_cases(
        self,
        test_cases: List[Dict[str, Any]],
        scenario_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        从测试用例创建场景
        
        Args:
            test_cases: 测试用例列表
            scenario_config: 场景配置
            
        Returns:
            场景定义
        """
        return await scenario_manager.create_end_to_end_scenario(
            test_cases, scenario_config
        )
    
    async def get_execution_history(
        self,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """获取执行历史"""
        return self.execution_history[-limit:]


# 创建全局实例
scenario_orchestration_engine = ScenarioOrchestrationEngine()













