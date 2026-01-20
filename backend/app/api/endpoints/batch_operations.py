"""
批量操作API端点
支持批量删除、执行、更新等操作
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from loguru import logger

from app.core.database import get_db
from app.models.test_case import TestCase
from app.models.test_task import TestTask, TaskStatus
from app.tasks.batch_operation_tasks import process_batch_operation_task

router = APIRouter()
MAX_BATCH_ENTITY_IDS = 5000
DEFAULT_SHARD_SIZE = 100


class BatchOperationRequest(BaseModel):
    """批量操作请求"""
    entity_type: str = Field(..., description="实体类型：test_case, test_task")
    entity_ids: List[int] = Field(..., description="实体ID列表")
    operation: str = Field(..., description="操作类型：delete, execute, update")
    update_data: Optional[Dict[str, Any]] = Field(None, description="更新数据（仅用于update操作）")
    shard_size: Optional[int] = Field(
        None,
        ge=1,
        le=500,
        description="分片大小，默认100；用于限制单批次处理量，避免长事务",
    )


class BatchOperationResponse(BaseModel):
    """批量操作响应"""
    operation_id: int
    operation_type: str
    entity_type: str
    total_count: int
    success_count: int
    failed_count: int
    status: str
    result: Dict[str, Any]
    created_at: datetime


@router.post("/batch", response_model=BatchOperationResponse, status_code=status.HTTP_202_ACCEPTED)
async def batch_operation(
    request: BatchOperationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    执行批量操作
    
    Args:
        request: 批量操作请求
        background_tasks: 后台任务
        db: 数据库会话
        
    Returns:
        批量操作响应
    """
    # 验证操作类型
    valid_operations = ["delete", "execute", "update"]
    if request.operation not in valid_operations:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid operation. Must be one of: {valid_operations}"
        )
    
    # 验证实体类型
    valid_entity_types = ["test_case", "test_task"]
    if request.entity_type not in valid_entity_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid entity_type. Must be one of: {valid_entity_types}"
        )

    # 基础限流：保护接口避免一次性传入过大ID列表
    if len(request.entity_ids) > MAX_BATCH_ENTITY_IDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many entity ids, max supported is {MAX_BATCH_ENTITY_IDS}"
        )
    
    # 创建批量操作记录
    # 注意：BatchOperation模型需要先定义OperationStatus枚举
    from app.models.batch_operation import BatchOperation, OperationStatus
    
    batch_op = BatchOperation(
        operation_type=request.operation,
        entity_type=request.entity_type,
        total_count=len(request.entity_ids),
        status=OperationStatus.PENDING.value
    )
    
    db.add(batch_op)
    await db.commit()
    await db.refresh(batch_op)
    
    # 在后台执行批量操作（Celery）
    shard_size = request.shard_size or DEFAULT_SHARD_SIZE
    try:
        process_batch_operation_task.apply_async(
            args=[
                batch_op.id,
                request.operation,
                request.entity_type,
                request.entity_ids,
                request.update_data,
                shard_size,
            ],
            queue="default",
            priority=3,
        )
    except Exception as exc:
        logger.error(f"Failed to enqueue batch operation {batch_op.id}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to enqueue batch operation: {exc}",
        )
    
    return {
        "operation_id": batch_op.id,
        "operation_type": request.operation,
        "entity_type": request.entity_type,
        "total_count": len(request.entity_ids),
        "success_count": 0,
        "failed_count": 0,
        "status": "pending",
        "result": {},
        "created_at": batch_op.created_at
    }


async def execute_batch_operation(
    operation_id: int,
    operation: str,
    entity_type: str,
    entity_ids: List[int],
    update_data: Optional[Dict[str, Any]] = None
):
    """
    执行批量操作（后台任务）
    
    Args:
        operation_id: 操作ID
        operation: 操作类型
        entity_type: 实体类型
        entity_ids: 实体ID列表
        update_data: 更新数据
    """
    from app.core.database import AsyncSessionLocal
    from app.models.batch_operation import BatchOperation, OperationStatus
    
    async with AsyncSessionLocal() as db:
        try:
            # 获取操作记录
            result = await db.execute(
                select(BatchOperation).where(BatchOperation.id == operation_id)
            )
            batch_op = result.scalar_one_or_none()
            if not batch_op:
                logger.error(f"Batch operation {operation_id} not found")
                return
            
            batch_op.status = OperationStatus.RUNNING.value
            await db.commit()
            
            success_count = 0
            failed_count = 0
            results = {
                "success": [],
                "failed": []
            }
            
            # 执行操作
            for entity_id in entity_ids:
                try:
                    if operation == "delete":
                        success = await _batch_delete(db, entity_type, entity_id)
                    elif operation == "execute":
                        success = await _batch_execute(db, entity_type, entity_id)
                    elif operation == "update":
                        success = await _batch_update(db, entity_type, entity_id, update_data)
                    else:
                        success = False
                    
                    if success:
                        success_count += 1
                        results["success"].append(entity_id)
                    else:
                        failed_count += 1
                        results["failed"].append(entity_id)
                except Exception as e:
                    logger.error(f"Error processing {entity_type}:{entity_id}: {e}")
                    failed_count += 1
                    results["failed"].append({"id": entity_id, "error": str(e)})
            
            # 更新操作记录
            batch_op.success_count = success_count
            batch_op.failed_count = failed_count
            batch_op.status = OperationStatus.COMPLETED.value
            batch_op.result = results
            batch_op.completed_at = datetime.utcnow()
            
            await db.commit()
            logger.info(f"Batch operation {operation_id} completed: {success_count} success, {failed_count} failed")
            
        except Exception as e:
            logger.error(f"Batch operation {operation_id} failed: {e}")
            try:
                result = await db.execute(
                    select(BatchOperation).where(BatchOperation.id == operation_id)
                )
                batch_op = result.scalar_one_or_none()
                if batch_op:
                    batch_op.status = OperationStatus.FAILED.value
                    batch_op.result = {"error": str(e)}
                    await db.commit()
            except Exception as commit_error:
                logger.error(f"Failed to update batch operation status: {commit_error}")


async def _batch_delete(db: AsyncSession, entity_type: str, entity_id: int) -> bool:
    """批量删除"""
    try:
        if entity_type == "test_case":
            result = await db.execute(select(TestCase).where(TestCase.id == entity_id))
            entity = result.scalar_one_or_none()
        elif entity_type == "test_task":
            result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
            entity = result.scalar_one_or_none()
        else:
            return False
        
        if entity:
            await db.delete(entity)
            await db.commit()
            return True
        return False
    except Exception as e:
        logger.error(f"Failed to delete {entity_type}:{entity_id}: {e}")
        await db.rollback()
        return False


async def _batch_execute(db: AsyncSession, entity_type: str, entity_id: int) -> bool:
    """批量执行"""
    try:
        if entity_type == "test_task":
            result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
            task = result.scalar_one_or_none()
            if task and task.status == TaskStatus.PENDING:
                from app.tasks.test_execution import execute_test_task
                from app.tasks.celery_app import EXECUTION_TASK_PRIORITY

                execute_test_task.apply_async(
                    args=[entity_id],
                    queue="execution",
                    priority=EXECUTION_TASK_PRIORITY,
                )
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.utcnow()
                await db.commit()
                return True
        return False
    except Exception as e:
        logger.error(f"Failed to execute {entity_type}:{entity_id}: {e}")
        await db.rollback()
        return False


async def _batch_update(
    db: AsyncSession,
    entity_type: str,
    entity_id: int,
    update_data: Dict[str, Any]
) -> bool:
    """批量更新"""
    try:
        if entity_type == "test_case":
            result = await db.execute(select(TestCase).where(TestCase.id == entity_id))
            entity = result.scalar_one_or_none()
        elif entity_type == "test_task":
            result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
            entity = result.scalar_one_or_none()
        else:
            return False
        
        if entity and update_data:
            for key, value in update_data.items():
                if hasattr(entity, key):
                    setattr(entity, key, value)
            await db.commit()
            return True
        return False
    except Exception as e:
        logger.error(f"Failed to update {entity_type}:{entity_id}: {e}")
        await db.rollback()
        return False


@router.get("/batch/{operation_id}", response_model=BatchOperationResponse)
async def get_batch_operation(
    operation_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取批量操作状态"""
    from app.models.batch_operation import BatchOperation
    
    result = await db.execute(
        select(BatchOperation).where(BatchOperation.id == operation_id)
    )
    batch_op = result.scalar_one_or_none()
    
    if not batch_op:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch operation not found"
        )
    
    return batch_op
