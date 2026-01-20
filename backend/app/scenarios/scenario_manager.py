"""
场景测试套件管理器
管理和组织场景化测试用例
"""
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger


class ScenarioManager:
    """场景管理器"""
    
    def __init__(self):
        """初始化场景管理器"""
        pass
    
    async def create_scenario_suite(
        self,
        scenario_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建场景测试套件
        
        Args:
            scenario_config: 场景配置
            
        Returns:
            场景套件
        """
        logger.info(f"Creating scenario suite: {scenario_config.get('name')}")
        
        suite = {
            'id': str(uuid.uuid4()),
            'name': scenario_config['name'],
            'description': scenario_config.get('description', ''),
            'platform': scenario_config['platform'],
            'test_cases': [],
            'execution_order': [],
            'data_dependencies': {},
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat()
        }
        
        try:
            # 组织测试用例
            for case_config in scenario_config.get('test_cases', []):
                test_case = await self._create_scenario_test_case(case_config)
                suite['test_cases'].append(test_case)
            
            # 确定执行顺序
            suite['execution_order'] = self._determine_execution_order(
                suite['test_cases']
            )
            
            # 分析数据依赖
            suite['data_dependencies'] = self._analyze_data_dependencies(
                suite['test_cases']
            )
            
            logger.info(f"Created scenario suite with {len(suite['test_cases'])} test cases")
            
        except Exception as e:
            logger.error(f"Failed to create scenario suite: {e}")
            suite['error'] = str(e)
        
        return suite
    
    async def _create_scenario_test_case(
        self,
        case_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建场景测试用例
        
        Args:
            case_config: 用例配置
            
        Returns:
            测试用例
        """
        test_case = {
            'id': str(uuid.uuid4()),
            'name': case_config['name'],
            'description': case_config.get('description', ''),
            'type': case_config.get('type', 'functional'),
            'priority': case_config.get('priority', 'medium'),
            'dependencies': case_config.get('dependencies', []),
            'script_content': case_config.get('script_content', ''),
            'data_config': case_config.get('data_config', {}),
            'created_at': datetime.now().isoformat()
        }
        
        return test_case
    
    def _determine_execution_order(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> List[str]:
        """
        确定执行顺序（基于依赖关系）
        
        Args:
            test_cases: 测试用例列表
            
        Returns:
            执行顺序（用例ID列表）
        """
        # 构建依赖图
        dependency_graph = {}
        for case in test_cases:
            dependency_graph[case['id']] = case.get('dependencies', [])
        
        # 拓扑排序
        execution_order = []
        visited = set()
        
        def visit(case_id):
            if case_id in visited:
                return
            
            visited.add(case_id)
            
            # 先访问依赖
            for dep_id in dependency_graph.get(case_id, []):
                if dep_id in dependency_graph:
                    visit(dep_id)
            
            execution_order.append(case_id)
        
        # 访问所有用例
        for case_id in dependency_graph.keys():
            visit(case_id)
        
        return execution_order
    
    def _analyze_data_dependencies(
        self,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, List[str]]:
        """
        分析数据依赖关系
        
        Args:
            test_cases: 测试用例列表
            
        Returns:
            数据依赖映射
        """
        data_dependencies = {}
        
        for case in test_cases:
            case_id = case['id']
            dependencies = []
            
            # 分析脚本中的数据引用
            script = case.get('script_content', '')
            
            # 查找其他用例的数据引用
            for other_case in test_cases:
                if other_case['id'] != case_id:
                    # 简单的字符串匹配
                    if other_case['name'] in script:
                        dependencies.append(other_case['id'])
            
            if dependencies:
                data_dependencies[case_id] = dependencies
        
        return data_dependencies
    
    async def generate_scenario_script(
        self,
        scenario_suite: Dict[str, Any]
    ) -> str:
        """
        生成场景测试脚本
        
        Args:
            scenario_suite: 场景套件
            
        Returns:
            完整的测试脚本
        """
        script_components = []
        
        # 1. 添加公共配置
        script_components.append(self._generate_common_config(scenario_suite))
        
        # 2. 添加共享的fixture
        script_components.append(self._generate_shared_fixtures(scenario_suite))
        
        # 3. 按顺序添加测试用例
        for case_id in scenario_suite['execution_order']:
            test_case = next(
                (c for c in scenario_suite['test_cases'] if c['id'] == case_id),
                None
            )
            
            if test_case and test_case.get('script_content'):
                # 添加用例注释
                script_components.append(f"\n# Test Case: {test_case['name']}")
                script_components.append(f"# Description: {test_case.get('description', '')}")
                script_components.append(test_case['script_content'])
        
        # 4. 添加清理代码
        script_components.append(self._generate_cleanup_code())
        
        return '\n\n'.join(script_components)
    
    def _generate_common_config(
        self,
        scenario_suite: Dict[str, Any]
    ) -> str:
        """生成公共配置"""
        platform = scenario_suite['platform']
        
        config = f'''"""
场景测试套件: {scenario_suite['name']}
描述: {scenario_suite.get('description', '')}
平台: {platform}
创建时间: {scenario_suite['created_at']}
"""
import pytest
import allure
from datetime import datetime

# 场景配置
SCENARIO_NAME = "{scenario_suite['name']}"
PLATFORM = "{platform}"
'''
        
        # 添加平台特定的导入
        if platform == 'web':
            config += '''
from playwright.sync_api import Page, expect
'''
        elif platform in ['android', 'ios']:
            config += '''
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
'''
        
        return config
    
    def _generate_shared_fixtures(
        self,
        scenario_suite: Dict[str, Any]
    ) -> str:
        """生成共享的fixture"""
        platform = scenario_suite['platform']
        
        if platform == 'web':
            return '''
@pytest.fixture(scope="module")
def browser_context(browser):
    """浏览器上下文"""
    context = browser.new_context()
    yield context
    context.close()

@pytest.fixture(scope="function")
def page(browser_context):
    """页面对象"""
    page = browser_context.new_page()
    yield page
    page.close()
'''
        elif platform in ['android', 'ios']:
            return '''
@pytest.fixture(scope="module")
def driver():
    """移动端driver"""
    desired_caps = {
        'platformName': '{}',
        'deviceName': 'Test Device',
        'automationName': 'UiAutomator2' if '{}' == 'android' else 'XCUITest',
        'noReset': True
    }
    
    driver = webdriver.Remote('http://localhost:4723/wd/hub', desired_caps)
    yield driver
    driver.quit()
'''.format(platform.capitalize(), platform)
        
        return ''
    
    def _generate_cleanup_code(self) -> str:
        """生成清理代码"""
        return '''
@pytest.fixture(scope="module", autouse=True)
def cleanup():
    """清理资源"""
    yield
    # 清理操作
    print("\\nScenario suite execution completed")
'''


# 创建全局实例
scenario_manager = ScenarioManager()

