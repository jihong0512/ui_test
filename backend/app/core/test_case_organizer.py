"""
测试用例组织和编排系统
借鉴示例代码：测试用例组织策略、依赖关系分析、场景管理、端到端场景创建
"""
import asyncio
import json
from typing import Dict, Any, List, Optional, Set
from datetime import datetime
from loguru import logger
from collections import defaultdict

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class DependencyAnalyzer:
    """
    依赖关系分析器
    借鉴示例代码：依赖关系分析
    """
    
    def __init__(self, llm_client=None):
        """
        初始化依赖分析器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.dependency_graph = {}  # test_case_id -> [dependencies]
    
    async def analyze_dependencies(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分析测试用例依赖关系
        
        Args:
            test_cases: 测试用例列表
            
        Returns:
            依赖关系分析结果
        """
        logger.info(f"🔍 分析 {len(test_cases)} 个测试用例的依赖关系...")
        
        dependencies = {}
        
        for test_case in test_cases:
            test_id = test_case.get('id') or test_case.get('name')
            if not test_id:
                continue
            
            # 分析依赖
            deps = await self._extract_dependencies(test_case)
            dependencies[test_id] = deps
        
        # 构建依赖图
        dependency_graph = self._build_dependency_graph(dependencies)
        
        # 检测循环依赖
        cycles = self._detect_cycles(dependency_graph)
        
        # 拓扑排序
        execution_order = self._topological_sort(dependency_graph)
        
        return {
            'dependencies': dependencies,
            'dependency_graph': dependency_graph,
            'cycles': cycles,
            'execution_order': execution_order,
            'has_cycles': len(cycles) > 0
        }
    
    async def _extract_dependencies(
        self,
        test_case: Dict[str, Any]
    ) -> List[str]:
        """提取测试用例依赖"""
        deps = []
        
        # 从描述中提取依赖
        description = test_case.get('description', '')
        script_content = test_case.get('script_content', '')
        
        # 使用LLM分析依赖
        if self.llm:
            llm_deps = await self._llm_analyze_dependencies(test_case)
            deps.extend(llm_deps)
        
        # 从脚本中提取依赖（简单模式匹配）
        if 'depends_on' in script_content.lower():
            # 尝试提取依赖信息
            pass
        
        # 从元数据中提取
        metadata = test_case.get('metadata', {})
        if 'depends_on' in metadata:
            deps.extend(metadata['depends_on'])
        
        return list(set(deps))  # 去重
    
    async def _llm_analyze_dependencies(
        self,
        test_case: Dict[str, Any]
    ) -> List[str]:
        """使用LLM分析依赖"""
        if not self.llm:
            return []
        
        prompt = f"""
        分析以下测试用例的依赖关系：
        
        测试用例名称: {test_case.get('name', '')}
        描述: {test_case.get('description', '')}
        脚本内容: {test_case.get('script_content', '')[:500]}
        
        请识别：
        1. 该测试用例依赖哪些其他测试用例或功能
        2. 执行顺序要求
        
        返回JSON格式：
        {{
            "dependencies": ["测试用例1", "测试用例2"],
            "reason": "依赖原因"
        }}
        """
        
        try:
            response = self.llm.analyze_image("", prompt)
            if isinstance(response, dict):
                content = response.get('content', {})
                if isinstance(content, dict):
                    return content.get('dependencies', [])
            return []
        except Exception as e:
            logger.error(f"LLM依赖分析失败: {e}")
            return []
    
    def _build_dependency_graph(
        self,
        dependencies: Dict[str, List[str]]
    ) -> Dict[str, List[str]]:
        """构建依赖图"""
        graph = defaultdict(list)
        
        for test_id, deps in dependencies.items():
            for dep in deps:
                graph[test_id].append(dep)
        
        return dict(graph)
    
    def _detect_cycles(
        self,
        graph: Dict[str, List[str]]
    ) -> List[List[str]]:
        """检测循环依赖"""
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs(node, path):
            if node in rec_stack:
                # 找到循环
                cycle_start = path.index(node)
                cycle = path[cycle_start:] + [node]
                cycles.append(cycle)
                return
            
            if node in visited:
                return
            
            visited.add(node)
            rec_stack.add(node)
            
            for neighbor in graph.get(node, []):
                dfs(neighbor, path + [node])
            
            rec_stack.remove(node)
        
        for node in graph:
            if node not in visited:
                dfs(node, [])
        
        return cycles
    
    def _topological_sort(
        self,
        graph: Dict[str, List[str]]
    ) -> List[str]:
        """拓扑排序"""
        in_degree = defaultdict(int)
        
        # 计算入度
        for node in graph:
            in_degree[node] = 0
        
        for node, deps in graph.items():
            for dep in deps:
                in_degree[dep] = in_degree.get(dep, 0) + 1
        
        # 拓扑排序
        queue = [node for node in graph if in_degree[node] == 0]
        result = []
        
        while queue:
            node = queue.pop(0)
            result.append(node)
            
            for neighbor in graph.get(node, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # 添加没有依赖的节点
        all_nodes = set(graph.keys())
        for node in graph.values():
            all_nodes.update(node)
        
        for node in all_nodes:
            if node not in result:
                result.append(node)
        
        return result


class ScenarioManager:
    """
    场景管理器
    借鉴示例代码：场景管理、端到端场景创建
    """
    
    def __init__(self, llm_client=None):
        """
        初始化场景管理器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.scenarios = {}
    
    async def create_end_to_end_scenario(
        self,
        test_cases: List[Dict[str, Any]],
        scenario_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建端到端场景
        
        Args:
            test_cases: 测试用例列表
            scenario_config: 场景配置
            
        Returns:
            场景定义
        """
        logger.info("🎬 创建端到端场景...")
        
        scenario_name = scenario_config.get('name', f'场景_{datetime.now().strftime("%Y%m%d_%H%M%S")}')
        
        # 组织测试用例
        organized_tests = await self._organize_test_cases(test_cases, scenario_config)
        
        # 创建场景
        scenario = {
            'name': scenario_name,
            'description': scenario_config.get('description', ''),
            'test_cases': organized_tests,
            'execution_order': organized_tests,
            'created_at': datetime.now().isoformat(),
            'config': scenario_config
        }
        
        self.scenarios[scenario_name] = scenario
        
        logger.info(f"✅ 场景创建完成: {scenario_name}，包含 {len(organized_tests)} 个测试用例")
        
        return scenario
    
    async def _organize_test_cases(
        self,
        test_cases: List[Dict[str, Any]],
        scenario_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """组织测试用例"""
        # 分析依赖关系
        dependency_analyzer = DependencyAnalyzer(self.llm)
        dep_analysis = await dependency_analyzer.analyze_dependencies(test_cases)
        
        # 按执行顺序排序
        execution_order = dep_analysis.get('execution_order', [])
        
        # 创建测试用例映射
        test_case_map = {
            (tc.get('id') or tc.get('name')): tc
            for tc in test_cases
        }
        
        # 按顺序组织
        organized = []
        for test_id in execution_order:
            if test_id in test_case_map:
                organized.append(test_case_map[test_id])
        
        # 添加没有依赖关系的测试用例
        for test_case in test_cases:
            test_id = test_case.get('id') or test_case.get('name')
            if test_id not in execution_order:
                organized.append(test_case)
        
        return organized
    
    async def get_scenario(self, scenario_name: str) -> Optional[Dict[str, Any]]:
        """获取场景"""
        return self.scenarios.get(scenario_name)
    
    async def list_scenarios(self) -> List[Dict[str, Any]]:
        """列出所有场景"""
        return list(self.scenarios.values())


class TestCaseOrganizer:
    """
    测试用例组织器
    借鉴示例代码：测试用例组织策略
    """
    
    def __init__(self, llm_client=None):
        """
        初始化测试用例组织器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.scenario_manager = ScenarioManager(llm_client)
        self.dependency_analyzer = DependencyAnalyzer(llm_client)
    
    async def organize_generated_test_cases(
        self,
        test_cases: List[Dict[str, Any]],
        organization_strategy: str = 'functional'
    ) -> Dict[str, Any]:
        """
        组织生成的测试用例
        
        Args:
            test_cases: 测试用例列表
            organization_strategy: 组织策略
            
        Returns:
            组织结果
        """
        logger.info(f"📋 使用策略 '{organization_strategy}' 组织 {len(test_cases)} 个测试用例...")
        
        if organization_strategy == 'functional':
            organized = await self._organize_by_function(test_cases)
        elif organization_strategy == 'user_flow':
            organized = await self._organize_by_user_flow(test_cases)
        elif organization_strategy == 'risk':
            organized = await self._organize_by_risk(test_cases)
        elif organization_strategy == 'page':
            organized = await self._organize_by_page(test_cases)
        elif organization_strategy == 'llm_smart':
            organized = await self._organize_by_llm_smart(test_cases)
        else:
            organized = await self._organize_by_function(test_cases)
        
        # 分析依赖关系
        dep_analysis = await self.dependency_analyzer.analyze_dependencies(test_cases)
        
        return {
            'organization_strategy': organization_strategy,
            'organized_groups': organized,
            'dependency_analysis': dep_analysis,
            'total_tests': len(test_cases),
            'group_count': len(organized)
        }
    
    async def _organize_by_function(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """按功能组织"""
        groups = defaultdict(list)
        
        for test_case in test_cases:
            # 从名称或描述中提取功能
            name = test_case.get('name', '')
            description = test_case.get('description', '')
            
            # 简单提取功能关键词
            function = '其他'
            if '登录' in name or 'login' in name.lower():
                function = '登录'
            elif '注册' in name or 'register' in name.lower():
                function = '注册'
            elif '搜索' in name or 'search' in name.lower():
                function = '搜索'
            elif '购物' in name or 'cart' in name.lower() or 'purchase' in name.lower():
                function = '购物'
            else:
                # 使用LLM提取功能
                if self.llm:
                    function = await self._llm_extract_function(test_case)
            
            groups[function].append(test_case)
        
        return dict(groups)
    
    async def _organize_by_user_flow(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """按用户流程组织"""
        groups = defaultdict(list)
        
        for test_case in test_cases:
            # 识别用户流程
            flow = '其他流程'
            if self.llm:
                flow = await self._llm_identify_user_flow(test_case)
            
            groups[flow].append(test_case)
        
        return dict(groups)
    
    async def _organize_by_risk(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """按风险组织"""
        groups = {
            '高风险': [],
            '中风险': [],
            '低风险': []
        }
        
        for test_case in test_cases:
            # 评估风险
            risk = '中风险'
            if self.llm:
                risk = await self._llm_assess_risk(test_case)
            
            if risk in groups:
                groups[risk].append(test_case)
            else:
                groups['中风险'].append(test_case)
        
        return groups
    
    async def _organize_by_page(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """按页面组织"""
        groups = defaultdict(list)
        
        for test_case in test_cases:
            # 提取页面信息
            page = '其他页面'
            script = test_case.get('script_content', '')
            
            if 'home' in script.lower() or '首页' in script:
                page = '首页'
            elif 'login' in script.lower() or '登录' in script:
                page = '登录页'
            elif 'product' in script.lower() or '商品' in script:
                page = '商品页'
            else:
                if self.llm:
                    page = await self._llm_extract_page(test_case)
            
            groups[page].append(test_case)
        
        return dict(groups)
    
    async def _organize_by_llm_smart(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """使用LLM智能组织"""
        if not self.llm:
            return await self._organize_by_function(test_cases)
        
        prompt = f"""
        智能组织以下测试用例：
        
        测试用例列表:
        {json.dumps([{'name': tc.get('name'), 'description': tc.get('description', '')[:100]} for tc in test_cases], ensure_ascii=False, indent=2)}
        
        请将这些测试用例组织成合理的分组，考虑：
        1. 功能相关性
        2. 执行顺序
        3. 依赖关系
        4. 业务逻辑
        
        返回JSON格式：
        {{
            "groups": {{
                "组名1": ["测试用例1", "测试用例2"],
                "组名2": ["测试用例3"]
            }},
            "reasoning": "组织原因"
        }}
        """
        
        try:
            response = self.llm.analyze_image("", prompt)
            if isinstance(response, dict):
                content = response.get('content', {})
                if isinstance(content, dict):
                    groups = content.get('groups', {})
                    # 将组名映射回测试用例对象
                    organized = defaultdict(list)
                    test_case_map = {tc.get('name'): tc for tc in test_cases}
                    
                    for group_name, test_names in groups.items():
                        for test_name in test_names:
                            if test_name in test_case_map:
                                organized[group_name].append(test_case_map[test_name])
                    
                    return dict(organized)
        except Exception as e:
            logger.error(f"LLM智能组织失败: {e}")
        
        return await self._organize_by_function(test_cases)
    
    async def _llm_extract_function(self, test_case: Dict[str, Any]) -> str:
        """使用LLM提取功能"""
        # 简化实现
        return '其他'
    
    async def _llm_identify_user_flow(self, test_case: Dict[str, Any]) -> str:
        """使用LLM识别用户流程"""
        return '其他流程'
    
    async def _llm_assess_risk(self, test_case: Dict[str, Any]) -> str:
        """使用LLM评估风险"""
        return '中风险'
    
    async def _llm_extract_page(self, test_case: Dict[str, Any]) -> str:
        """使用LLM提取页面"""
        return '其他页面'


# 创建全局实例
test_case_organizer = TestCaseOrganizer()
dependency_analyzer = DependencyAnalyzer()
scenario_manager = ScenarioManager()

