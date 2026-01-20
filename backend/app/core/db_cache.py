"""
数据库操作Redis缓存层
实现数据库操作的Redis缓存，读取优先从Redis，更新MySQL时同步更新Redis
"""
import json
from typing import Optional, TypeVar, Callable, Any, Dict
from functools import wraps
from datetime import datetime
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.utils.redis_storage import (
    get_test_case_from_redis,
    store_test_case_to_redis,
    delete_test_case_from_redis,
    get_test_task_from_redis,
    store_test_task_to_redis,
    delete_test_task_from_redis,
    get_test_report_from_redis,
    store_test_report_to_redis,
    enqueue_invalidate_list_cache,
)

T = TypeVar('T')


class DBCacheManager:
    """数据库缓存管理器"""
    
    # 模型类型到Redis键前缀的映射
    MODEL_KEY_PREFIXES = {
        'TestCase': 'test_case',
        'TestTask': 'test_task',
        'TestReport': 'test_report',
        'Project': 'project',
        'Screenshot': 'screenshot',
    }
    
    # 模型类型到列表缓存前缀的映射
    MODEL_LIST_PREFIXES = {
        'TestCase': 'test_case_list',
        'TestTask': 'test_task_list',
        'TestReport': 'test_report_list',
        'Project': 'project_list',
        'Screenshot': 'screenshot_list',
    }
    
    @classmethod
    def _get_model_name(cls, model_instance: Any) -> str:
        """获取模型类名"""
        if hasattr(model_instance, '__class__'):
            return model_instance.__class__.__name__
        return str(type(model_instance).__name__)
    
    @classmethod
    def _get_redis_key_prefix(cls, model_instance: Any) -> Optional[str]:
        """获取Redis键前缀"""
        model_name = cls._get_model_name(model_instance)
        return cls.MODEL_KEY_PREFIXES.get(model_name)
    
    @classmethod
    def _get_list_cache_prefix(cls, model_instance: Any) -> Optional[str]:
        """获取列表缓存前缀"""
        model_name = cls._get_model_name(model_instance)
        return cls.MODEL_LIST_PREFIXES.get(model_name)
    
    @classmethod
    async def get_from_cache(cls, model_class: type, model_id: int) -> Optional[Dict[str, Any]]:
        """从Redis获取模型数据"""
        try:
            # 创建临时实例以获取模型名
            temp_instance = model_class()
            key_prefix = cls._get_redis_key_prefix(temp_instance)
            
            if not key_prefix:
                return None
            
            # 根据模型类型调用对应的获取函数
            if key_prefix == 'test_case':
                return await get_test_case_from_redis(model_id)
            elif key_prefix == 'test_task':
                return await get_test_task_from_redis(model_id)
            elif key_prefix == 'test_report':
                return await get_test_report_from_redis(model_id)
            
            return None
        except Exception as e:
            logger.error(f"Failed to get {model_class.__name__} {model_id} from cache: {e}")
            return None
    
    @classmethod
    async def save_to_cache(cls, model_instance: Any) -> bool:
        """保存模型数据到Redis"""
        try:
            key_prefix = cls._get_redis_key_prefix(model_instance)
            
            if not key_prefix:
                return False
            
            # 根据模型类型调用对应的存储函数
            if key_prefix == 'test_case':
                return await store_test_case_to_redis(model_instance)
            elif key_prefix == 'test_task':
                return await store_test_task_to_redis(model_instance)
            elif key_prefix == 'test_report':
                return await store_test_report_to_redis(model_instance)
            
            return False
        except Exception as e:
            logger.error(f"Failed to save {type(model_instance).__name__} to cache: {e}")
            return False
    
    @classmethod
    async def delete_from_cache(cls, model_class: type, model_id: int) -> bool:
        """从Redis删除模型数据"""
        try:
            temp_instance = model_class()
            key_prefix = cls._get_redis_key_prefix(temp_instance)
            
            if not key_prefix:
                return False
            
            # 根据模型类型调用对应的删除函数
            if key_prefix == 'test_case':
                return await delete_test_case_from_redis(model_id)
            elif key_prefix == 'test_task':
                return await delete_test_task_from_redis(model_id)
            
            return False
        except Exception as e:
            logger.error(f"Failed to delete {model_class.__name__} {model_id} from cache: {e}")
            return False
    
    @classmethod
    async def invalidate_list_cache(cls, model_instance: Any) -> None:
        """失效列表缓存"""
        try:
            list_prefix = cls._get_list_cache_prefix(model_instance)
            if list_prefix:
                await enqueue_invalidate_list_cache(list_prefix)
        except Exception as e:
            logger.error(f"Failed to invalidate list cache for {type(model_instance).__name__}: {e}")


def with_db_cache(
    read_from_cache: bool = True,
    write_to_cache: bool = True,
    invalidate_list: bool = True
):
    """
    数据库操作缓存装饰器
    
    Args:
        read_from_cache: 是否从缓存读取
        write_to_cache: 是否写入缓存
        invalidate_list: 是否失效列表缓存
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 获取数据库会话
            db: Optional[AsyncSession] = None
            for arg in args:
                if isinstance(arg, AsyncSession):
                    db = arg
                    break
            if not db:
                db = kwargs.get('db')
            
            # 尝试从缓存读取（仅对查询操作）
            if read_from_cache and 'get' in func.__name__.lower():
                model_id = kwargs.get('id') or kwargs.get('test_case_id') or kwargs.get('task_id') or kwargs.get('report_id')
                if model_id:
                    # 尝试从缓存获取
                    model_class = None
                    for arg in args:
                        if isinstance(type(arg), type) and hasattr(arg, '__tablename__'):
                            model_class = type(arg)
                            break
                    
                    if model_class:
                        cached_data = await DBCacheManager.get_from_cache(model_class, model_id)
                        if cached_data:
                            logger.debug(f"Cache hit for {model_class.__name__} {model_id}")
                            # 将字典转换为模型实例（简化处理，实际可能需要更复杂的转换）
                            return cached_data
            
            # 执行数据库操作
            result = await func(*args, **kwargs)
            
            # 写入缓存（仅对创建/更新操作）
            if write_to_cache and result:
                if 'create' in func.__name__.lower() or 'update' in func.__name__.lower():
                    if hasattr(result, '__class__'):
                        await DBCacheManager.save_to_cache(result)
                        if invalidate_list:
                            await DBCacheManager.invalidate_list_cache(result)
            
            # 删除缓存（仅对删除操作）
            if 'delete' in func.__name__.lower() and result:
                model_id = kwargs.get('id') or kwargs.get('test_case_id') or kwargs.get('task_id')
                if model_id:
                    model_class = None
                    for arg in args:
                        if isinstance(type(arg), type) and hasattr(arg, '__tablename__'):
                            model_class = type(arg)
                            break
                    if model_class:
                        await DBCacheManager.delete_from_cache(model_class, model_id)
                        if invalidate_list:
                            temp_instance = model_class()
                            await DBCacheManager.invalidate_list_cache(temp_instance)
            
            return result
        
        return wrapper
    return decorator
