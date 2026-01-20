"""
脚本生成任务API端点

说明：
- 保持原有 /script-generation/ 接口不变，供前端「脚本生成任务」页面使用；
- 具体脚本生成逻辑已统一到 app.tasks.script_generation_tasks 中，
  这里通过 TestTask 作为兼容层进行任务管理。
"""
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, Query
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.pagination import MAX_LIST_LIMIT
from app.models.user import User
from app.api.endpoints.auth import get_current_user
from app.models.test_task import TestTask, TaskStatus
from app.models.project import PlatformEnum
from app.models.screenshot import Screenshot
from app.tasks.script_generation_tasks import (
    generate_test_scripts_from_screenshots,
    run_script_generation_task,
)
from app.models.script_generation_task import ScriptGenerationTask, ScriptGenerationStatus
from app.ai.scenario_analyzer import scenario_analyzer
from celery.result import AsyncResult
from app.tasks.celery_app import celery_app
from app.utils.redis_storage import (
    get_list_from_redis,
    enqueue_store_list_cache,
    enqueue_invalidate_list_cache,
)

router = APIRouter()


async def _ensure_script_generation_task_for_test_task(
    db: AsyncSession,
    test_task: TestTask,
) -> ScriptGenerationTask:
    """
    为给定 TestTask 创建/获取对应的 ScriptGenerationTask 记录。
    """
    # 移除缓存逻辑：每次都重新生成测试脚本
    # 如果存在旧记录，先删除它及其关联的测试用例
    from app.models.test_case import TestCase
    from sqlalchemy import delete as sql_delete

    result = await db.execute(
        select(ScriptGenerationTask).where(
            ScriptGenerationTask.project_id == test_task.project_id,
            ScriptGenerationTask.platform == (
                test_task.platform.value if hasattr(test_task.platform, "value") else str(test_task.platform)
            ),
            ScriptGenerationTask.task_name == f"TestTask-{test_task.id}",
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        # 删除关联的测试用例
        logger.info(f"Deleting existing test cases for script generation task {existing.id}")
        await db.execute(
            sql_delete(TestCase).where(TestCase.script_generation_task_id == existing.id)
        )
        # 删除旧的脚本生成任务
        logger.info(f"Deleting existing script generation task {existing.id} to regenerate")
        await db.delete(existing)
        await db.commit()

    screenshot_ids: List[int] = []
    if isinstance(test_task.result, dict):
        raw_ids = test_task.result.get("screenshot_ids") or []
        try:
            screenshot_ids = [int(i) for i in raw_ids if str(i).strip().isdigit()]
        except Exception:
            screenshot_ids = []

    if not screenshot_ids:
        logger.info(
            "No screenshot_ids in TestTask %s result, querying all screenshots for project %s, platform %s",
            test_task.id,
            test_task.project_id,
            test_task.platform
        )
        screenshots_result = await db.execute(
            select(Screenshot.id).where(
                Screenshot.project_id == test_task.project_id,
                Screenshot.platform == test_task.platform,
            )
        )
        screenshot_ids = [row[0] for row in screenshots_result.all()]
        logger.info(
            "Found %d screenshots for TestTask %s",
            len(screenshot_ids),
            test_task.id
        )
        
        if not screenshot_ids:
            logger.warning(
                "No screenshots found for TestTask %s (project_id=%s, platform=%s). "
                "Task may fail if screenshots are required.",
                test_task.id,
                test_task.project_id,
                test_task.platform
            )

    sg_task = ScriptGenerationTask(
        project_id=test_task.project_id,
        task_name=f"TestTask-{test_task.id}",
        screenshot_ids=screenshot_ids,
        platform=test_task.platform.value if hasattr(test_task.platform, "value") else str(test_task.platform),
        generation_config={"test_task_id": test_task.id},
        status=ScriptGenerationStatus.pending,
    )
    db.add(sg_task)
    await db.commit()
    await db.refresh(sg_task)
    return sg_task


async def _launch_script_generation_task(
    task: TestTask,
    db: AsyncSession,
    *,
    initiated_by: int,
    action: str,
) -> None:
    """
    启动脚本生成任务：
    - 确保存在对应的 ScriptGenerationTask 记录；
    - 通过 Celery 调用 generate_test_scripts_from_screenshots；
    - 如果 Celery 不可用，则在当前进程中同步执行。
    """
    sg_task = await _ensure_script_generation_task_for_test_task(db, task)

    # 先标记 TestTask 为运行中，便于前端展示
    task.status = TaskStatus.RUNNING
    if not task.started_at:
        task.started_at = datetime.utcnow()
    await db.commit()
    await db.refresh(task)
    
    # 新建或启动脚本生成任务后失效脚本任务列表缓存
    await enqueue_invalidate_list_cache("script_task_list")

    try:
        from app.tasks.celery_app import GENERATION_TASK_PRIORITY

        generate_test_scripts_from_screenshots.apply_async(
            args=[
                sg_task.id,
                sg_task.screenshot_ids or [],
                sg_task.project_id,
                sg_task.platform,
                sg_task.generation_config or {},
            ],
            queue="generation",
            priority=GENERATION_TASK_PRIORITY,
        )
        logger.info(
            "Script generation TestTask %d mapped to ScriptGenerationTask %d "
            "and dispatched via Celery (%s) by user %d",
            task.id,
            sg_task.id,
            action,
            initiated_by,
        )
    except Exception as celery_error:
        logger.error(
            "Failed to start Celery task for script generation TestTask %s "
            "(ScriptGenerationTask=%s): %s",
            task.id,
            sg_task.id,
            celery_error,
        )
        logger.warning(
            "Task %s %s but Celery worker may not be running. "
            "Falling back to local execution.",
            task.id,
            action,
        )

        warning_message = f"Celery dispatch failed: {celery_error}"
        if not task.result or not isinstance(task.result, dict):
            task.result = {}
        warnings = task.result.get("warnings")
        if isinstance(warnings, list):
            warnings.append(warning_message)
        elif warnings:
            task.result["warnings"] = [warnings, warning_message]
        else:
            task.result["warnings"] = [warning_message]
        task.result["executor"] = "local_fallback"
        await db.commit()
        await db.refresh(task)

        # 本地异步执行（直接在当前事件循环中等待）
        try:
            await run_script_generation_task(
                task_id=sg_task.id,
                screenshot_ids=sg_task.screenshot_ids or [],
                project_id=sg_task.project_id,
                platform=sg_task.platform,
                generation_config=sg_task.generation_config or {},
            )
            logger.info(
                "Script generation TestTask %s fallback to in-process execution "
                "after Celery failure (%s).",
                task.id,
                action,
            )
        except Exception as schedule_error:
            import traceback
            error_trace = traceback.format_exc()
            logger.error(
                "Failed to execute local fallback for TestTask %s: %s\n%s",
                task.id,
                schedule_error,
                error_trace
            )
            error_message = (
                f"Celery unavailable and local fallback execution failed: {str(schedule_error)}. "
                f"Please check if screenshots exist and have valid paths."
            )
            task.status = TaskStatus.FAILED
            task.error_message = error_message
            task.completed_at = datetime.utcnow()
            await db.commit()
            await db.refresh(task)


class ScriptGenerationTaskCreate(BaseModel):
    """脚本生成任务创建模型"""
    name: str
    project_id: int
    platform: str  # 接受字符串，在函数内部转换
    screenshot_ids: Optional[List[int]] = None  # 如果为空，则使用项目下所有截图


class ScriptGenerationTaskResponse(BaseModel):
    """脚本生成任务响应模型"""
    id: int
    name: str
    project_id: int
    platform: PlatformEnum
    status: TaskStatus
    progress: int
    result: Optional[Dict[str, Any]]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


@router.post("/", response_model=ScriptGenerationTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_script_generation_task(
    task_data: ScriptGenerationTaskCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建脚本生成任务"""
    try:
        # 转换platform字符串为枚举
        try:
            platform_enum = PlatformEnum(task_data.platform.lower())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid platform value: {task_data.platform}. Must be one of: {[e.value for e in PlatformEnum]}"
            )
        
        # 验证和清理 screenshot_ids
        screenshot_ids = None
        if task_data.screenshot_ids is not None:
            if isinstance(task_data.screenshot_ids, list):
                # 过滤掉无效的ID，确保都是整数
                screenshot_ids = [int(id) for id in task_data.screenshot_ids if isinstance(id, (int, str)) and str(id).strip().isdigit()]
                if len(screenshot_ids) == 0:
                    screenshot_ids = None
            elif isinstance(task_data.screenshot_ids, str):
                # 如果是字符串，尝试解析
                try:
                    screenshot_ids = [int(id.strip()) for id in task_data.screenshot_ids.split(',') if id.strip().isdigit()]
                    if len(screenshot_ids) == 0:
                        screenshot_ids = None
                except (ValueError, AttributeError):
                    screenshot_ids = None
        
        # 验证项目存在
        from app.models.project import Project
        result = await db.execute(
            select(Project).where(Project.id == task_data.project_id)
        )
        project = result.scalar_one_or_none()
        
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )
        
        # 创建任务
        new_task = TestTask(
            name=task_data.name,
            project_id=task_data.project_id,
            platform=platform_enum,
            task_type="script_generation",  # 标记为脚本生成任务
            execution_type="immediate",
            status=TaskStatus.PENDING,
            progress=0,
            created_by=None
        )
        
        # 如果指定了截图ID，保存到任务结果中
        if screenshot_ids:
            new_task.result = {"screenshot_ids": screenshot_ids}
        
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        
        # 启动Celery任务（如果失败则自动回退）
        await _launch_script_generation_task(
            new_task,
            db,
            initiated_by=1,  # 临时使用固定用户ID
            action="created",
        )

        logger.info(f"Script generation task {new_task.id} created")
        return new_task
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating script generation task: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create script generation task: {str(e)}"
        )


@router.get("/{task_id}", response_model=ScriptGenerationTaskResponse)
async def get_script_generation_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取脚本生成任务详情"""
    # 首先尝试通过TestTask ID查找
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    test_task = result.scalar_one_or_none()
    
    if not test_task:
        # 如果TestTask不存在，尝试直接查找ScriptGenerationTask
        result = await db.execute(
            select(ScriptGenerationTask).where(
                ScriptGenerationTask.id == task_id
            )
        )
        sg_task = result.scalar_one_or_none()
        
        if not sg_task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Script generation task not found"
            )
        
        # 如果找到ScriptGenerationTask，尝试查找对应的TestTask
        test_task_id = None
        if isinstance(sg_task.generation_config, dict):
            test_task_id = sg_task.generation_config.get("test_task_id")
        
        if test_task_id:
            result = await db.execute(
                select(TestTask).where(TestTask.id == int(test_task_id))
            )
            test_task = result.scalar_one_or_none()
        
        # 如果找不到TestTask，返回ScriptGenerationTask的基本信息
        if not test_task:
            logger.warning(
                f"ScriptGenerationTask {task_id} found but corresponding TestTask not found"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Script generation task found but corresponding test task not found"
            )
    
    return test_task


@router.get("/", response_model=List[ScriptGenerationTaskResponse])
async def list_script_generation_tasks(
    project_id: Optional[int] = None,
    platform: Optional[str] = None,
    task_status: Optional[TaskStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    db: AsyncSession = Depends(get_db)
):
    """获取脚本生成任务列表（分页，优先使用 Redis 列表缓存）"""
    query = select(TestTask).where(TestTask.task_type == "script_generation")
    
    if project_id:
        query = query.where(TestTask.project_id == project_id)
    
    if platform:
        query = query.where(TestTask.platform == platform)
    
    if task_status:
        query = query.where(TestTask.status == task_status)
    
    query = query.offset(skip).limit(limit).order_by(TestTask.created_at.desc())
    
    # 1. 先尝试从 Redis 列表缓存获取
    proj_key = project_id if project_id is not None else "all"
    platform_key = platform.lower() if platform else "all"
    status_key = task_status.value if task_status else "all"
    cache_key = f"{proj_key}:{platform_key}:{status_key}:{skip}:{limit}"
    cached_tasks = await get_list_from_redis("script_task_list", cache_key)
    if cached_tasks is not None:
        return cached_tasks
    
    # 2. 未命中缓存，查询数据库
    result = await db.execute(query)
    tasks = result.scalars().all()
    
    # 3. 写入 Redis，TTL 5 分钟
    try:
        from fastapi.encoders import jsonable_encoder
        serialized = jsonable_encoder(tasks)
        await enqueue_store_list_cache("script_task_list", cache_key, serialized, ttl_seconds=300)
    except Exception:
        pass
    
    return tasks


@router.post("/{task_id}/analyze-scenarios")
async def analyze_scenarios(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """分析任务相关的截图场景（预览）"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 获取截图
    query = select(Screenshot).where(
        Screenshot.project_id == task.project_id,
        Screenshot.platform == task.platform
    )
    
    # 如果任务中指定了截图ID，则只分析这些截图
    if task.result and task.result.get("screenshot_ids"):
        query = query.where(Screenshot.id.in_(task.result["screenshot_ids"]))
    
    result = await db.execute(query)
    screenshots = result.scalars().all()
    
    if not screenshots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots found"
        )
    
    # 转换为字典格式
    screenshot_dicts = [
        {
            "id": s.id,
            "file_path": s.file_path,
            "minio_path": s.minio_path,
            "page_title": s.page_title,
            "page_url": s.page_url,
            "created_at": s.created_at
        }
        for s in screenshots
    ]
    
    # 分析场景
    scenarios = await scenario_analyzer.analyze_scenarios(screenshot_dicts)
    
    return {
        "success": True,
        "scenarios": scenarios,
        "total_screenshots": len(screenshots)
    }


@router.post("/{task_id}/pause")
async def pause_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """暂停脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    if task.status != TaskStatus.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot pause task with status {task.status}"
        )
    
    task.status = TaskStatus.PAUSED
    await db.commit()
    await db.refresh(task)
    
    logger.info(f"Task {task_id} paused by user {current_user.id}")
    return task


@router.post("/{task_id}/resume")
async def resume_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """继续脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    if task.status != TaskStatus.PAUSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot resume task with status {task.status}"
        )
    
    task.status = TaskStatus.RUNNING
    await db.commit()
    await db.refresh(task)
    
    # 重新启动任务
    await _launch_script_generation_task(
        task,
        db,
        initiated_by=current_user.id,
        action="resumed",
    )
    await db.refresh(task)
    
    logger.info(f"Task {task_id} resumed by user {current_user.id}")
    return task


@router.post("/{task_id}/retry")
async def retry_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """重试脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    if task.status not in [TaskStatus.FAILED, TaskStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot retry task with status {task.status}"
        )
    
    # 重置任务状态
    task.status = TaskStatus.PENDING
    task.progress = 0
    task.error_message = None
    task.result = None
    await db.commit()
    await db.refresh(task)
    
    # 重新启动任务
    await _launch_script_generation_task(
        task,
        db,
        initiated_by=current_user.id,
        action="retried",
    )
    await db.refresh(task)
    
    return task


@router.post("/{task_id}/trigger")
async def trigger_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """手动触发pending状态的脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    if task.status != TaskStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Can only trigger tasks with PENDING status, current status: {task.status}"
        )
    
    # 重新启动任务
    await _launch_script_generation_task(
        task,
        db,
        initiated_by=current_user.id,
        action="triggered",
    )
    await db.refresh(task)
    return task


@router.post("/{task_id}/cancel")
async def cancel_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """取消脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    if task.status in [TaskStatus.COMPLETED, TaskStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel task with status {task.status}"
        )
    
    task.status = TaskStatus.CANCELLED
    if not task.completed_at:
        from datetime import datetime
        task.completed_at = datetime.utcnow()
    await db.commit()
    await db.refresh(task)
    
    logger.info(f"Task {task_id} cancelled by user {current_user.id}")
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_script_generation_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除脚本生成任务"""
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 只有已完成、已取消或失败的任务才能删除
    if task.status in [TaskStatus.RUNNING, TaskStatus.PENDING, TaskStatus.PAUSED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete task with status {task.status}. Please cancel it first."
        )
    
    await db.delete(task)
    await db.commit()
    
    logger.info(f"Task {task_id} deleted by user {current_user.id}")
    return None


@router.post("/{task_id}/health-check")
async def check_task_health(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    检查任务健康状态，检测是否卡住
    
    功能：
    - 检查任务是否长时间处于RUNNING状态
    - 检查对应的Celery任务是否还在运行
    - 如果任务卡住，尝试恢复或标记为失败
    """
    from datetime import datetime, timedelta
    
    # 1. 查找TestTask
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    test_task = result.scalar_one_or_none()
    
    if not test_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 2. 查找对应的ScriptGenerationTask
    result = await db.execute(
        select(ScriptGenerationTask).where(
            ScriptGenerationTask.project_id == test_task.project_id,
            ScriptGenerationTask.platform == (
                test_task.platform.value if hasattr(test_task.platform, "value") else str(test_task.platform)
            ),
            ScriptGenerationTask.task_name == f"TestTask-{test_task.id}",
        )
    )
    sg_task = result.scalar_one_or_none()
    
    health_status = {
        "task_id": task_id,
        "test_task_status": test_task.status.value if hasattr(test_task.status, "value") else str(test_task.status),
        "sg_task_status": sg_task.status.value if sg_task else None,
        "is_stuck": False,
        "stuck_reason": None,
        "can_recover": False,
        "recovery_action": None,
    }
    
    # 3. 检查任务是否卡住
    if test_task.status == TaskStatus.RUNNING:
        # 检查运行时间
        if test_task.started_at:
            running_time = datetime.utcnow() - test_task.started_at
            # 如果运行超过2小时，认为可能卡住
            if running_time > timedelta(hours=2):
                health_status["is_stuck"] = True
                health_status["stuck_reason"] = f"Task has been running for {running_time.total_seconds() / 3600:.1f} hours"
        else:
            # 如果没有started_at但状态是RUNNING，可能是异常情况
            health_status["is_stuck"] = True
            health_status["stuck_reason"] = "Task is RUNNING but has no started_at timestamp"
        
        # 检查Celery任务状态
        if sg_task and sg_task.celery_task_id:
            try:
                celery_result = AsyncResult(sg_task.celery_task_id, app=celery_app)
                celery_state = celery_result.state
                
                health_status["celery_task_id"] = sg_task.celery_task_id
                health_status["celery_state"] = celery_state
                
                # 如果Celery任务已经失败或不存在，但TestTask还是RUNNING，说明卡住了
                if celery_state in ["FAILURE", "REVOKED"]:
                    health_status["is_stuck"] = True
                    health_status["stuck_reason"] = f"Celery task is {celery_state} but TestTask is still RUNNING"
                    health_status["can_recover"] = True
                    health_status["recovery_action"] = "Mark task as failed"
                elif celery_state == "PENDING":
                    # Celery任务还在等待，检查是否等待时间过长
                    if test_task.started_at:
                        waiting_time = datetime.utcnow() - test_task.started_at
                        if waiting_time > timedelta(minutes=30):
                            health_status["is_stuck"] = True
                            health_status["stuck_reason"] = f"Celery task is PENDING for {waiting_time.total_seconds() / 60:.1f} minutes"
                            health_status["can_recover"] = True
                            health_status["recovery_action"] = "Retry task"
            except Exception as e:
                logger.warning(f"Failed to check Celery task status: {e}")
                health_status["celery_check_error"] = str(e)
        else:
            # 没有Celery任务ID，可能是本地执行或任务创建失败
            if test_task.started_at:
                running_time = datetime.utcnow() - test_task.started_at
                if running_time > timedelta(hours=1):
                    health_status["is_stuck"] = True
                    health_status["stuck_reason"] = "No Celery task ID and task has been running for a long time"
                    health_status["can_recover"] = True
                    health_status["recovery_action"] = "Mark task as failed or retry"
    
    # 4. 如果检测到卡住且可以恢复，提供恢复选项
    if health_status["is_stuck"] and health_status["can_recover"]:
        health_status["suggested_actions"] = [
            "Mark task as failed",
            "Retry task",
            "Cancel task"
        ]
    
    return health_status


@router.post("/{task_id}/recover")
async def recover_stuck_task(
    task_id: int,
    recovery_action: str = Query("mark_failed", description="Recovery action: mark_failed, retry, or cancel"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    恢复卡住的任务
    
    Args:
        task_id: 任务ID
        recovery_action: 恢复操作 (mark_failed, retry, cancel)
    """
    # 1. 查找TestTask
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    test_task = result.scalar_one_or_none()
    
    if not test_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 2. 查找对应的ScriptGenerationTask
    result = await db.execute(
        select(ScriptGenerationTask).where(
            ScriptGenerationTask.project_id == test_task.project_id,
            ScriptGenerationTask.platform == (
                test_task.platform.value if hasattr(test_task.platform, "value") else str(test_task.platform)
            ),
            ScriptGenerationTask.task_name == f"TestTask-{test_task.id}",
        )
    )
    sg_task = result.scalar_one_or_none()
    
    if recovery_action == "mark_failed":
        # 标记为失败
        test_task.status = TaskStatus.FAILED
        test_task.error_message = "Task was stuck and marked as failed by health check"
        if not test_task.completed_at:
            test_task.completed_at = datetime.utcnow()
        
        if sg_task:
            sg_task.status = ScriptGenerationStatus.failed
            sg_task.error_message = "Task was stuck and marked as failed by health check"
            sg_task.completed_at = datetime.utcnow()
        
        await db.commit()
        logger.info(f"Task {task_id} marked as failed by recovery action")
        
    elif recovery_action == "retry":
        # 重新启动任务
        if sg_task:
            # 重置状态
            test_task.status = TaskStatus.PENDING
            test_task.started_at = None
            test_task.completed_at = None
            test_task.error_message = None
            
            sg_task.status = ScriptGenerationStatus.pending
            sg_task.started_at = None
            sg_task.completed_at = None
            sg_task.error_message = None
            
            await db.commit()
            
            # 重新启动任务
            await _launch_script_generation_task(
                test_task,
                db,
                initiated_by=current_user.id,
                action="retried",
            )
            logger.info(f"Task {task_id} retried by recovery action")
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot retry task: ScriptGenerationTask not found"
            )
            
    elif recovery_action == "cancel":
        # 取消任务
        test_task.status = TaskStatus.CANCELLED
        test_task.completed_at = datetime.utcnow()
        
        if sg_task:
            sg_task.status = ScriptGenerationStatus.cancelled
            sg_task.completed_at = datetime.utcnow()
        
        await db.commit()
        logger.info(f"Task {task_id} cancelled by recovery action")
    else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid recovery action: {recovery_action}"
            )


class TaskDiagnosticResponse(BaseModel):
    """任务诊断响应模型"""
    task_id: int
    task_name: str
    status: str
    error_message: Optional[str]
    progress: int
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    # 诊断信息
    diagnostic_info: Dict[str, Any]
    suggestions: List[str]
    
    # 关联的ScriptGenerationTask信息
    sg_task_info: Optional[Dict[str, Any]] = None


@router.get("/{task_id}/diagnose", response_model=TaskDiagnosticResponse)
async def diagnose_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    诊断任务失败原因
    
    提供详细的错误信息和诊断建议
    """
    # 1. 查找TestTask
    result = await db.execute(
        select(TestTask).where(
            TestTask.id == task_id,
            TestTask.task_type == "script_generation"
        )
    )
    test_task = result.scalar_one_or_none()
    
    if not test_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 2. 查找关联的ScriptGenerationTask
    result = await db.execute(
        select(ScriptGenerationTask).where(
            ScriptGenerationTask.project_id == test_task.project_id,
            ScriptGenerationTask.platform == (
                test_task.platform.value if hasattr(test_task.platform, "value") else str(test_task.platform)
            ),
            ScriptGenerationTask.task_name == f"TestTask-{test_task.id}",
        )
    )
    sg_task = result.scalar_one_or_none()
    
    # 3. 构建诊断信息
    diagnostic_info: Dict[str, Any] = {
        "test_task_status": test_task.status.value if hasattr(test_task.status, "value") else str(test_task.status),
        "has_error_message": bool(test_task.error_message),
        "error_message_length": len(test_task.error_message) if test_task.error_message else 0,
        "progress": test_task.progress,
        "has_result": bool(test_task.result),
        "has_sg_task": sg_task is not None,
    }
    
    # 4. 检查截图
    screenshot_ids: List[int] = []
    if isinstance(test_task.result, dict):
        raw_ids = test_task.result.get("screenshot_ids") or []
        try:
            screenshot_ids = [int(i) for i in raw_ids if str(i).strip().isdigit()]
        except Exception:
            screenshot_ids = []
    
    if not screenshot_ids:
        # 查询项目下的所有截图
        screenshots_result = await db.execute(
            select(Screenshot.id).where(
                Screenshot.project_id == test_task.project_id,
                Screenshot.platform == test_task.platform,
            )
        )
        screenshot_ids = [row[0] for row in screenshots_result.all()]
    
    diagnostic_info["screenshot_count"] = len(screenshot_ids)
    diagnostic_info["has_screenshots"] = len(screenshot_ids) > 0
    
    # 检查截图路径
    if screenshot_ids:
        screenshots_result = await db.execute(
            select(Screenshot).where(Screenshot.id.in_(screenshot_ids[:10]))  # 只检查前10个
        )
        screenshots = screenshots_result.scalars().all()
        valid_paths = 0
        invalid_paths = 0
        for s in screenshots:
            if s.minio_path or s.file_path:
                valid_paths += 1
            else:
                invalid_paths += 1
        diagnostic_info["valid_screenshot_paths"] = valid_paths
        diagnostic_info["invalid_screenshot_paths"] = invalid_paths
    
    # 5. 检查Celery任务状态（如果任务正在运行或刚失败）
    celery_info = {}
    if sg_task and sg_task.celery_task_id:
        try:
            celery_result = AsyncResult(sg_task.celery_task_id, app=celery_app)
            celery_info = {
                "celery_task_id": sg_task.celery_task_id,
                "celery_state": celery_result.state,
                "celery_ready": celery_result.ready(),
                "celery_successful": celery_result.successful() if celery_result.ready() else None,
            }
            if celery_result.ready() and not celery_result.successful():
                try:
                    celery_info["celery_error"] = str(celery_result.info)
                except Exception:
                    celery_info["celery_error"] = "Unable to retrieve error details"
        except Exception as e:
            celery_info["celery_check_error"] = str(e)
    
    diagnostic_info["celery_info"] = celery_info
    
    # 6. ScriptGenerationTask信息
    sg_task_info = None
    if sg_task:
        sg_task_info = {
            "id": sg_task.id,
            "status": sg_task.status.value if hasattr(sg_task.status, "value") else str(sg_task.status),
            "error_message": sg_task.error_message,
            "progress_percentage": sg_task.progress_percentage,
            "current_scenario": sg_task.current_scenario,
            "celery_task_id": sg_task.celery_task_id,
            "created_at": sg_task.created_at.isoformat() if sg_task.created_at else None,
            "started_at": sg_task.started_at.isoformat() if sg_task.started_at else None,
            "completed_at": sg_task.completed_at.isoformat() if sg_task.completed_at else None,
        }
    
    # 7. 生成建议
    suggestions: List[str] = []
    
    if test_task.status == TaskStatus.FAILED:
        error_msg = test_task.error_message or ""
        error_lower = error_msg.lower()
        
        # 根据错误信息提供建议
        if "screenshot" in error_lower and ("not found" in error_lower or "no screenshots" in error_lower):
            suggestions.append("任务失败原因：未找到截图。请检查项目中是否有有效的截图数据。")
            suggestions.append("建议：1) 确认截图已上传到项目；2) 检查截图是否属于正确的平台；3) 重新创建任务。")
        elif "path" in error_lower and ("invalid" in error_lower or "not found" in error_lower):
            suggestions.append("任务失败原因：截图路径无效。")
            suggestions.append("建议：1) 检查截图文件是否存在于存储系统中；2) 确认MinIO或文件系统配置正确；3) 重新上传截图。")
        elif "celery" in error_lower or "task" in error_lower and "dispatch" in error_lower:
            suggestions.append("任务失败原因：Celery任务调度失败。")
            suggestions.append("建议：1) 检查Celery worker是否正常运行；2) 检查Redis连接是否正常；3) 查看Celery日志获取详细错误信息。")
        elif "timeout" in error_lower:
            suggestions.append("任务失败原因：任务执行超时。")
            suggestions.append("建议：1) 减少截图数量；2) 增加任务超时时间；3) 检查AI服务响应速度。")
        elif "ai" in error_lower or "model" in error_lower or "api" in error_lower:
            suggestions.append("任务失败原因：AI服务调用失败。")
            suggestions.append("建议：1) 检查AI服务配置和API密钥；2) 确认AI服务可用性；3) 检查网络连接。")
        else:
            suggestions.append(f"任务失败原因：{error_msg[:200] if error_msg else '未知错误'}")
            suggestions.append("建议：1) 查看详细错误信息；2) 检查系统日志；3) 如果问题持续，请联系技术支持。")
        
        # 通用建议
        suggestions.append("可以尝试：1) 点击'重试'按钮重新执行任务；2) 检查任务配置是否正确；3) 查看系统日志获取更多信息。")
    
    elif test_task.status == TaskStatus.RUNNING:
        # 检查是否卡住
        if test_task.started_at:
            from datetime import timedelta
            running_time = datetime.utcnow() - test_task.started_at
            if running_time > timedelta(hours=2):
                suggestions.append("任务已运行超过2小时，可能已卡住。")
                suggestions.append("建议：1) 使用健康检查端点检查任务状态；2) 如果确认卡住，可以尝试恢复操作。")
    
    elif test_task.status == TaskStatus.PENDING:
        suggestions.append("任务处于待执行状态。")
        suggestions.append("建议：1) 检查Celery worker是否正常运行；2) 可以尝试手动触发任务。")
    
    # 8. 如果没有截图
    if not diagnostic_info.get("has_screenshots"):
        suggestions.insert(0, "⚠️ 警告：未找到任何截图。任务需要至少一张截图才能执行。")
    
    # 9. 如果有无效的截图路径
    if diagnostic_info.get("invalid_screenshot_paths", 0) > 0:
        suggestions.insert(0, f"⚠️ 警告：发现 {diagnostic_info['invalid_screenshot_paths']} 张截图的路径无效。")
    
    return TaskDiagnosticResponse(
        task_id=test_task.id,
        task_name=test_task.name,
        status=test_task.status.value if hasattr(test_task.status, "value") else str(test_task.status),
        error_message=test_task.error_message,
        progress=test_task.progress,
        created_at=test_task.created_at,
        started_at=test_task.started_at,
        completed_at=test_task.completed_at,
        diagnostic_info=diagnostic_info,
        suggestions=suggestions,
        sg_task_info=sg_task_info,
    )
