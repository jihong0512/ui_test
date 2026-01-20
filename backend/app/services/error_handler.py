"""
错误处理和重试机制
提供细化的错误分类和智能重试策略
"""
from enum import Enum
from typing import Dict, Any, Optional, Callable
from datetime import datetime
from loguru import logger
import asyncio
import re


class ErrorCategory(str, Enum):
    """错误分类"""
    # 可重试的错误
    NETWORK_ERROR = "network_error"  # 网络超时、连接失败
    ELEMENT_NOT_FOUND = "element_not_found"  # 元素未找到（可能是页面加载慢）
    TIMEOUT = "timeout"  # 操作超时
    TEMPORARY_FAILURE = "temporary_failure"  # 临时性失败
    
    # 不可重试的错误
    SYNTAX_ERROR = "syntax_error"  # 语法错误
    CONFIGURATION_ERROR = "configuration_error"  # 配置错误
    DEVICE_ERROR = "device_error"  # 设备不可用
    PERMISSION_ERROR = "permission_error"  # 权限错误
    ASSERTION_ERROR = "assertion_error"  # 断言失败（业务逻辑错误）
    UNKNOWN_ERROR = "unknown_error"  # 未知错误


class RetryableError(Exception):
    """可重试的错误"""
    def __init__(self, message: str, category: ErrorCategory, original_error: Optional[Exception] = None):
        self.message = message
        self.category = category
        self.original_error = original_error
        super().__init__(message)


class PermanentError(Exception):
    """不可重试的错误"""
    def __init__(self, message: str, category: ErrorCategory, original_error: Optional[Exception] = None):
        self.message = message
        self.category = category
        self.original_error = original_error
        super().__init__(message)


class ErrorClassifier:
    """错误分类器"""
    
    # 错误模式匹配
    ERROR_PATTERNS = {
        ErrorCategory.NETWORK_ERROR: [
            r"connection.*refused",
            r"network.*error",
            r"timeout.*connection",
            r"connection.*timeout",
            r"failed to connect",
            r"network.*unreachable"
        ],
        ErrorCategory.ELEMENT_NOT_FOUND: [
            r"element.*not found",
            r"no such element",
            r"element.*not visible",
            r"unable to locate.*element",
            r"selector.*not found"
        ],
        ErrorCategory.TIMEOUT: [
            r"timeout",
            r"timed out",
            r"wait.*timeout",
            r"operation.*timeout"
        ],
        ErrorCategory.SYNTAX_ERROR: [
            r"syntax error",
            r"invalid syntax",
            r"indentation error",
            r"name.*is not defined"
        ],
        ErrorCategory.CONFIGURATION_ERROR: [
            r"configuration.*error",
            r"invalid.*config",
            r"missing.*config",
            r"config.*not found"
        ],
        ErrorCategory.DEVICE_ERROR: [
            r"device.*not found",
            r"device.*not available",
            r"adb.*error",
            r"device.*disconnected"
        ],
        ErrorCategory.PERMISSION_ERROR: [
            r"permission.*denied",
            r"access.*denied",
            r"unauthorized",
            r"forbidden"
        ],
        ErrorCategory.ASSERTION_ERROR: [
            r"assertion.*failed",
            r"assert.*failed",
            r"expected.*but.*got"
        ]
    }
    
    @classmethod
    def classify_error(cls, error: Exception) -> ErrorCategory:
        """
        分类错误
        
        Args:
            error: 异常对象
            
        Returns:
            错误分类
        """
        error_message = str(error).lower()
        error_type = type(error).__name__.lower()
        
        # 检查错误类型
        if "timeout" in error_type or "timeouterror" in error_type:
            return ErrorCategory.TIMEOUT
        
        if "connection" in error_type or "network" in error_type:
            return ErrorCategory.NETWORK_ERROR
        
        if "notfound" in error_type or "nosuchelement" in error_type:
            return ErrorCategory.ELEMENT_NOT_FOUND
        
        if "syntax" in error_type or "syntaxerror" in error_type:
            return ErrorCategory.SYNTAX_ERROR
        
        # 检查错误消息模式
        for category, patterns in cls.ERROR_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, error_message, re.IGNORECASE):
                    return category
        
        return ErrorCategory.UNKNOWN_ERROR
    
    @classmethod
    def is_retryable(cls, error: Exception) -> bool:
        """
        判断错误是否可重试
        
        Args:
            error: 异常对象
            
        Returns:
            是否可重试
        """
        category = cls.classify_error(error)
        
        retryable_categories = [
            ErrorCategory.NETWORK_ERROR,
            ErrorCategory.ELEMENT_NOT_FOUND,
            ErrorCategory.TIMEOUT,
            ErrorCategory.TEMPORARY_FAILURE
        ]
        
        return category in retryable_categories


class RetryManager:
    """重试管理器"""
    
    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True
    ):
        """
        初始化重试管理器
        
        Args:
            max_attempts: 最大重试次数
            initial_delay: 初始延迟（秒）
            max_delay: 最大延迟（秒）
            exponential_base: 指数退避基数
            jitter: 是否添加随机抖动
        """
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
    
    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        error_handler: Optional[Callable] = None,
        **kwargs
    ) -> Any:
        """
        执行函数并自动重试
        
        Args:
            func: 要执行的函数
            *args: 函数参数
            error_handler: 错误处理回调函数
            **kwargs: 函数关键字参数
            
        Returns:
            函数执行结果
            
        Raises:
            PermanentError: 不可重试的错误
            Exception: 重试次数用尽后的错误
        """
        last_error = None
        
        for attempt in range(1, self.max_attempts + 1):
            try:
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
                
                # 成功执行
                if attempt > 1:
                    logger.info(f"Function succeeded after {attempt} attempts")
                return result
                
            except Exception as e:
                last_error = e
                category = ErrorClassifier.classify_error(e)
                
                # 判断是否可重试
                if not ErrorClassifier.is_retryable(e):
                    logger.error(f"Non-retryable error: {category.value} - {str(e)}")
                    raise PermanentError(
                        f"Non-retryable error: {str(e)}",
                        category,
                        e
                    )
                
                # 如果还有重试机会
                if attempt < self.max_attempts:
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt}/{self.max_attempts} failed ({category.value}): {str(e)}. "
                        f"Retrying in {delay:.2f}s..."
                    )
                    
                    # 调用错误处理回调
                    if error_handler:
                        try:
                            await error_handler(e, attempt, delay)
                        except Exception as handler_error:
                            logger.error(f"Error handler failed: {handler_error}")
                    
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All {self.max_attempts} attempts failed. Last error: {str(e)}")
        
        # 所有重试都失败
        raise RetryableError(
            f"Function failed after {self.max_attempts} attempts: {str(last_error)}",
            ErrorClassifier.classify_error(last_error),
            last_error
        )
    
    def _calculate_delay(self, attempt: int) -> float:
        """
        计算重试延迟（指数退避）
        
        Args:
            attempt: 当前尝试次数
            
        Returns:
            延迟时间（秒）
        """
        import random
        
        # 指数退避: delay = initial_delay * (exponential_base ^ (attempt - 1))
        delay = self.initial_delay * (self.exponential_base ** (attempt - 1))
        
        # 限制最大延迟
        delay = min(delay, self.max_delay)
        
        # 添加随机抖动（±20%）
        if self.jitter:
            jitter_amount = delay * 0.2
            delay = delay + random.uniform(-jitter_amount, jitter_amount)
            delay = max(0, delay)  # 确保不为负
        
        return delay


# 全局实例
error_classifier = ErrorClassifier()
default_retry_manager = RetryManager(max_attempts=3, initial_delay=1.0, max_delay=60.0)



