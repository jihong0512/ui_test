"""
智能重试策略
根据错误类型和上下文智能决定是否重试
"""
import asyncio
import time
from typing import Dict, Any, Optional, Callable
from enum import Enum
from loguru import logger


class ErrorCategory(str, Enum):
    """错误分类"""
    # 环境相关
    ENV_DEVICE_NOT_FOUND = "env_device_not_found"
    ENV_DEVICE_OFFLINE = "env_device_offline"
    ENV_NETWORK_ERROR = "env_network_error"
    ENV_TIMEOUT = "env_timeout"
    
    # 元素定位相关
    ELEMENT_NOT_FOUND = "element_not_found"
    ELEMENT_NOT_VISIBLE = "element_not_visible"
    ELEMENT_STALE = "element_stale"
    ELEMENT_TIMEOUT = "element_timeout"
    
    # 断言相关
    ASSERTION_FAILED = "assertion_failed"
    ASSERTION_TIMEOUT = "assertion_timeout"
    
    # 脚本相关
    SCRIPT_SYNTAX_ERROR = "script_syntax_error"
    SCRIPT_RUNTIME_ERROR = "script_runtime_error"
    
    # 配置相关
    CONFIGURATION_ERROR = "configuration_error"
    AUTHENTICATION_ERROR = "authentication_error"
    
    # 其他
    UNKNOWN_ERROR = "unknown_error"


class SmartRetryStrategy:
    """智能重试策略"""
    
    def __init__(self):
        # 可重试的错误配置：{错误类型: {max_retries, backoff_type, base_delay}}
        self.retryable_errors = {
            ErrorCategory.ELEMENT_NOT_FOUND: {
                "max_retries": 3,
                "backoff": "exponential",
                "base_delay": 1.0,
                "max_delay": 10.0
            },
            ErrorCategory.ELEMENT_NOT_VISIBLE: {
                "max_retries": 2,
                "backoff": "linear",
                "base_delay": 2.0,
                "max_delay": 10.0
            },
            ErrorCategory.ELEMENT_STALE: {
                "max_retries": 2,
                "backoff": "exponential",
                "base_delay": 0.5,
                "max_delay": 5.0
            },
            ErrorCategory.ELEMENT_TIMEOUT: {
                "max_retries": 2,
                "backoff": "exponential",
                "base_delay": 2.0,
                "max_delay": 10.0
            },
            ErrorCategory.ENV_NETWORK_ERROR: {
                "max_retries": 5,
                "backoff": "exponential",
                "base_delay": 1.0,
                "max_delay": 30.0
            },
            ErrorCategory.ENV_TIMEOUT: {
                "max_retries": 3,
                "backoff": "exponential",
                "base_delay": 2.0,
                "max_delay": 20.0
            },
            ErrorCategory.ASSERTION_TIMEOUT: {
                "max_retries": 2,
                "backoff": "linear",
                "base_delay": 3.0,
                "max_delay": 10.0
            },
        }
        
        # 不可重试的错误
        self.non_retryable_errors = [
            ErrorCategory.SCRIPT_SYNTAX_ERROR,
            ErrorCategory.CONFIGURATION_ERROR,
            ErrorCategory.AUTHENTICATION_ERROR,
            ErrorCategory.ASSERTION_FAILED,  # 断言失败通常不应该重试
        ]
    
    def classify_error(self, error: Exception, context: Dict[str, Any] = None) -> ErrorCategory:
        """
        分类错误
        
        Args:
            error: 异常对象
            context: 上下文信息
            
        Returns:
            错误分类
        """
        error_str = str(error).lower()
        error_type = type(error).__name__
        
        # 元素定位相关
        if any(keyword in error_str for keyword in ["element", "selector", "locator"]):
            if "not found" in error_str or "no such element" in error_str:
                return ErrorCategory.ELEMENT_NOT_FOUND
            elif "not visible" in error_str or "not visible" in error_str:
                return ErrorCategory.ELEMENT_NOT_VISIBLE
            elif "stale" in error_str:
                return ErrorCategory.ELEMENT_STALE
        
        # 超时相关
        if "timeout" in error_str or "timed out" in error_str:
            if "element" in error_str:
                return ErrorCategory.ELEMENT_TIMEOUT
            elif "network" in error_str or "connection" in error_str:
                return ErrorCategory.ENV_NETWORK_ERROR
            else:
                return ErrorCategory.ENV_TIMEOUT
        
        # 网络相关
        if any(keyword in error_str for keyword in ["network", "connection", "refused"]):
            return ErrorCategory.ENV_NETWORK_ERROR
        
        # 设备相关
        if any(keyword in error_str for keyword in ["device not found", "device offline"]):
            return ErrorCategory.ENV_DEVICE_NOT_FOUND
        
        # 断言相关
        if "assert" in error_str or "assertion" in error_str:
            if "timeout" in error_str:
                return ErrorCategory.ASSERTION_TIMEOUT
            else:
                return ErrorCategory.ASSERTION_FAILED
        
        # 语法错误
        if "syntax" in error_str or "SyntaxError" in error_type:
            return ErrorCategory.SCRIPT_SYNTAX_ERROR
        
        # 配置错误
        if any(keyword in error_str for keyword in ["config", "configuration", "invalid"]):
            return ErrorCategory.CONFIGURATION_ERROR
        
        # 认证错误
        if any(keyword in error_str for keyword in ["auth", "unauthorized", "forbidden"]):
            return ErrorCategory.AUTHENTICATION_ERROR
        
        return ErrorCategory.UNKNOWN_ERROR
    
    def should_retry(
        self,
        error_category: ErrorCategory,
        attempt: int,
        context: Dict[str, Any] = None
    ) -> bool:
        """
        判断是否应该重试
        
        Args:
            error_category: 错误分类
            attempt: 当前尝试次数（从1开始）
            context: 上下文信息
            
        Returns:
            是否应该重试
        """
        # 不可重试的错误
        if error_category in self.non_retryable_errors:
            return False
        
        # 检查是否可重试
        retry_config = self.retryable_errors.get(error_category)
        if not retry_config:
            # 未知错误，默认不重试
            return False
        
        # 检查重试次数
        if attempt >= retry_config["max_retries"]:
            return False
        
        # 可以根据上下文进一步判断
        if context:
            # 例如：如果错误是持续性的，可能不应该重试
            if context.get("persistent_error", False):
                return False
        
        return True
    
    def calculate_backoff_delay(
        self,
        error_category: ErrorCategory,
        attempt: int
    ) -> float:
        """
        计算退避延迟时间
        
        Args:
            error_category: 错误分类
            attempt: 当前尝试次数（从1开始）
            
        Returns:
            延迟时间（秒）
        """
        retry_config = self.retryable_errors.get(error_category)
        if not retry_config:
            return 1.0  # 默认1秒
        
        base_delay = retry_config["base_delay"]
        max_delay = retry_config["max_delay"]
        backoff_type = retry_config["backoff"]
        
        if backoff_type == "exponential":
            delay = base_delay * (2 ** (attempt - 1))
        elif backoff_type == "linear":
            delay = base_delay * attempt
        else:
            delay = base_delay
        
        return min(delay, max_delay)
    
    async def execute_with_retry(
        self,
        func: Callable,
        error_category: Optional[ErrorCategory] = None,
        max_attempts: Optional[int] = None,
        context: Dict[str, Any] = None,
        *args,
        **kwargs
    ) -> Dict[str, Any]:
        """
        带重试的执行
        
        Args:
            func: 要执行的函数
            error_category: 错误分类（如果已知）
            max_attempts: 最大尝试次数（如果指定，会覆盖配置）
            context: 上下文信息
            *args, **kwargs: 函数参数
            
        Returns:
            执行结果
        """
        if context is None:
            context = {}
        
        attempt = 1
        last_error = None
        last_error_category = error_category
        
        while True:
            try:
                result = await func(*args, **kwargs)
                return {
                    "success": True,
                    "result": result,
                    "attempts": attempt,
                    "error_category": last_error_category.value if last_error_category else None
                }
            except Exception as e:
                last_error = e
                
                # 分类错误
                if not last_error_category:
                    last_error_category = self.classify_error(e, context)
                
                # 判断是否应该重试
                max_retries = max_attempts
                if max_retries is None:
                    retry_config = self.retryable_errors.get(last_error_category)
                    max_retries = retry_config["max_retries"] if retry_config else 1
                
                should_retry = self.should_retry(last_error_category, attempt, context)
                
                if not should_retry or attempt >= max_retries:
                    logger.error(
                        f"Retry exhausted after {attempt} attempts. "
                        f"Error category: {last_error_category.value}, "
                        f"Error: {str(e)}"
                    )
                    return {
                        "success": False,
                        "error": str(e),
                        "error_category": last_error_category.value,
                        "attempts": attempt,
                        "last_error": last_error
                    }
                
                # 计算延迟时间
                delay = self.calculate_backoff_delay(last_error_category, attempt)
                logger.info(
                    f"Retry attempt {attempt + 1}/{max_retries} after {delay:.2f}s. "
                    f"Error category: {last_error_category.value}"
                )
                
                await asyncio.sleep(delay)
                attempt += 1


# 全局实例
smart_retry_strategy = SmartRetryStrategy()

