"""
测试任务管理API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import json
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.core.pagination import MAX_LIST_LIMIT
from app.models.user import User
from app.models.test_task import TestTask, ExecutionType, TaskStatus
from app.models.project import PlatformEnum
from app.tasks.celery_app import EXECUTION_TASK_PRIORITY
from app.utils.redis_storage import get_static_summary, enqueue_store_static_summary

router = APIRouter()


def _parse_id_list(value: Any, *, allow_empty: bool = False) -> List[int]:
    """将各种输入格式标准化为整数列表"""
    if value is None:
        return [] if allow_empty else []
    
    if isinstance(value, list):
        normalized: List[int] = []
        for item in value:
            try:
                normalized.append(int(item))
            except (TypeError, ValueError):
                continue
        return normalized if normalized or allow_empty else []
    
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        # 优先尝试JSON解析
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return _parse_id_list(parsed, allow_empty=allow_empty)
        except json.JSONDecodeError:
            pass
        # 回退到逗号分隔解析
        candidates = [
            part.strip()
            for part in stripped.split(",")
            if part.strip()
        ]
        normalized: List[int] = []
        for candidate in candidates:
            if candidate.isdigit() or (candidate.startswith("-") and candidate[1:].isdigit()):
                normalized.append(int(candidate))
        return normalized if normalized or allow_empty else []
    
    try:
        return [int(value)]
    except (TypeError, ValueError):
        return []


class TestTaskCreate(BaseModel):
    """测试任务创建模型"""
    name: str
    project_id: Optional[int] = None
    platform: PlatformEnum
    test_case_ids: Optional[List[int]] = None
    execution_type: ExecutionType = ExecutionType.IMMEDIATE
    scheduled_time: Optional[datetime] = None
    device_id: Optional[str] = None  # 设备ID
    device_type: Optional[str] = None  # 设备类型（android/ios/web）

    @field_validator("test_case_ids", mode="before")
    @classmethod
    def normalize_test_case_ids(cls, value: Any) -> Optional[List[int]]:
        if value is None or value == '':
            return None
        parsed_ids = _parse_id_list(value, allow_empty=True)
        return parsed_ids if parsed_ids else None


class TestTaskUpdate(BaseModel):
    """测试任务更新模型"""
    name: Optional[str] = None
    status: Optional[TaskStatus] = None
    scheduled_time: Optional[datetime] = None


class TestTaskResponse(BaseModel):
    """测试任务响应模型"""
    id: int
    name: str
    project_id: int
    platform: PlatformEnum
    test_case_ids: List[int] = Field(default_factory=list)
    execution_type: ExecutionType
    scheduled_time: Optional[datetime]
    status: TaskStatus
    progress: int
    result: Optional[Dict[str, Any]]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_by: Optional[int]
    task_type: Optional[str] = "test"
    crawl_config: Optional[Dict[str, Any]] = None
    screenshot_count: Optional[int] = 0
    total_screenshots: Optional[int] = 0
    device_id: Optional[str] = None
    device_type: Optional[str] = None
    execution_log: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

    @field_validator("test_case_ids", mode="before")
    @classmethod
    def normalize_response_test_case_ids(cls, value: Any) -> List[int]:
        return _parse_id_list(value, allow_empty=True)


@router.post("/", response_model=TestTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_test_task(
    task_data: TestTaskCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建测试任务"""
    new_task = TestTask(
        name=task_data.name,
        project_id=task_data.project_id,
        platform=task_data.platform,
        test_case_ids=task_data.test_case_ids,
        execution_type=task_data.execution_type,
        scheduled_time=task_data.scheduled_time,
        device_id=task_data.device_id,
        device_type=task_data.device_type,
        created_by=None
    )
    
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    
    # 存储到 Redis
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(new_task)
    
    # 如果是立即执行，触发Celery任务
    if task_data.execution_type == ExecutionType.IMMEDIATE:
        from app.tasks.test_execution import execute_test_task
        execute_test_task.apply_async(
            args=[new_task.id],
            queue="execution",
            priority=EXECUTION_TASK_PRIORITY,
        )
        # 立即标记为运行中，避免前端长时间看到 pending
        new_task.status = TaskStatus.RUNNING
        new_task.started_at = datetime.utcnow()
        await db.commit()
        await db.refresh(new_task)
        # 更新 Redis 中的任务状态
        await store_test_task_to_redis(new_task)
    
    return new_task


@router.get("/", response_model=List[TestTaskResponse])
async def list_test_tasks(
    project_id: Optional[int] = Query(None, alias="project_id"),
    platform: Optional[str] = Query(None, alias="platform"),
    status: Optional[str] = Query(None, alias="status"),
    task_status: Optional[str] = Query(None, alias="task_status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    summary_only: bool = Query(
        False,
        description="仅返回任务统计摘要，减少大列表传输"
    ),
    db: AsyncSession = Depends(get_db)
):
    """获取测试任务列表"""
    from loguru import logger
    try:
        filters = []
        platform_enum = None
        task_status_enum = None

        if project_id:
            filters.append(TestTask.project_id == project_id)
        
        # 处理 platform 参数 - 支持忽略大小写筛选
        if platform:
            platform_lower = platform.lower()
            filters.append(func.lower(TestTask.platform) == platform_lower)
        
        # 处理 status 参数（兼容前端传递的 status 和 task_status）
        status_value = status or task_status
        if status_value:
            try:
                task_status_enum = TaskStatus(status_value.lower())
                filters.append(TestTask.status == task_status_enum)
            except ValueError:
                logger.warning(f"Invalid status value: {status_value}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid status value: {status_value}. Must be one of: {[e.value for e in TaskStatus]}"
                )

        summary_cache_key = f"{project_id if project_id is not None else 'all'}:{platform_enum.value if platform_enum else 'all'}:{task_status_enum.value if task_status_enum else 'all'}"
        if summary_only:
            cached_summary = await get_static_summary("test_task_list", summary_cache_key)
            if cached_summary:
                return cached_summary

        total_query = select(func.count()).select_from(TestTask)
        status_query = select(TestTask.status, func.count().label("count")).select_from(TestTask)
        if filters:
            total_query = total_query.where(*filters)
            status_query = status_query.where(*filters)
        status_query = status_query.group_by(TestTask.status)

        total_count = (await db.execute(total_query)).scalar_one() or 0
        status_rows = (await db.execute(status_query)).all()
        status_breakdown = {
            (row.status.value if hasattr(row.status, "value") else str(row.status)): row.count or 0
            for row in status_rows
        }
        summary_payload = {
            "scope": summary_cache_key,
            "total": total_count,
            "status_breakdown": status_breakdown,
        }
        if summary_only:
            await enqueue_store_static_summary("test_task_list", summary_cache_key, summary_payload)
            return summary_payload

        query = select(TestTask)
        if filters:
            query = query.where(*filters)

        # 先排序，再分页，避免某些数据库/驱动报错
        query = query.order_by(TestTask.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        tasks = result.scalars().all()
        
        # 尝试从 Redis 获取更新的数据，如果 Redis 中有则使用 Redis 数据
        from app.utils.redis_storage import get_test_task_from_redis, store_test_task_to_redis
        from datetime import datetime
        
        optimized_tasks = []
        for task in tasks:
            redis_data = await get_test_task_from_redis(task.id)
            if redis_data:
                # 使用 Redis 数据创建临时对象
                optimized_task = TestTask(
                    id=redis_data["id"],
                    name=redis_data["name"],
                    project_id=redis_data["project_id"],
                    platform=PlatformEnum(redis_data["platform"]),
                    test_case_ids=redis_data.get("test_case_ids", []),
                    execution_type=ExecutionType(redis_data["execution_type"]),
                    scheduled_time=datetime.fromisoformat(redis_data["scheduled_time"]) if redis_data.get("scheduled_time") else None,
                    status=TaskStatus(redis_data["status"]),
                    progress=redis_data.get("progress", 0),
                    result=redis_data.get("result"),
                    error_message=redis_data.get("error_message"),
                    started_at=datetime.fromisoformat(redis_data["started_at"]) if redis_data.get("started_at") else None,
                    completed_at=datetime.fromisoformat(redis_data["completed_at"]) if redis_data.get("completed_at") else None,
                    created_by=redis_data.get("created_by"),
                    task_type=redis_data.get("task_type"),
                    crawl_config=redis_data.get("crawl_config"),
                    screenshot_count=redis_data.get("screenshot_count", 0),
                    total_screenshots=redis_data.get("total_screenshots", 0),
                    device_id=redis_data.get("device_id"),
                    device_type=redis_data.get("device_type"),
                    execution_log=redis_data.get("execution_log", ""),
                    created_at=datetime.fromisoformat(redis_data["created_at"]) if redis_data.get("created_at") else task.created_at,
                    updated_at=datetime.fromisoformat(redis_data["updated_at"]) if redis_data.get("updated_at") else task.updated_at
                )
                optimized_tasks.append(optimized_task)
            else:
                # Redis 中没有，使用数据库数据并存储到 Redis
                await store_test_task_to_redis(task)
                optimized_tasks.append(task)
        
        try:
            await enqueue_store_static_summary("test_task_list", summary_cache_key, summary_payload)
        except Exception:
            pass

        return optimized_tasks
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in list_test_tasks: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch test tasks: {str(e)}"
        )


@router.get("/{task_id}", response_model=TestTaskResponse)
async def get_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取测试任务详情 - 优先从 Redis 获取"""
    # 优先从 Redis 获取
    from app.utils.redis_storage import get_test_task_from_redis, store_test_task_to_redis
    redis_data = await get_test_task_from_redis(task_id)
    
    if redis_data:
        # 将 Redis 数据转换为 TestTask 对象
        from app.models.test_task import TestTask, ExecutionType, TaskStatus
        from datetime import datetime
        
        # 创建临时对象用于返回
        task = TestTask(
            id=redis_data["id"],
            name=redis_data["name"],
            project_id=redis_data["project_id"],
            platform=PlatformEnum(redis_data["platform"]),
            test_case_ids=redis_data.get("test_case_ids", []),
            execution_type=ExecutionType(redis_data["execution_type"]),
            scheduled_time=datetime.fromisoformat(redis_data["scheduled_time"]) if redis_data.get("scheduled_time") else None,
            status=TaskStatus(redis_data["status"]),
            progress=redis_data.get("progress", 0),
            result=redis_data.get("result"),
            error_message=redis_data.get("error_message"),
            started_at=datetime.fromisoformat(redis_data["started_at"]) if redis_data.get("started_at") else None,
            completed_at=datetime.fromisoformat(redis_data["completed_at"]) if redis_data.get("completed_at") else None,
            created_by=redis_data.get("created_by"),
            task_type=redis_data.get("task_type"),
            crawl_config=redis_data.get("crawl_config"),
            screenshot_count=redis_data.get("screenshot_count", 0),
            total_screenshots=redis_data.get("total_screenshots", 0),
            device_id=redis_data.get("device_id"),
            device_type=redis_data.get("device_type"),
            execution_log=redis_data.get("execution_log", ""),
            created_at=datetime.fromisoformat(redis_data["created_at"]) if redis_data.get("created_at") else datetime.utcnow(),
            updated_at=datetime.fromisoformat(redis_data["updated_at"]) if redis_data.get("updated_at") else datetime.utcnow()
        )
        return task
    
    # Redis 中没有，从数据库获取
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 存储到 Redis 以便下次查询
    await store_test_task_to_redis(task)
    
    return task


@router.put("/{task_id}", response_model=TestTaskResponse)
async def update_test_task(
    task_id: int,
    task_data: TestTaskUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 更新字段
    if task_data.name is not None:
        task.name = task_data.name
    if task_data.status is not None:
        task.status = task_data.status
    if task_data.scheduled_time is not None:
        task.scheduled_time = task_data.scheduled_time
    
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    return task


@router.post("/{task_id}/start", response_model=TestTaskResponse)
async def start_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """启动测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    if task.status not in [TaskStatus.PENDING, TaskStatus.PAUSED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Task cannot be started in current status"
        )
    
    # 根据任务类型触发不同的Celery任务
    if task.task_type == "crawl":
        from app.tasks.screenshot_crawl import execute_crawl_task
        execute_crawl_task.delay(task_id)
    else:
        from app.tasks.test_execution import execute_test_task
        execute_test_task.apply_async(
            args=[task_id],
            queue="execution",
            priority=EXECUTION_TASK_PRIORITY,
        )
    
    task.status = TaskStatus.RUNNING
    task.started_at = datetime.utcnow()
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务状态
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    return task


@router.post("/{task_id}/pause", response_model=TestTaskResponse)
async def pause_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """暂停测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    if task.status != TaskStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Task is not running"
        )
    
    task.status = TaskStatus.PAUSED
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务状态
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    return task


@router.post("/{task_id}/cancel", response_model=TestTaskResponse)
async def cancel_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """取消测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    if task.status in [TaskStatus.COMPLETED, TaskStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Task is already completed or cancelled"
        )
    
    task.status = TaskStatus.CANCELLED
    task.completed_at = datetime.utcnow()
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务状态
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    return task


@router.post("/{task_id}/retry", response_model=TestTaskResponse)
async def retry_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """重试测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 重置任务状态
    task.status = TaskStatus.PENDING
    task.progress = 0
    task.result = None
    task.error_message = None
    task.started_at = None
    task.completed_at = None
    
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务状态
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    # 触发Celery任务
    from app.tasks.test_execution import execute_test_task
    execute_test_task.apply_async(
        args=[task_id],
        queue="execution",
        priority=EXECUTION_TASK_PRIORITY,
    )
    
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除测试任务"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    await db.delete(task)
    await db.commit()
    
    # 从 Redis 删除任务
    from app.utils.redis_storage import delete_test_task_from_redis
    await delete_test_task_from_redis(task_id)
    
    return None


@router.post("/{task_id}/resume", response_model=TestTaskResponse)
async def resume_test_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """恢复/继续任务（断点续传）"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    if task.status not in [TaskStatus.PAUSED, TaskStatus.FAILED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Task can only be resumed from paused or failed status"
        )
    
    # 恢复任务状态
    task.status = TaskStatus.PENDING
    
    # 如果是截图爬取任务，启动后台任务
    if task.task_type == "crawl":
        from app.tasks.screenshot_crawl import execute_crawl_task
        execute_crawl_task.delay(task_id)
    else:
        from app.tasks.test_execution import execute_test_task
        execute_test_task.apply_async(
            args=[task_id],
            queue="execution",
            priority=EXECUTION_TASK_PRIORITY,
        )
    
    await db.commit()
    await db.refresh(task)
    
    # 更新 Redis 中的任务状态
    from app.utils.redis_storage import store_test_task_to_redis
    await store_test_task_to_redis(task)
    
    return task


@router.get("/{task_id}/log")
async def get_task_execution_log(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取任务执行日志"""
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    return {
        "task_id": task_id,
        "execution_log": task.execution_log or "",
        "status": task.status.value if hasattr(task.status, 'value') else str(task.status),
        "progress": task.progress
    }


@router.get("/{task_id}/screenshots")
async def get_task_screenshots(
    task_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    db: AsyncSession = Depends(get_db)
):
    """获取任务关联的截图列表"""
    # 验证任务存在
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 获取截图列表
    from app.models.screenshot import Screenshot
    from app.utils.minio_client import minio_client
    
    query = select(Screenshot).where(Screenshot.task_id == task_id)
    query = query.offset(skip).limit(limit).order_by(Screenshot.created_at.desc())
    
    result = await db.execute(query)
    screenshots = result.scalars().all()
    
    # 为每个截图生成预签名URL
    screenshot_list = []
    for screenshot in screenshots:
        screenshot_dict = {
            "id": screenshot.id,
            "project_id": screenshot.project_id,
            "task_id": screenshot.task_id,
            "file_path": screenshot.file_path,
            "minio_path": screenshot.minio_path,
            "page_title": screenshot.page_title,
            "page_url": screenshot.page_url,
            "platform": screenshot.platform,
            "meta_data": screenshot.meta_data,
            "created_at": screenshot.created_at,
        }
        
        # 生成预签名URL
        try:
            object_name = screenshot.minio_path.split('/', 1)[1]  # 移除bucket名称
            presigned_url = minio_client.get_presigned_url(object_name)
            screenshot_dict["presigned_url"] = presigned_url
        except:
            screenshot_dict["presigned_url"] = None
        
        screenshot_list.append(screenshot_dict)
    
    return screenshot_list


@router.post("/{task_id}/health-check")
async def check_task_health(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    检查任务健康状态，检测是否卡住
    
    功能：
    - 检查任务是否长时间处于RUNNING状态
    - 检查任务进度是否长时间未更新
    - 如果任务卡住，提供恢复建议
    """
    from datetime import timedelta
    
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    health_status = {
        "task_id": task_id,
        "status": task.status.value if hasattr(task.status, 'value') else str(task.status),
        "progress": task.progress,
        "is_stuck": False,
        "stuck_reason": None,
        "can_recover": False,
        "recovery_action": None,
        "running_time_seconds": None,
        "last_update_seconds_ago": None,
    }
    
    # 检查任务是否卡住
    if task.status == TaskStatus.RUNNING:
        current_time = datetime.utcnow()
        
        # 检查运行时间
        if task.started_at:
            running_time = current_time - task.started_at
            health_status["running_time_seconds"] = running_time.total_seconds()
            
            # 如果运行超过1小时且进度为0，认为可能卡住
            if running_time > timedelta(hours=1) and task.progress == 0:
                health_status["is_stuck"] = True
                health_status["stuck_reason"] = f"Task has been running for {running_time.total_seconds() / 3600:.1f} hours with 0% progress"
                health_status["can_recover"] = True
                health_status["recovery_action"] = "cancel_or_retry"
            # 如果运行超过2小时，认为可能卡住
            elif running_time > timedelta(hours=2):
                health_status["is_stuck"] = True
                health_status["stuck_reason"] = f"Task has been running for {running_time.total_seconds() / 3600:.1f} hours"
                health_status["can_recover"] = True
                health_status["recovery_action"] = "cancel_or_retry"
        else:
            # 如果没有started_at但状态是RUNNING，可能是异常情况
            health_status["is_stuck"] = True
            health_status["stuck_reason"] = "Task is RUNNING but has no started_at timestamp"
            health_status["can_recover"] = True
            health_status["recovery_action"] = "cancel"
        
        # 检查最后更新时间
        if task.updated_at:
            last_update = current_time - task.updated_at
            health_status["last_update_seconds_ago"] = last_update.total_seconds()
            
            # 如果超过30分钟没有更新，认为可能卡住
            if last_update > timedelta(minutes=30) and not health_status["is_stuck"]:
                health_status["is_stuck"] = True
                health_status["stuck_reason"] = f"Task has not been updated for {last_update.total_seconds() / 60:.1f} minutes"
                health_status["can_recover"] = True
                health_status["recovery_action"] = "cancel_or_retry"
    
    # 如果检测到卡住且可以恢复，提供恢复选项
    if health_status["is_stuck"] and health_status["can_recover"]:
        health_status["suggested_actions"] = []
        if health_status["recovery_action"] == "cancel":
            health_status["suggested_actions"] = ["Cancel task"]
        elif health_status["recovery_action"] == "cancel_or_retry":
            health_status["suggested_actions"] = ["Cancel task", "Retry task"]
    
    return health_status


@router.post("/{task_id}/recover")
async def recover_stuck_task(
    task_id: int,
    recovery_action: str = Query("cancel", description="Recovery action: cancel or retry"),
    db: AsyncSession = Depends(get_db)
):
    """
    恢复卡住的任务
    
    Args:
        task_id: 任务ID
        recovery_action: 恢复操作，可选值：cancel（取消任务）、retry（重试任务）
    """
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    if task.status != TaskStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Task is not in RUNNING status (current: {task.status.value})"
        )
    
    if recovery_action == "cancel":
        # 取消任务
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        task.error_message = "Task cancelled due to being stuck"
        task.execution_log += f"[{datetime.utcnow().isoformat()}] Task cancelled due to being stuck\n"
        
        await db.commit()
        await db.refresh(task)
        
        # 更新 Redis
        from app.utils.redis_storage import store_test_task_to_redis
        await store_test_task_to_redis(task)
        
        return {
            "task_id": task_id,
            "action": "cancelled",
            "message": "Task has been cancelled"
        }
    
    elif recovery_action == "retry":
        # 重试任务：先取消，然后创建新任务
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        task.error_message = "Task cancelled due to being stuck, will be retried"
        task.execution_log += f"[{datetime.utcnow().isoformat()}] Task cancelled due to being stuck, will be retried\n"
        
        await db.commit()
        await db.refresh(task)
        
        # 创建新任务
        new_task = TestTask(
            name=f"{task.name} (Retry)",
            platform=task.platform,
            test_case_ids=task.test_case_ids,
            device_id=task.device_id,
            device_type=task.device_type,
            project_id=task.project_id,
            task_type=task.task_type,
            execution_type=task.execution_type,
            status=TaskStatus.PENDING
        )
        
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        
        # 如果原任务是立即执行，自动启动新任务
        if task.execution_type == ExecutionType.IMMEDIATE:
            from app.tasks.test_execution import execute_test_task
            execute_test_task.apply_async(
                args=[new_task.id],
                queue="execution",
                priority=EXECUTION_TASK_PRIORITY,
            )
            new_task.status = TaskStatus.RUNNING
            new_task.started_at = datetime.utcnow()
            await db.commit()
            await db.refresh(new_task)
        
        # 更新 Redis
        from app.utils.redis_storage import store_test_task_to_redis
        await store_test_task_to_redis(new_task)
        
        return {
            "task_id": task_id,
            "new_task_id": new_task.id,
            "action": "retried",
            "message": f"Task has been cancelled and a new task (ID: {new_task.id}) has been created"
        }
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid recovery action: {recovery_action}. Valid actions: cancel, retry"
        )
