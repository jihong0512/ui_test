"""
缓存相关的Celery任务
用于将列表缓存写入/失效从主请求线程中剥离，避免阻塞接口响应。
"""
import asyncio
from loguru import logger

from app.tasks.celery_app import celery_app


def _run_async(coro):
    """在Celery worker中运行异步协程。"""
    try:
        asyncio.run(coro)
    except Exception as exc:  # pragma: no cover - Celery worker日志即可
        logger.error(f"Cache task execution failed: {exc}")


@celery_app.task(name="app.tasks.cache_tasks.store_list_cache")
def store_list_cache_task(prefix: str, cache_key: str, data, ttl_seconds: int = 300):
    """
    异步写入列表缓存。
    """

    async def _write():
        from app.utils.redis_storage import store_list_to_redis

        await store_list_to_redis(prefix, cache_key, data, ttl_seconds=ttl_seconds)

    _run_async(_write())


@celery_app.task(name="app.tasks.cache_tasks.invalidate_list_cache")
def invalidate_list_cache_task(prefix: str):
    """
    异步失效列表缓存。
    """

    async def _invalidate():
        from app.utils.redis_storage import invalidate_list_cache

        await invalidate_list_cache(prefix)

    _run_async(_invalidate())


@celery_app.task(name="app.tasks.cache_tasks.store_summary_cache")
def store_summary_cache_task(prefix: str, cache_key: str, data, ttl_seconds: int = 3600):
    """
    异步写入摘要缓存（默认 1 小时）。
    """

    async def _write_summary():
        from app.utils.redis_storage import store_static_summary

        await store_static_summary(prefix, cache_key, data, ttl_seconds=ttl_seconds)

    _run_async(_write_summary())


# 兼容老队列里的任务名，避免 KeyError 丢弃
@celery_app.task(name="app.tasks.cache_tasks.store_summary_cache_task")
def store_summary_cache_task_alias(prefix: str, cache_key: str, data, ttl_seconds: int = 3600):
    return store_summary_cache_task(prefix, cache_key, data, ttl_seconds)
