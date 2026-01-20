"""
批量操作Celery任务
将大批量删除/更新/执行交由后台worker处理，前端只拿到 operation_id 轮询。
"""
import asyncio
from typing import Any, Dict, List, Optional

from loguru import logger

from app.tasks.celery_app import celery_app


def _run_async(coro):
    """统一的 asyncio.run 封装，确保异常被日志记录。"""
    try:
        asyncio.run(coro)
    except Exception as exc:  # pragma: no cover - 运行时日志即可
        logger.error(f"Batch operation task failed: {exc}")


@celery_app.task(name="app.tasks.batch_operation_tasks.process_batch_operation")
def process_batch_operation_task(
    operation_id: int,
    operation: str,
    entity_type: str,
    entity_ids: List[int],
    update_data: Optional[Dict[str, Any]] = None,
    shard_size: Optional[int] = None,
):
    """
    处理批量操作（分片 + 后台）。
    """

    async def _run():
        from app.services.batch_operation_executor import run_batch_operation

        await run_batch_operation(
            operation_id=operation_id,
            operation=operation,
            entity_type=entity_type,
            entity_ids=entity_ids,
            update_data=update_data,
            shard_size=shard_size,
        )

    _run_async(_run())
