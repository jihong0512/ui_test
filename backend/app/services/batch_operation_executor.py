"""
批量操作执行器

将大批量删除/更新/执行的工作移动到 Celery 后台，并做分片提交与缓存同步，
避免接口请求线程被长事务阻塞。
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.batch_operation import BatchOperation, OperationStatus
from app.models.test_case import TestCase
from app.models.test_task import TestTask, TaskStatus
from app.tasks.celery_app import EXECUTION_TASK_PRIORITY
from app.utils.redis_storage import (
    delete_test_case_from_redis,
    delete_test_task_from_redis,
    invalidate_list_cache,
)

DEFAULT_SHARD_SIZE = 100
MAX_SHARD_SIZE = 500
PROGRESS_FLUSH_DELAY_SECONDS = 0.05


async def _delete_entity(
    db: AsyncSession,
    entity_type: str,
    entity_id: int,
    invalidations: set[str],
) -> bool:
    """删除实体并同步缓存（不提交事务，由上层控制）。"""
    if entity_type == "test_case":
        result = await db.execute(select(TestCase).where(TestCase.id == entity_id))
        entity = result.scalar_one_or_none()
        if entity:
            await db.delete(entity)
            invalidations.add("test_case_list")
            await delete_test_case_from_redis(entity_id)
            return True
        return False

    if entity_type == "test_task":
        result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
        entity = result.scalar_one_or_none()
        if entity:
            await db.delete(entity)
            invalidations.add("test_task_list")
            await delete_test_task_from_redis(entity_id)
            return True
        return False

    return False


async def _execute_entity(db: AsyncSession, entity_type: str, entity_id: int) -> bool:
    """启动执行类操作。"""
    if entity_type != "test_task":
        return False

    result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
    task = result.scalar_one_or_none()
    if task and task.status == TaskStatus.PENDING:
        from app.tasks.test_execution import execute_test_task

        task.status = TaskStatus.RUNNING
        task.started_at = datetime.utcnow()
        await db.flush()

        execute_test_task.apply_async(
            args=[entity_id],
            queue="execution",
            priority=EXECUTION_TASK_PRIORITY,
        )
        return True

    return False


async def _update_entity(
    db: AsyncSession,
    entity_type: str,
    entity_id: int,
    update_data: Dict[str, Any],
    invalidations: set[str],
) -> bool:
    """更新实体。"""
    target_model = TestCase if entity_type == "test_case" else TestTask if entity_type == "test_task" else None
    if target_model is None:
        return False

    result = await db.execute(select(target_model).where(target_model.id == entity_id))
    entity = result.scalar_one_or_none()
    if not entity:
        return False

    for key, value in update_data.items():
        if hasattr(entity, key):
            setattr(entity, key, value)
    await db.flush()

    if entity_type == "test_case":
        invalidations.add("test_case_list")
    elif entity_type == "test_task":
        invalidations.add("test_task_list")

    return True


def _normalize_shard_size(raw_size: Optional[int]) -> int:
    if raw_size is None:
        return DEFAULT_SHARD_SIZE
    return max(1, min(raw_size, MAX_SHARD_SIZE))


def _record_failure(results: Dict[str, Any], entity_id: int, error: Optional[str] = None):
    if error:
        results["failed"].append({"id": entity_id, "error": error})
    else:
        results["failed"].append(entity_id)


async def _flush_progress(
    db: AsyncSession,
    batch_op: BatchOperation,
    success_count: int,
    failed_count: int,
    processed: int,
    total: int,
):
    batch_op.success_count = success_count
    batch_op.failed_count = failed_count
    batch_op.result = {
        "progress": {
            "completed": processed,
            "total": total,
            "failed": failed_count,
        }
    }
    await db.commit()


async def run_batch_operation(
    operation_id: int,
    operation: str,
    entity_type: str,
    entity_ids: List[int],
    update_data: Optional[Dict[str, Any]] = None,
    shard_size: Optional[int] = None,
):
    """
    在后台执行批量操作，分片提交并同步缓存。
    """
    shard_size = _normalize_shard_size(shard_size)
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(BatchOperation).where(BatchOperation.id == operation_id))
        batch_op = result.scalar_one_or_none()
        if not batch_op:
            logger.error(f"Batch operation {operation_id} not found")
            return

        batch_op.status = OperationStatus.RUNNING.value
        await db.commit()

        success_count = 0
        failed_count = 0
        results: Dict[str, Any] = {"success": [], "failed": []}
        invalidations: set[str] = set()

        try:
            for index, entity_id in enumerate(entity_ids):
                try:
                    if operation == "delete":
                        success = await _delete_entity(db, entity_type, entity_id, invalidations)
                    elif operation == "execute":
                        success = await _execute_entity(db, entity_type, entity_id)
                    elif operation == "update":
                        success = await _update_entity(db, entity_type, entity_id, update_data or {}, invalidations)
                    else:
                        success = False

                    if success:
                        success_count += 1
                        results["success"].append(entity_id)
                    else:
                        failed_count += 1
                        _record_failure(results, entity_id)
                except Exception as exc:  # 粒度较粗的守护，保证后续任务继续
                    failed_count += 1
                    _record_failure(results, entity_id, str(exc))
                    logger.error(f"Batch operation {operation_id} failed on {entity_type}:{entity_id}: {exc}")

                processed = index + 1
                if processed % shard_size == 0:
                    await _flush_progress(db, batch_op, success_count, failed_count, processed, len(entity_ids))
                    await asyncio.sleep(PROGRESS_FLUSH_DELAY_SECONDS)

            # 最终写入结果
            batch_op.success_count = success_count
            batch_op.failed_count = failed_count
            batch_op.status = OperationStatus.COMPLETED.value
            batch_op.result = results
            batch_op.completed_at = datetime.utcnow()
            await db.commit()

            # 批量失效列表缓存，避免频繁命中 Redis
            for prefix in invalidations:
                try:
                    await invalidate_list_cache(prefix)
                except Exception as exc:
                    logger.warning(f"Failed to invalidate cache {prefix} after batch operation {operation_id}: {exc}")

            logger.info(
                "Batch operation %s completed with %s success, %s failed",
                operation_id,
                success_count,
                failed_count,
            )
        except Exception as exc:
            logger.error(f"Batch operation {operation_id} aborted: {exc}")
            batch_op.status = OperationStatus.FAILED.value
            batch_op.result = {"error": str(exc)}
            await db.commit()
