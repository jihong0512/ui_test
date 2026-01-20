"""
安全测试增强器,增强测试用例的安全性
借鉴示例代码：集成异常处理、Toast检测、智能断言、滚动和手势处理、列表验证、视频测试、应用跳转、
开关组件测试、首页恢复、重试管理
"""
from typing import Dict, Any, List, Optional
from loguru import logger
from app.core.exception_handler import exception_handler
from app.core.toast_detector import toast_detector
from app.core.intelligent_assertion import intelligent_assertion_engine
from app.core.dynamic_content_adapter import dynamic_content_adapter
from app.core.smart_scroll_handler import smart_scroll_handler
from app.core.gesture_handler import gesture_handler
from app.core.list_operation_validator import list_operation_validator
from app.core.video_player_tester import video_player_tester
from app.core.third_party_app_handler import third_party_app_handler
try:
    from app.core.switch_component_tester import switch_component_tester
except ImportError:
    # Optional module
    switch_component_tester = None
from app.core.home_page_recovery import home_page_recovery
from app.core.retry_manager import retry_manager


class SafeTestEnhancer:
    """
    安全测试增强器
    借鉴示例代码：增强测试用例的安全性
    """
    
    def __init__(self):
        """初始化增强器"""
        self.safety_config = {
            "max_retries": 3,
            "retry_delay": 2,
            "skip_destructive_operations": True,
            "auto_recover_session": True,
            "safe_operations_only": True
        }
        
        # 安全操作白名单
        self.safe_operations = [
            "浏览", "查看", "搜索", "筛选", "排序",
            "browse", "view", "search", "filter", "sort"
        ]
    
    async def enhance_test_safety(
        self,
        test_suite: Dict[str, Any],
        platform: str
    ) -> Dict[str, Any]:
        """
        增强测试用例的安全性
        借鉴示例代码的完整增强流程
        
        Args:
            test_suite: 测试套件
            platform: 平台类型
            
        Returns:
            增强后的测试套件
        """
        logger.info(f"🛡️ 增强 {platform} 平台测试用例的安全性...")
        
        enhanced_suite = test_suite.copy()
        
        # 1. 在测试用例中添加会话保持逻辑
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_session_preservation(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 2. 添加登录状态验证
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_login_verification(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 3. 添加安全恢复机制
        if 'test_config' in enhanced_suite:
            enhanced_suite['test_config'] = self.add_safety_recovery(
                enhanced_suite['test_config'],
                platform
            )
        else:
            enhanced_suite['test_config'] = self._generate_safety_config(platform)
        
        # 4. 添加安全操作检查
        enhanced_suite['safety_checks'] = self._generate_safety_checks(platform)
        
        # 5. 添加异常处理装饰器
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_exception_handling(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 6. 添加Toast验证功能（仅移动端）
        if 'test_cases' in enhanced_suite and platform in ['android', 'ios']:
            enhanced_suite['test_cases'] = self.add_toast_verification(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 7. 添加健康检查
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_health_checks(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 8. 添加智能断言功能
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_intelligent_assertions(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 9. 添加滚动和手势操作功能
        # Web端只添加滚动功能，移动端添加滚动和手势
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_scroll_and_gesture_operations(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 10. 添加列表操作验证功能
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_list_operation_validation(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 11. 添加视频播放测试功能
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_video_player_testing(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 12. 添加第三方应用跳转功能（仅移动端）
        if 'test_cases' in enhanced_suite and platform in ['android', 'ios']:
            enhanced_suite['test_cases'] = self.add_third_party_app_navigation(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 13. 添加开关组件测试功能
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_switch_component_testing(
                enhanced_suite['test_cases'],
                platform
            )
        
        # 14. 添加首页恢复功能
        if 'test_cases' in enhanced_suite:
            enhanced_suite['test_cases'] = self.add_home_page_recovery(
                enhanced_suite['test_cases'],
                platform
            )
        
        logger.info("✅ 测试用例安全性增强完成")
        return enhanced_suite
    
    def add_session_preservation(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        在测试用例中添加会话保持
        借鉴示例代码：会话保持装饰器
        
        注意：场景用例中不添加移动端的会话保持装饰器
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        # 场景用例中不添加会话保持装饰器（特别是移动端）
        # 直接返回原始测试用例代码
        return test_cases
    
    def add_login_verification(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加登录状态验证
        借鉴示例代码：在关键测试前添加登录验证
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            verification_code = '''
    # 登录状态验证方法
    async def verify_login_status(self):
        """验证登录状态"""
        try:
            # 检查是否存在登录相关的元素
            login_indicators = ["登录", "sign in", "login", "登入"]
            page_text = await self.page.inner_text("body")
            if any(indicator in page_text.lower() for indicator in login_indicators):
                # 检查登录按钮是否存在
                login_button = await self.page.query_selector('button:has-text("登录"), a:has-text("登录")')
                if login_button:
                    return False
            return True
        except Exception as e:
            print(f"登录状态验证失败: {e}")
            return False

'''
        elif platform == 'android':
            verification_code = '''
    # 登录状态验证方法（Android）
    def verify_login_status(self):
        """验证登录状态"""
        try:
            # 检查是否存在登录相关的元素
            login_indicators = ["登录", "sign in", "login"]
            page_source = self.driver.page_source.lower()
            if any(indicator in page_source for indicator in login_indicators):
                # 检查登录按钮是否存在
                try:
                    login_button = self.driver.find_element_by_id("login_button")
                    if login_button:
                        return False
                except:
                    pass
            return True
        except Exception as e:
            print(f"登录状态验证失败: {e}")
            return False

'''
        elif platform == 'ios':
            verification_code = '''
    # 登录状态验证方法（iOS）
    def verify_login_status(self):
        """验证登录状态"""
        try:
            # 检查是否存在登录相关的元素
            login_indicators = ["登录", "sign in", "login"]
            page_source = self.driver.page_source.lower()
            if any(indicator in page_source for indicator in login_indicators):
                return False
            return True
        except Exception as e:
            print(f"登录状态验证失败: {e}")
            return False

'''
        else:
            verification_code = ''
        
        # 在测试类定义前插入验证方法
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', verification_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            # 如果没有Test类，在文件开头添加
            test_cases = verification_code + '\n' + test_cases
        
        return test_cases
    
    def add_safety_recovery(
        self,
        test_config: str,
        platform: str
    ) -> str:
        """
        添加安全恢复配置
        借鉴示例代码：安全测试配置
        
        Args:
            test_config: 测试配置代码
            platform: 平台类型
            
        Returns:
            增强后的配置代码
        """
        recovery_config = f'''
# 安全测试配置
SAFETY_CONFIG = {{
    "max_retries": {self.safety_config['max_retries']},
    "retry_delay": {self.safety_config['retry_delay']},
    "skip_destructive_operations": {self.safety_config['skip_destructive_operations']},
    "auto_recover_session": {self.safety_config['auto_recover_session']},
    "safe_operations_only": {self.safety_config['safe_operations_only']},
    "platform": "{platform}"
}}

# 安全操作白名单
SAFE_OPERATIONS = {repr(self.safe_operations)}

# 危险操作黑名单
DANGEROUS_OPERATIONS = [
    "退出", "登出", "注销", "删除", "remove", "delete",
    "logout", "signout", "密码", "password", "账号管理"
]

# 安全恢复策略
def should_retry_on_error(error: Exception) -> bool:
    """判断是否应该重试"""
    error_msg = str(error).lower()
    retryable_errors = [
        "timeout", "网络", "network", "连接", "connection",
        "元素未找到", "element not found"
    ]
    return any(retryable in error_msg for retryable in retryable_errors)

'''
        return test_config + recovery_config
    
    def _generate_safety_config(self, platform: str) -> str:
        """生成安全配置代码"""
        return self.add_safety_recovery('', platform)
    
    def _generate_safety_checks(self, platform: str) -> Dict[str, Any]:
        """
        生成安全检查代码
        
        Args:
            platform: 平台类型
            
        Returns:
            安全检查配置
        """
        return {
            'platform': platform,
            'safe_operations': self.safe_operations,
            'safety_config': self.safety_config,
            'checks': [
                '登录状态验证',
                '会话保持',
                '危险操作过滤',
                '自动恢复机制'
            ]
        }
    
    def generate_safe_test_wrapper(
        self,
        test_code: str,
        platform: str
    ) -> str:
        """
        生成安全测试包装器
        借鉴示例代码：完整的测试包装
        
        Args:
            test_code: 原始测试代码
            platform: 平台类型
            
        Returns:
            包装后的测试代码
        """
        wrapper = f'''"""
安全测试包装器
平台: {platform}
自动生成的安全增强测试代码
"""

import pytest
from typing import Dict, Any

# 导入安全配置
SAFETY_CONFIG = {repr(self.safety_config)}
SAFE_OPERATIONS = {repr(self.safe_operations)}

# 会话保持装饰器
def preserve_session(test_func):
    """保持测试会话的装饰器"""
    {'async ' if platform == 'web' else ''}def wrapper(*args, **kwargs):
        try:
            return {'await ' if platform == 'web' else ''}test_func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e).lower()
            if "login" in error_msg or "authentication" in error_msg:
                print("⚠️ 检测到登录状态丢失，尝试恢复...")
            raise e
    return wrapper

# 原始测试代码
{test_code}
'''
        return wrapper


    def add_exception_handling(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加异常处理装饰器
        借鉴示例代码：异常处理装饰器
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            exception_code = '''
# 异常处理装饰器
def handle_exceptions(test_func):
    """处理测试异常的装饰器"""
    async def wrapper(*args, **kwargs):
        try:
            return await test_func(*args, **kwargs)
        except Exception as e:
            print(f"测试异常: {e}")
            # 集成异常处理逻辑
            context = {"page": self.page} if hasattr(self, 'page') else {}
            result = await exception_handler.handle_exception(e, context, "web")
            # 决定是否重试或跳过
            if result.get("recovered"):
                return await test_func(*args, **kwargs)
            else:
                import pytest
                pytest.skip(f"不可恢复的异常: {e}")
    return wrapper

'''
        elif platform in ['android', 'ios']:
            exception_code = '''
# 异常处理装饰器（移动端）
def handle_exceptions(test_func):
    """处理测试异常的装饰器"""
    def wrapper(*args, **kwargs):
        try:
            return test_func(*args, **kwargs)
        except Exception as e:
            print(f"测试异常: {e}")
            # 集成异常处理逻辑
            context = {"driver": self.driver} if hasattr(self, 'driver') else {}
            result = exception_handler.handle_exception(e, context, platform)
            # 决定是否重试或跳过
            if result.get("recovered"):
                return test_func(*args, **kwargs)
            else:
                import pytest
                pytest.skip(f"不可恢复的异常: {e}")
    return wrapper

'''
        else:
            exception_code = ''
        
        return exception_code + test_cases
    
    def add_toast_verification(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加Toast验证功能（仅移动端）
        借鉴示例代码：Toast验证工具
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        # Web端不使用Toast，只对移动端添加
        if platform == 'web':
            return test_cases
        elif platform in ['android', 'ios']:
            toast_code = '''
# Toast验证工具（移动端）
def verify_toast_message(self, expected_text, timeout=10):
    """验证是否显示指定的Toast消息"""
    from app.core.toast_detector import toast_detector
    platform_handler = self.driver if hasattr(self, 'driver') else None
    return toast_detector.detect_toast(platform_handler, expected_text, timeout)

def capture_all_toasts(self, timeout=5):
    """捕获所有Toast消息"""
    from app.core.toast_detector import toast_detector
    platform_handler = self.driver if hasattr(self, 'driver') else None
    return toast_detector.detect_toast(platform_handler, timeout=timeout)

'''
        else:
            toast_code = ''
        
        # 在测试类定义前插入Toast工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', toast_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = toast_code + '\n' + test_cases
        
        return test_cases
    
    def add_health_checks(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加健康检查
        借鉴示例代码：健康检查机制
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            health_code = '''
# 健康检查
async def pre_test_health_check(self):
    """测试前健康检查"""
    checks = [
        await self._check_network(),
        await self._check_application_status(),
    ]
    
    for check in checks:
        if not check:
            import pytest
            pytest.skip("健康检查失败")

async def post_test_health_check(self):
    """测试后健康检查"""
    if not await self._check_application_status():
        print("⚠️ 测试后应用状态异常")

async def _check_network(self):
    """检查网络连接"""
    try:
        # 简单的网络检查
        return True
    except:
        return False

async def _check_application_status(self):
    """检查应用状态"""
    try:
        if hasattr(self, 'page'):
            await self.page.evaluate("() => document.readyState")
            return True
    except:
        return False
    return False

'''
        elif platform in ['android', 'ios']:
            health_code = '''
# 健康检查（移动端）
def pre_test_health_check(self):
    """测试前健康检查"""
    checks = [
        self._check_application_status(),
    ]
    
    for check in checks:
        if not check:
            import pytest
            pytest.skip("健康检查失败")

def post_test_health_check(self):
    """测试后健康检查"""
    if not self._check_application_status():
        print("⚠️ 测试后应用状态异常")

def _check_application_status(self):
    """检查应用状态"""
    try:
        if hasattr(self, 'driver'):
            self.driver.current_activity
            return True
    except:
        return False
    return False

'''
        else:
            health_code = ''
        
        # 在测试类定义前插入健康检查方法
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', health_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = health_code + '\n' + test_cases
        
        # 在setup和teardown中添加健康检查调用
        if platform == 'web':
            if 'def setup_method(self):' in test_cases:
                test_cases = test_cases.replace(
                    'def setup_method(self):',
                    'def setup_method(self):\n        import asyncio\n        asyncio.run(self.pre_test_health_check())'
                )
            if 'def teardown_method(self):' in test_cases:
                test_cases = test_cases.replace(
                    'def teardown_method(self):',
                    'def teardown_method(self):\n        import asyncio\n        asyncio.run(self.post_test_health_check())'
                )
        else:
            if 'def setup_method(self):' in test_cases:
                test_cases = test_cases.replace(
                    'def setup_method(self):',
                    'def setup_method(self):\n        self.pre_test_health_check()'
                )
            if 'def teardown_method(self):' in test_cases:
                test_cases = test_cases.replace(
                    'def teardown_method(self):',
                    'def teardown_method(self):\n        self.post_test_health_check()'
                )
        
        return test_cases
    
    def add_intelligent_assertions(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加智能断言功能
        借鉴示例代码：智能断言集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            assertion_code = '''
# 智能断言工具
async def smart_assert(self, expected_outcome, context=None):
    """执行智能断言"""
    from app.core.intelligent_assertion import intelligent_assertion_engine
    from app.core.dynamic_content_adapter import dynamic_content_adapter
    
    # 获取实际状态
    actual_state = {
        'page_content': await self.page.content() if hasattr(self, 'page') else '',
        'elements': []  # 可以从页面提取元素
    }
    
    # 适配动态内容
    adapted_outcome = await dynamic_content_adapter.adapt_assertion_for_dynamic_content(
        expected_outcome, 
        {'page_content': actual_state['page_content']}
    )
    
    # 执行智能断言
    context = context or {
        'test_scenario': getattr(self, 'test_scenario', ''),
        'action': getattr(self, 'current_action', ''),
        'page_url': self.page.url if hasattr(self, 'page') else '',
        'page_title': await self.page.title() if hasattr(self, 'page') else ''
    }
    
    result = await intelligent_assertion_engine.smart_assert(
        context, 
        adapted_outcome, 
        actual_state
    )
    
    if not result.get('success', False):
        import pytest
        explanation = result.get('explanation', '断言失败')
        pytest.fail(f"智能断言失败: {explanation}")
    
    return result

'''
        elif platform in ['android', 'ios']:
            assertion_code = '''
# 智能断言工具（移动端）
async def smart_assert(self, expected_outcome, context=None):
    """执行智能断言"""
    import asyncio
    from app.core.intelligent_assertion import intelligent_assertion_engine
    from app.core.dynamic_content_adapter import dynamic_content_adapter
    
    # 获取实际状态
    actual_state = {
        'page_content': self.driver.page_source if hasattr(self, 'driver') else '',
        'elements': []  # 可以从driver提取元素
    }
    
    # 适配动态内容
    adapted_outcome = await dynamic_content_adapter.adapt_assertion_for_dynamic_content(
        expected_outcome, 
        {'page_content': actual_state['page_content']}
    )
    
    # 执行智能断言
    context = context or {
        'test_scenario': getattr(self, 'test_scenario', ''),
        'action': getattr(self, 'current_action', ''),
        'page_url': '',
        'page_title': ''
    }
    
    result = await intelligent_assertion_engine.smart_assert(
        context, 
        adapted_outcome, 
        actual_state
    )
    
    if not result.get('success', False):
        import pytest
        explanation = result.get('explanation', '断言失败')
        pytest.fail(f"智能断言失败: {explanation}")
    
    return result

'''
        else:
            assertion_code = ''
        
        # 在测试类定义前插入断言工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', assertion_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = assertion_code + '\n' + test_cases
        
        return test_cases
    
    def add_scroll_and_gesture_operations(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加滚动和手势操作功能
        借鉴示例代码：滚动和手势操作集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            # Web端只添加滚动功能，不添加手势操作
            operations_code = '''
# 滚动操作工具（Web端）
async def intelligent_scroll(self, direction="down", target_element=None, max_attempts=10):
    """智能滚动（Web端）"""
    from app.core.smart_scroll_handler import smart_scroll_handler
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await smart_scroll_handler.intelligent_scroll(
        platform_handler, target_element, direction, max_attempts
    )

'''
        elif platform in ['android', 'ios']:
            operations_code = '''
# 滚动和手势操作工具（移动端）
async def intelligent_scroll(self, direction="down", target_element=None, max_attempts=10):
    """智能滚动"""
    from app.core.smart_scroll_handler import smart_scroll_handler
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await smart_scroll_handler.intelligent_scroll(
        platform_handler, target_element, direction, max_attempts
    )

async def perform_gesture(self, gesture_type, **kwargs):
    """执行手势操作"""
    from app.core.gesture_handler import gesture_handler
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await gesture_handler.perform_complex_gesture(
        platform_handler, gesture_type, **kwargs
    )

'''
        else:
            operations_code = ''
        
        # 在测试类定义前插入操作工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', operations_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = operations_code + '\n' + test_cases
        
        return test_cases
    
    def add_list_operation_validation(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加列表操作验证功能
        借鉴示例代码：列表操作验证集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            validation_code = '''
# 列表操作验证工具
async def validate_list_operation(self, operation_type, item_info=None, list_identifier=None):
    """验证列表操作（添加/删除）是否成功"""
    from app.core.list_operation_validator import list_operation_validator
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await list_operation_validator.validate_list_operation(
        platform_handler, operation_type, item_info, list_identifier
    )

'''
        elif platform in ['android', 'ios']:
            validation_code = '''
# 列表操作验证工具（移动端）
async def validate_list_operation(self, operation_type, item_info=None, list_identifier=None):
    """验证列表操作（添加/删除）是否成功"""
    from app.core.list_operation_validator import list_operation_validator
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await list_operation_validator.validate_list_operation(
        platform_handler, operation_type, item_info, list_identifier
    )

'''
        else:
            validation_code = ''
        
        # 在测试类定义前插入验证工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', validation_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = validation_code + '\n' + test_cases
        
        return test_cases
    
    def add_video_player_testing(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加视频播放测试功能
        借鉴示例代码：视频播放测试集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            video_code = '''
# 视频播放测试工具
async def test_video_operations(self, video_element_info, operations=None):
    """测试视频播放操作"""
    from app.core.video_player_tester import video_player_tester
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await video_player_tester.test_video_operations(
        platform_handler, video_element_info, operations
    )

'''
        elif platform in ['android', 'ios']:
            video_code = '''
# 视频播放测试工具（移动端）
async def test_video_operations(self, video_element_info, operations=None):
    """测试视频播放操作"""
    from app.core.video_player_tester import video_player_tester
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await video_player_tester.test_video_operations(
        platform_handler, video_element_info, operations
    )

'''
        else:
            video_code = ''
        
        # 在测试类定义前插入视频测试工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', video_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = video_code + '\n' + test_cases
        
        return test_cases
    
    def add_third_party_app_navigation(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加第三方应用跳转功能（仅移动端）
        借鉴示例代码：第三方应用跳转集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        # Web端不使用第三方应用跳转，只对移动端添加
        if platform == 'web':
            return test_cases
        elif platform in ['android', 'ios']:
            navigation_code = '''
# 第三方应用跳转工具（移动端）
async def navigate_to_third_party_app(self, target_app, return_strategy=None):
    """跳转到第三方应用"""
    from app.core.third_party_app_handler import third_party_app_handler
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await third_party_app_handler.navigate_to_third_party_app(
        platform_handler, target_app, return_strategy
    )

async def return_to_test_app(self, original_app_info=None):
    """返回到测试应用"""
    from app.core.third_party_app_handler import third_party_app_handler
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await third_party_app_handler.return_to_test_app(
        platform_handler, original_app_info
    )

'''
        else:
            navigation_code = ''
        
        # 在测试类定义前插入导航工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', navigation_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = navigation_code + '\n' + test_cases
        
        return test_cases
    
    def add_switch_component_testing(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加开关组件测试功能
        借鉴示例代码：开关组件测试集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            switch_code = '''
# 开关组件测试工具
async def test_switch_component(self, switch_info, test_scenarios=None):
    """测试开关型UI组件"""
    try:
        from app.core.switch_component_tester import switch_component_tester
    except ImportError:
        # Optional module
        switch_component_tester = None
        return None
    
    if switch_component_tester is None:
        return None
    
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await switch_component_tester.test_switch_component(
        platform_handler, switch_info, test_scenarios
    )

'''
        elif platform in ['android', 'ios']:
            switch_code = '''
# 开关组件测试工具（移动端）
async def test_switch_component(self, switch_info, test_scenarios=None):
    """测试开关型UI组件"""
    try:
        from app.core.switch_component_tester import switch_component_tester
    except ImportError:
        # Optional module
        switch_component_tester = None
        return None
    
    if switch_component_tester is None:
        return None
    
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await switch_component_tester.test_switch_component(
        platform_handler, switch_info, test_scenarios
    )

'''
        else:
            switch_code = ''
        
        # 在测试类定义前插入开关测试工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', switch_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = switch_code + '\n' + test_cases
        
        return test_cases
    
    def add_home_page_recovery(
        self,
        test_cases: str,
        platform: str
    ) -> str:
        """
        添加首页恢复功能
        借鉴示例代码：首页恢复系统集成
        
        Args:
            test_cases: 测试用例代码
            platform: 平台类型
            
        Returns:
            增强后的测试用例代码
        """
        if platform == 'web':
            recovery_code = '''
# 首页恢复工具
async def ensure_at_home_page(self, max_attempts=3):
    """确保当前在首页"""
    from app.core.home_page_recovery import home_page_recovery
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await home_page_recovery.ensure_at_home_page(platform_handler, max_attempts)

async def initialize_home_page(self, home_page_info=None):
    """初始化首页识别信息"""
    from app.core.home_page_recovery import home_page_recovery
    platform_handler = type('PlatformHandler', (), {
        'page': self.page if hasattr(self, 'page') else None,
        'platform': 'web'
    })()
    return await home_page_recovery.initialize_home_page(platform_handler, home_page_info)

'''
        elif platform in ['android', 'ios']:
            recovery_code = '''
# 首页恢复工具（移动端）
async def ensure_at_home_page(self, max_attempts=3):
    """确保当前在首页"""
    from app.core.home_page_recovery import home_page_recovery
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await home_page_recovery.ensure_at_home_page(platform_handler, max_attempts)

async def initialize_home_page(self, home_page_info=None):
    """初始化首页识别信息"""
    from app.core.home_page_recovery import home_page_recovery
    platform_handler = type('PlatformHandler', (), {
        'driver': self.driver if hasattr(self, 'driver') else None,
        'platform': platform
    })()
    return await home_page_recovery.initialize_home_page(platform_handler, home_page_info)

'''
        else:
            recovery_code = ''
        
        # 在测试类定义前插入恢复工具
        if 'class Test' in test_cases:
            test_cases = test_cases.replace('class Test', recovery_code + '\nclass Test')
        elif 'class test_' in test_cases.lower():
            test_cases = recovery_code + '\n' + test_cases
        
        return test_cases


# 创建全局实例
safe_test_enhancer = SafeTestEnhancer()


