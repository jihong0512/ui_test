"""
场景化脚本生成任务管理API
支持暂停、恢复、取消、重启等完整任务控制
"""
from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel, field_validator
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from loguru import logger
import json
import asyncio

from app.core.database import get_db
from app.models.script_generation_task import ScriptGenerationTask, ScriptGenerationStatus
from app.tasks.script_generation_tasks import generate_test_scripts_from_screenshots
from app.tasks.celery_app import celery_app, GENERATION_TASK_PRIORITY

router = APIRouter()


class CreateScenarioScriptTaskRequest(BaseModel):
    """创建场景化脚本生成任务请求"""
    project_id: int
    task_name: str
    screenshot_ids: Optional[List[int]] = None  # 如果为空，使用项目所有截图
    platform: str  # web, android, ios
    generation_config: Optional[Dict[str, Any]] = None


class ScenarioScriptTaskResponse(BaseModel):
    """场景化脚本生成任务响应（含完整场景信息，仅详情接口使用）"""
    id: int
    project_id: int
    task_name: str
    status: str
    total_scenarios: int
    completed_scenarios: int
    current_scenario: Optional[str]
    progress_percentage: float
    platform: str
    scenarios: Optional[List[Dict[str, Any]]]
    generated_test_case_ids: Optional[List[int]] = None
    error_message: Optional[str]
    celery_task_id: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    @field_validator('generated_test_case_ids', mode='before')
    @classmethod
    def extract_test_case_ids(cls, v):
        """从数据库中提取测试用例ID，支持处理对象列表或ID列表"""
        if v is None:
            return None

        if isinstance(v, list):
            ids = []
            for item in v:
                if isinstance(item, dict):
                    # 如果是字典，提取id字段
                    if 'id' in item:
                        ids.append(item['id'])
                elif isinstance(item, int):
                    # 如果是整数，直接添加
                    ids.append(item)
                elif isinstance(item, str) and item.isdigit():
                    # 如果是数字字符串，转换为整数
                    ids.append(int(item))
            return ids if ids else None

        return v

    class Config:
        from_attributes = True


class ScenarioScriptTaskListItem(BaseModel):
    """列表接口使用的轻量化任务响应，去掉体积巨大的场景详情"""
    id: int
    project_id: int
    task_name: str
    status: str
    total_scenarios: int
    completed_scenarios: int
    current_scenario: Optional[str]
    progress_percentage: float
    platform: str
    generated_test_case_ids: Optional[List[int]] = None
    error_message: Optional[str]
    celery_task_id: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    @field_validator('generated_test_case_ids', mode='before')
    @classmethod
    def extract_test_case_ids(cls, v):
        """从数据库中提取测试用例ID，支持处理对象列表或ID列表"""
        if v is None:
            return None

        if isinstance(v, list):
            ids = []
            for item in v:
                if isinstance(item, dict):
                    # 如果是字典，提取id字段
                    if 'id' in item:
                        ids.append(item['id'])
                elif isinstance(item, int):
                    # 如果是整数，直接添加
                    ids.append(item)
                elif isinstance(item, str) and item.isdigit():
                    # 如果是数字字符串，转换为整数
                    ids.append(int(item))
            return ids if ids else None

        return v

    class Config:
        from_attributes = True


@router.post("/", response_model=ScenarioScriptTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_scenario_script_task(
    request: CreateScenarioScriptTaskRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    创建场景化脚本生成任务
    """
    logger.info(f"Creating scenario script generation task: {request.task_name}")
    
    # 如果没有指定截图，获取项目所有截图
    screenshot_ids = request.screenshot_ids
    if not screenshot_ids:
        from app.models.screenshot import Screenshot
        result = await db.execute(
            select(Screenshot.id).where(
                Screenshot.project_id == request.project_id,
                Screenshot.platform == request.platform
            )
        )
        screenshot_ids = [row[0] for row in result.all()]
        
        if not screenshot_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No screenshots found for this project and platform"
            )
    
    # 检查截图是否已分析，如果未分析则自动触发分析
    from app.models.screenshot import Screenshot
    from app.tasks.screenshot_analysis import analyze_screenshot_task
    from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY
    from pathlib import Path
    
    result = await db.execute(
        select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
    )
    screenshots = result.scalars().all()
    
    unanalyzed_screenshots = []
    for screenshot in screenshots:
        meta_data = screenshot.meta_data or {}
        has_vision = 'vision_result' in meta_data
        has_analysis_result = 'analysis_result' in meta_data
        if not has_vision and not has_analysis_result:
            unanalyzed_screenshots.append(screenshot)
    
    # 如果有未分析的截图，自动触发分析
    if unanalyzed_screenshots:
        logger.info(f"Found {len(unanalyzed_screenshots)} unanalyzed screenshots, triggering analysis...")
        from app.utils.path_utils import resolve_screenshot_path_safe
        for screenshot in unanalyzed_screenshots:
            local_path = resolve_screenshot_path_safe(screenshot.file_path)
            if local_path and local_path.exists():
                try:
                    analyze_screenshot_task.apply_async(
                        kwargs={
                            'screenshot_id': screenshot.id,
                            'local_path': str(local_path),
                            'platform': screenshot.platform.value if hasattr(screenshot.platform, 'value') else str(screenshot.platform),
                            'project_id': screenshot.project_id,
                            'minio_path': screenshot.minio_path or '',
                            'page_title': screenshot.page_title
                        },
                        queue='analysis',
                        priority=ANALYSIS_TASK_PRIORITY
                    )
                    logger.info(f"Triggered analysis for screenshot {screenshot.id}")
                except Exception as e:
                    logger.warning(f"Failed to trigger analysis for screenshot {screenshot.id}: {e}")
        
        # 如果所有截图都未分析，提示用户等待分析完成
        if len(unanalyzed_screenshots) == len(screenshots):
            logger.warning(f"All screenshots are unanalyzed. Script generation may produce placeholder scripts.")
    
    # 创建任务记录
    task = ScriptGenerationTask(
        project_id=request.project_id,
        task_name=request.task_name,
        screenshot_ids=screenshot_ids,
        platform=request.platform,
        generation_config=request.generation_config or {},
        status=ScriptGenerationStatus.pending
    )
    
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # 启动Celery任务
    celery_task = generate_test_scripts_from_screenshots.apply_async(
        args=[
            task.id,
            screenshot_ids,
            request.project_id,
            request.platform,
            request.generation_config,
        ],
        queue="generation",
        priority=GENERATION_TASK_PRIORITY,
    )

    # 更新任务的Celery任务ID
    task.celery_task_id = celery_task.id
    await db.commit()
    await db.refresh(task)

    logger.info(f"Scenario script generation task created: {task.id}, Celery task: {celery_task.id}")

    return task


@router.get("/", response_model=List[ScenarioScriptTaskListItem])
async def list_scenario_script_tasks(
    project_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    """
    获取场景化脚本生成任务列表
    优化：先获取ID列表，再获取完整记录，避免排序缓冲区溢出
    """
    # 先获取排序后的ID列表（只查询ID，减少内存占用）
    id_query = select(ScriptGenerationTask.id).order_by(desc(ScriptGenerationTask.created_at))
    
    if project_id:
        id_query = id_query.where(ScriptGenerationTask.project_id == project_id)
    
    if status_filter:
        id_query = id_query.where(ScriptGenerationTask.status == status_filter)
    
    id_query = id_query.offset(skip).limit(limit)
    
    # 执行ID查询
    id_result = await db.execute(id_query)
    task_ids = [row[0] for row in id_result.all()]
    
    # 如果没有找到任何ID，直接返回空列表
    if not task_ids:
        return []
    
    # 根据ID列表获取完整记录，并在Python中保持排序顺序
    full_query = select(ScriptGenerationTask).where(
        ScriptGenerationTask.id.in_(task_ids)
    )
    
    result = await db.execute(full_query)
    tasks = result.scalars().all()
    
    # 创建ID到任务的映射，然后按原始ID顺序排序
    task_dict = {task.id: task for task in tasks}
    sorted_tasks = [task_dict[task_id] for task_id in task_ids if task_id in task_dict]
    
    return sorted_tasks


@router.get("/{task_id}", response_model=ScenarioScriptTaskResponse)
async def get_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    获取场景化脚本生成任务详情
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    return task


@router.post("/{task_id}/pause", response_model=ScenarioScriptTaskResponse)
async def pause_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    暂停场景化脚本生成任务
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    if not task.can_pause():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot pause task in status: {task.status}"
        )

    # 暂停Celery任务（发送信号）
    if task.celery_task_id:
        # 通过Redis设置暂停标志
        from app.core.config import settings
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.set(f"task_pause:{task.celery_task_id}", "1")

    task.mark_as_paused()
    await db.commit()
    await db.refresh(task)

    logger.info(f"Scenario script generation task {task_id} paused")

    return task


@router.post("/{task_id}/resume", response_model=ScenarioScriptTaskResponse)
async def resume_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    恢复场景化脚本生成任务
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    if not task.can_resume():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot resume task in status: {task.status}"
        )

    # 恢复Celery任务（清除暂停标志）
    if task.celery_task_id:
        from app.core.config import settings
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.delete(f"task_pause:{task.celery_task_id}")

    task.mark_as_resumed()
    await db.commit()
    await db.refresh(task)

    logger.info(f"Scenario script generation task {task_id} resumed")

    return task


@router.post("/{task_id}/cancel", response_model=ScenarioScriptTaskResponse)
async def cancel_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    取消场景化脚本生成任务
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    if not task.can_cancel():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel task in status: {task.status}"
        )

    # 取消Celery任务
    if task.celery_task_id:
        celery_app.control.revoke(task.celery_task_id, terminate=True)
        # 设置取消标志
        from app.core.config import settings
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.set(f"task_cancel:{task.celery_task_id}", "1")

    task.mark_as_cancelled()
    await db.commit()
    await db.refresh(task)

    logger.info(f"Scenario script generation task {task_id} cancelled")

    return task


@router.post("/{task_id}/restart", response_model=ScenarioScriptTaskResponse)
async def restart_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    重新执行场景化脚本生成任务
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    if not task.can_restart():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot restart task in status: {task.status}"
        )

    # 重置任务状态
    task.status = ScriptGenerationStatus.pending
    task.completed_scenarios = 0
    task.progress_percentage = 0.0
    task.current_scenario = None
    task.error_message = None
    task.started_at = None
    task.completed_at = None

    await db.commit()
    await db.refresh(task)

    # 重新启动Celery任务
    celery_task = generate_test_scripts_from_screenshots.apply_async(
        args=[
            task.id,
            task.screenshot_ids,
            task.project_id,
            task.platform,
            task.generation_config,
        ],
        queue="generation",
        priority=GENERATION_TASK_PRIORITY,
    )

    # 更新任务的Celery任务ID
    task.celery_task_id = celery_task.id
    task.status = ScriptGenerationStatus.running
    task.started_at = datetime.utcnow()

    await db.commit()
    await db.refresh(task)

    logger.info(f"Scenario script generation task {task_id} restarted with Celery task {celery_task.id}")

    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scenario_script_task(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    删除场景化脚本生成任务
    """
    result = await db.execute(
        select(ScriptGenerationTask).where(ScriptGenerationTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Script generation task not found"
        )
    
    # 如果任务正在运行，先取消它
    if task.status in [ScriptGenerationStatus.running, ScriptGenerationStatus.paused]:
        # 取消Celery任务
        if task.celery_task_id:
            celery_app.control.revoke(task.celery_task_id, terminate=True)
            # 设置取消标志
            from app.core.config import settings
            import redis
            r = redis.from_url(settings.REDIS_URL)
            r.set(f"task_cancel:{task.celery_task_id}", "1")
    
    # 删除任务
    await db.delete(task)
    await db.commit()
    
    logger.info(f"Scenario script generation task {task_id} deleted")
    return None
