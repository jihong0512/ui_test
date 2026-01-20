"""
Redis 存储工具函数
统一处理测试任务、测试报告、测试用例等结构化数据的 Redis 存储。

说明：
- 单条记录：使用形如 test_task:{id} / test_report:{id} / test_case:{id} 的键；
- 列表缓存：使用前缀 + 自定义 key 的形式，例如：
    project_list:all:0:100
    test_case_list:proj1:web:all:0:50
  在新增 / 修改 / 删除时，可以根据前缀批量失效列表缓存。
"""
import json
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger
import redis.asyncio as redis

from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service


async def store_test_task_to_redis(task: Any) -> bool:
    """
    存储测试任务到 Redis
    
    Args:
        task: TestTask 模型实例
        
    Returns:
        bool: 是否存储成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            logger.warning("Redis client not available, skipping storage")
            return False
        
        redis_key = f"test_task:{task.id}"
        redis_data = {
            "id": task.id,
            "name": task.name,
            "project_id": task.project_id,
            "platform": task.platform.value if hasattr(task.platform, 'value') else str(task.platform),
            "test_case_ids": task.test_case_ids or [],
            "execution_type": task.execution_type.value if hasattr(task.execution_type, 'value') else str(task.execution_type),
            "scheduled_time": task.scheduled_time.isoformat() if task.scheduled_time else None,
            "status": task.status.value if hasattr(task.status, 'value') else str(task.status),
            "progress": task.progress,
            "result": task.result,
            "error_message": task.error_message,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "created_by": task.created_by,
            "task_type": task.task_type,
            "crawl_config": task.crawl_config,
            "screenshot_count": task.screenshot_count,
            "total_screenshots": task.total_screenshots,
            "device_id": task.device_id,
            "device_type": task.device_type,
            "execution_log": task.execution_log,
            "created_at": task.created_at.isoformat() if task.created_at else datetime.utcnow().isoformat(),
            "updated_at": task.updated_at.isoformat() if task.updated_at else datetime.utcnow().isoformat()
        }
        
        await enhanced_ui_analysis_service.redis_client.setex(
            redis_key,
            30 * 24 * 3600,  # 30天过期
            json.dumps(redis_data, ensure_ascii=False)
        )
        
        logger.info(f"Stored test task {task.id} to Redis")
        return True
        
    except Exception as e:
        logger.error(f"Failed to store test task {task.id} to Redis: {e}")
        return False


async def delete_test_task_from_redis(task_id: int) -> bool:
    """
    从 Redis 删除测试任务
    
    Args:
        task_id: 测试任务ID
        
    Returns:
        bool: 是否删除成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            return False
        
        redis_key = f"test_task:{task_id}"
        await enhanced_ui_analysis_service.redis_client.delete(redis_key)
        
        logger.info(f"Deleted test task {task_id} from Redis")
        return True
        
    except Exception as e:
        logger.error(f"Failed to delete test task {task_id} from Redis: {e}")
        return False


async def store_test_report_to_redis(report: Any) -> bool:
    """
    存储测试报告到 Redis
    
    Args:
        report: TestReport 模型实例
        
    Returns:
        bool: 是否存储成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            logger.warning("Redis client not available, skipping storage")
            return False
        
        redis_key = f"test_report:{report.id}"
        redis_data = {
            "id": report.id,
            "task_id": report.task_id,
            "report_type": report.report_type,
            "report_path": report.report_path,
            "summary": report.summary,
            "total_tests": report.total_tests,
            "passed_tests": report.passed_tests,
            "failed_tests": report.failed_tests,
            "skipped_tests": report.skipped_tests,
            "duration": report.duration,
            "created_at": report.created_at.isoformat() if report.created_at else datetime.utcnow().isoformat()
        }
        
        await enhanced_ui_analysis_service.redis_client.setex(
            redis_key,
            30 * 24 * 3600,  # 30天过期
            json.dumps(redis_data, ensure_ascii=False)
        )
        
        logger.info(f"Stored test report {report.id} to Redis")
        return True
        
    except Exception as e:
        logger.error(f"Failed to store test report {report.id} to Redis: {e}")
        return False


async def store_test_case_to_redis(test_case: Any) -> bool:
    """
    存储测试用例到 Redis
    
    Args:
        test_case: TestCase 模型实例
        
    Returns:
        bool: 是否存储成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            logger.warning("Redis client not available, skipping storage")
            return False
        
        redis_key = f"test_case:{test_case.id}"
        redis_data = {
            "id": test_case.id,
            "project_id": test_case.project_id,
            "name": test_case.name,
            "description": test_case.description,
            "platform": test_case.platform.value if hasattr(test_case.platform, 'value') else str(test_case.platform),
            "test_type": test_case.test_type,
            "script_content": test_case.script_content,
            "script_language": test_case.script_language,
            "status": test_case.status.value if hasattr(test_case.status, 'value') else str(test_case.status),
            "created_by": test_case.created_by,
            "created_at": test_case.created_at.isoformat() if test_case.created_at else datetime.utcnow().isoformat(),
            "updated_at": test_case.updated_at.isoformat() if test_case.updated_at else datetime.utcnow().isoformat()
        }
        
        await enhanced_ui_analysis_service.redis_client.setex(
            redis_key,
            30 * 24 * 3600,  # 30天过期
            json.dumps(redis_data, ensure_ascii=False)
        )
        
        logger.info(f"Stored test case {test_case.id} to Redis")
        return True
        
    except Exception as e:
        logger.error(f"Failed to store test case {test_case.id} to Redis: {e}")
        return False


async def delete_test_case_from_redis(test_case_id: int) -> bool:
    """
    从 Redis 删除测试用例
    
    Args:
        test_case_id: 测试用例ID
        
    Returns:
        bool: 是否删除成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            return False
        
        redis_key = f"test_case:{test_case_id}"
        await enhanced_ui_analysis_service.redis_client.delete(redis_key)
        
        # 同时删除旧的脚本键（如果存在）
        script_key = f"test_case_script:{test_case_id}"
        await enhanced_ui_analysis_service.redis_client.delete(script_key)
        
        logger.info(f"Deleted test case {test_case_id} from Redis")
        return True
        
    except Exception as e:
        logger.error(f"Failed to delete test case {test_case_id} from Redis: {e}")
        return False


# ---------------------------------------------------------------------------
# 通用列表缓存工具
# ---------------------------------------------------------------------------

async def _ensure_redis_client():
    """确保全局 Redis 客户端已初始化。"""
    try:
        client = enhanced_ui_analysis_service.redis_client
        # 如果存在旧的/关闭的连接（可能绑定在已关闭的事件循环上），重建。
        if client is not None:
            try:
                if getattr(client, "closed", False):
                    await client.close()
                    enhanced_ui_analysis_service.redis_client = None
                else:
                    pool = getattr(client, "connection_pool", None)
                    if pool is not None and getattr(pool, "closed", False):
                        await client.close()
                        enhanced_ui_analysis_service.redis_client = None
            except Exception:
                enhanced_ui_analysis_service.redis_client = None

        await enhanced_ui_analysis_service.init_redis()
        return enhanced_ui_analysis_service.redis_client
    except Exception as exc:
        logger.error(f"Ensure redis client failed: {exc}")
        return None


async def _rebuild_redis_client():
    """强制重建Redis客户端，用于已关闭事件循环的兜底。"""
    try:
        from app.core.config import settings

        new_client = await redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        enhanced_ui_analysis_service.redis_client = new_client
        return new_client
    except Exception as exc:
        logger.error(f"Failed to rebuild Redis client: {exc}")
        return None


async def enqueue_store_list_cache(
    prefix: str,
    cache_key: str,
    data: Any,
    ttl_seconds: int = 300,
    fire_and_forget: bool = True,
) -> bool:
    """
    异步/队列化写入列表缓存。

    fire_and_forget=True 时，通过 Celery 快速投递到后台，不阻塞接口。
    """
    if not fire_and_forget:
        return await store_list_to_redis(prefix, cache_key, data, ttl_seconds)

    try:
        from app.tasks.cache_tasks import store_list_cache_task

        store_list_cache_task.apply_async(
            args=[prefix, cache_key, data],
            kwargs={"ttl_seconds": ttl_seconds},
            queue="default",
            priority=1,
        )
        return True
    except Exception as exc:
        logger.debug(
            f"Falling back to inline list cache write for {prefix}:{cache_key}: {exc}"
        )
        return await store_list_to_redis(prefix, cache_key, data, ttl_seconds)


async def enqueue_invalidate_list_cache(prefix: str, fire_and_forget: bool = True) -> bool:
    """
    异步/队列化失效列表缓存。
    """
    if not fire_and_forget:
        await invalidate_list_cache(prefix)
        return True

    try:
        from app.tasks.cache_tasks import invalidate_list_cache_task

        # 使用正确的任务名称和队列
        invalidate_list_cache_task.apply_async(args=[prefix], queue="default", priority=1)
        return True
    except Exception as exc:
        logger.debug(f"Falling back to inline cache invalidation for {prefix}: {exc}")
        # 在Celery worker环境中，如果事件循环不可用，则跳过缓存失效
        try:
            import asyncio
            asyncio.get_running_loop()
            await invalidate_list_cache(prefix)
        except RuntimeError:
            # 没有运行的事件循环，跳过缓存失效
            logger.warning(f"Skipping cache invalidation for {prefix} - no event loop available in Celery worker")
        except Exception as inner_exc:
            logger.error(f"Cache invalidation failed for {prefix}: {inner_exc}")
        return False


async def get_list_from_redis(prefix: str, cache_key: str) -> Optional[List[Any]]:
    """
    从 Redis 获取列表数据。
    
    Args:
        prefix: 列表类型前缀，如 'project_list'、'test_case_list'
        cache_key: 具体查询参数组合生成的 key 片段
    
    Returns:
        Optional[List[Any]]: 反序列化后的列表，如果不存在或出错则返回 None
    """
    try:
        client = await _ensure_redis_client()
        if not client:
            return None
        
        redis_key = f"{prefix}:{cache_key}"
        data = await client.get(redis_key)
        if not data:
            return None
        
        return json.loads(data)
    except Exception as e:
        logger.error(f"Failed to get list cache from Redis ({prefix}:{cache_key}): {e}")
        return None


async def store_list_to_redis(
    prefix: str,
    cache_key: str,
    data: Any,
    ttl_seconds: int = 300
) -> bool:
    """
    将列表数据存储到 Redis。
    
    Args:
        prefix: 列表类型前缀
        cache_key: 查询参数组合生成的 key 片段
        data: 可 JSON 序列化的数据（通常是 List[dict]）
        ttl_seconds: 过期时间，默认 5 分钟
    """
    try:
        client = await _ensure_redis_client()
        if not client:
            logger.warning("Redis client not available, skip list cache storage")
            return False
        
        redis_key = f"{prefix}:{cache_key}"
        # 统一处理datetime等不可序列化对象
        def _default(o):
            try:
                if isinstance(o, datetime):
                    return o.isoformat()
            except Exception:
                pass
            return str(o)

        payload = json.dumps(data, ensure_ascii=False, default=_default)

        try:
            await client.setex(redis_key, ttl_seconds, payload)
            logger.debug(f"Stored list cache to Redis: {redis_key} (ttl={ttl_seconds}s)")
            return True
        except RuntimeError as loop_err:
            if "Event loop is closed" in str(loop_err):
                rebuilt = await _rebuild_redis_client()
                if not rebuilt:
                    raise
                await rebuilt.setex(redis_key, ttl_seconds, payload)
                logger.debug(f"Stored list cache to Redis after rebuild: {redis_key} (ttl={ttl_seconds}s)")
                return True
            raise
    except Exception as e:
        logger.error(f"Failed to store list cache to Redis ({prefix}:{cache_key}): {e}")
        return False


async def invalidate_list_cache(prefix: str) -> None:
    """
    失效某一类列表缓存（根据前缀删除所有匹配的键）。
    
    Args:
        prefix: 列表类型前缀，如 'project_list'
    """
    try:
        client = await _ensure_redis_client()
        if not client:
            return
        
        pattern = f"{prefix}:*"
        # 使用 scan_iter 避免阻塞 Redis
        async for key in client.scan_iter(match=pattern):
            try:
                await client.delete(key)
            except Exception as e:  # 单个 key 失败不影响整体
                logger.debug(f"Failed to delete cache key {key}: {e}")
        
        logger.info(f"Invalidated list cache with prefix '{prefix}'")
    except Exception as e:
        logger.error(f"Failed to invalidate list cache for prefix '{prefix}': {e}")


async def store_static_summary(
    prefix: str,
    cache_key: str,
    data: Any,
    ttl_seconds: int = 3600,
) -> bool:
    """
    存储静态摘要（默认1小时刷新一次），用于大列表的轻量概览。
    """
    try:
        client = await _ensure_redis_client()
        if not client:
            logger.warning("Redis client not available, skip summary cache storage")
            return False

        redis_key = f"{prefix}:summary:{cache_key}"
        try:
            await client.setex(
                redis_key,
                ttl_seconds,
                json.dumps(data, ensure_ascii=False),
            )
            logger.debug(f"Stored summary cache to Redis: {redis_key} (ttl={ttl_seconds}s)")
            return True
        except RuntimeError as loop_err:
            if "Event loop is closed" in str(loop_err):
                rebuilt = await _rebuild_redis_client()
                if not rebuilt:
                    raise
                await rebuilt.setex(
                    redis_key,
                    ttl_seconds,
                    json.dumps(data, ensure_ascii=False),
                )
                logger.debug(f"Stored summary cache to Redis after rebuild: {redis_key} (ttl={ttl_seconds}s)")
                return True
            raise
    except Exception as exc:
        logger.error(f"Failed to store summary cache for {prefix}:{cache_key}: {exc}")
        return False


async def get_static_summary(prefix: str, cache_key: str) -> Optional[Dict[str, Any]]:
    """
    获取静态摘要。
    """
    try:
        client = await _ensure_redis_client()
        if not client:
            return None

        redis_key = f"{prefix}:summary:{cache_key}"
        try:
            data = await client.get(redis_key)
        except RuntimeError as loop_err:
            if "Event loop is closed" in str(loop_err):
                rebuilt = await _rebuild_redis_client()
                if not rebuilt:
                    raise
                data = await rebuilt.get(redis_key)
            else:
                raise
        if not data:
            return None
        return json.loads(data)
    except Exception as exc:
        logger.error(f"Failed to fetch summary cache for {prefix}:{cache_key}: {exc}")
        return None


async def enqueue_store_static_summary(
    prefix: str,
    cache_key: str,
    data: Any,
    ttl_seconds: int = 3600,
    fire_and_forget: bool = True,
) -> bool:
    """
    异步/队列化写入静态摘要缓存。
    """
    if not fire_and_forget:
        return await store_static_summary(prefix, cache_key, data, ttl_seconds)

    try:
        from app.tasks.cache_tasks import store_summary_cache_task

        store_summary_cache_task.apply_async(
            args=[prefix, cache_key, data],
            kwargs={"ttl_seconds": ttl_seconds},
            queue="default",
            priority=1,
        )
        return True
    except Exception as exc:
        logger.debug(f"Falling back to inline summary write for {prefix}:{cache_key}: {exc}")
        return await store_static_summary(prefix, cache_key, data, ttl_seconds)


async def get_test_task_from_redis(task_id: int) -> Optional[Dict[str, Any]]:
    """
    从 Redis 获取测试任务
    
    Args:
        task_id: 测试任务ID
        
    Returns:
        Optional[Dict]: 任务数据，如果不存在则返回 None
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            return None
        
        redis_key = f"test_task:{task_id}"
        data = await enhanced_ui_analysis_service.redis_client.get(redis_key)
        
        if data:
            return json.loads(data)
        
        return None
        
    except Exception as e:
        logger.error(f"Failed to get test task {task_id} from Redis: {e}")
        return None


async def get_test_report_from_redis(report_id: int) -> Optional[Dict[str, Any]]:
    """
    从 Redis 获取测试报告
    
    Args:
        report_id: 测试报告ID
        
    Returns:
        Optional[Dict]: 报告数据，如果不存在则返回 None
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            return None
        
        redis_key = f"test_report:{report_id}"
        data = await enhanced_ui_analysis_service.redis_client.get(redis_key)
        
        if data:
            return json.loads(data)
        
        return None
        
    except Exception as e:
        logger.error(f"Failed to get test report {report_id} from Redis: {e}")
        return None


async def get_test_case_from_redis(test_case_id: int) -> Optional[Dict[str, Any]]:
    """
    从 Redis 获取测试用例
    
    Args:
        test_case_id: 测试用例ID
        
    Returns:
        Optional[Dict]: 测试用例数据，如果不存在则返回 None
    """
    try:
        await enhanced_ui_analysis_service.init_redis()
        
        if not enhanced_ui_analysis_service.redis_client:
            return None
        
        redis_key = f"test_case:{test_case_id}"
        data = await enhanced_ui_analysis_service.redis_client.get(redis_key)
        
        if data:
            return json.loads(data)
        
        return None
        
    except Exception as e:
        logger.error(f"Failed to get test case {test_case_id} from Redis: {e}")
        return None


def store_script_generation_task_to_redis_sync(task: Any) -> bool:
    """
    存储脚本生成任务到 Redis (同步版本)

    Args:
        task: ScriptGenerationTask 模型实例

    Returns:
        bool: 是否存储成功
    """
    try:
        import redis
        import json
        from app.core.config import settings

        # 直接创建Redis客户端，避免异步服务初始化问题
        redis_client = redis.from_url(
            settings.CELERY_BROKER_URL,
            decode_responses=True,
            password="redis123456"
        )

        # 构建存储数据
        task_data = {
            "id": task.id,
            "project_id": task.project_id,
            "task_name": task.task_name,
            "status": task.status,
            "total_scenarios": task.total_scenarios,
            "completed_scenarios": task.completed_scenarios,
            "current_scenario": task.current_scenario,
            "progress_percentage": task.progress_percentage,
            "platform": task.platform,
            "error_message": task.error_message,
            "celery_task_id": task.celery_task_id,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        }

        # 存储到 Redis，设置过期时间为24小时
        redis_key = f"script_generation_task:{task.id}"
        redis_client.setex(
            redis_key,
            86400,  # 24小时
            json.dumps(task_data, ensure_ascii=False, default=str)
        )

        logger.debug(f"Stored script generation task {task.id} to Redis (sync)")
        return True

    except Exception as e:
        logger.error(f"Failed to store script generation task {task.id} to Redis (sync): {e}")
        return False


async def store_script_generation_task_to_redis(task: Any) -> bool:
    """
    存储脚本生成任务到 Redis (异步版本)

    Args:
        task: ScriptGenerationTask 模型实例

    Returns:
        bool: 是否存储成功
    """
    try:
        await enhanced_ui_analysis_service.init_redis()

        if not enhanced_ui_analysis_service.redis_client:
            logger.warning("Redis client not available for script generation task storage")
            return False

        # 构建存储数据
        task_data = {
            "id": task.id,
            "project_id": task.project_id,
            "task_name": task.task_name,
            "status": task.status,
            "total_scenarios": task.total_scenarios,
            "completed_scenarios": task.completed_scenarios,
            "current_scenario": task.current_scenario,
            "progress_percentage": task.progress_percentage,
            "platform": task.platform,
            "error_message": task.error_message,
            "celery_task_id": task.celery_task_id,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        }

        # 存储到 Redis，设置过期时间为24小时
        redis_key = f"script_generation_task:{task.id}"
        await enhanced_ui_analysis_service.redis_client.setex(
            redis_key,
            86400,  # 24小时
            json.dumps(task_data, ensure_ascii=False, default=str)
        )

        logger.debug(f"Stored script generation task {task.id} to Redis")
        return True

    except Exception as e:
        logger.error(f"Failed to store script generation task {task.id} to Redis: {e}")
        return False
