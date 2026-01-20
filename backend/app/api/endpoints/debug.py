"""
调试功能API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.models.user import User
from app.models.test_case import TestCase
from app.models.debug_record import DebugRecord, DebugStatus
from app.models.project import PlatformEnum
from app.tasks.debug_task import execute_debug_task
from celery.result import AsyncResult
from app.tasks.celery_app import celery_app
from loguru import logger

router = APIRouter()


class DebugRequest(BaseModel):
    """调试请求模型"""
    test_case_id: int
    scenario_name: Optional[str] = None
    modified_script: Optional[str] = None  # 用户修改后的脚本
    collect_only: bool = True
    timeout: int = 60
    device_id: Optional[str] = None  # 设备ID
    device_type: Optional[str] = None  # 设备类型（android/ios/web）


class DebugRecordResponse(BaseModel):
    """调试记录响应模型"""
    id: int
    test_case_id: int
    scenario_name: Optional[str]
    original_script: Optional[str]
    modified_script: Optional[str]
    platform: PlatformEnum
    status: DebugStatus
    exit_code: Optional[int]
    stdout: Optional[str]
    stderr: Optional[str]
    debug_log: Optional[str]
    execution_time: Optional[int]
    error_message: Optional[str]
    extra_metadata: Optional[Dict[str, Any]]
    created_by: Optional[int]
    celery_task_id: Optional[str]
    progress: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ScenarioSelectionRequest(BaseModel):
    """场景选择请求模型"""
    test_case_ids: List[int]  # 要调试的测试用例ID列表


class BatchDebugRequest(BaseModel):
    """批量调试请求模型"""
    test_cases: List[Dict[str, Any]]  # 用例列表，包含 test_case_id, modified_script, order 等
    platform: PlatformEnum  # 调试平台
    collect_only: bool = True
    timeout: int = 60


@router.post("/start", response_model=DebugRecordResponse, status_code=status.HTTP_201_CREATED)
async def start_debug(
    request: DebugRequest,
    db: AsyncSession = Depends(get_db)
):
    """启动单个调试任务"""
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(TestCase.id == request.test_case_id)
    )
    test_case = result.scalar_one_or_none()
    
    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found"
        )
    
    # 确定使用的脚本（用户修改的或原始的）
    script_to_debug = request.modified_script or test_case.script_content
    
    if not script_to_debug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No script content available"
        )
    
    # 如果指定了设备，校验设备是否可用
    if request.device_id and request.device_type:
        from app.services.device_validator import device_validator
        validation_result = await device_validator.validate_device(
            request.device_id,
            request.device_type,
            test_case.platform.value
        )
        
        if not validation_result.get("valid"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Device validation failed: {validation_result.get('error')}"
            )
    
    # 创建调试记录
    debug_record = DebugRecord(
        test_case_id=test_case.id,
        scenario_name=request.scenario_name or test_case.name,
        original_script=test_case.script_content,
        modified_script=request.modified_script,
        platform=test_case.platform,
        status=DebugStatus.PENDING,
        created_by=None,
        progress=0,
        extra_metadata={
            "device_id": request.device_id,
            "device_type": request.device_type
        } if request.device_id else None
    )
    
    db.add(debug_record)
    await db.commit()
    await db.refresh(debug_record)
    
    # 使用Celery异步执行调试
    celery_task = execute_debug_task.delay(
        debug_record.id,
        script_to_debug,
        test_case.platform.value,
        request.collect_only,
        request.timeout,
        request.device_id,
        request.device_type
    )
    
    # 保存Celery任务ID
    debug_record.celery_task_id = celery_task.id
    await db.commit()
    await db.refresh(debug_record)
    
    return debug_record


@router.post("/batch-start", response_model=List[DebugRecordResponse], status_code=status.HTTP_201_CREATED)
async def batch_start_debug(
    request: BatchDebugRequest,
    db: AsyncSession = Depends(get_db)
):
    """批量启动调试任务"""
    debug_records = []
    
    # 按顺序处理用例
    sorted_cases = sorted(request.test_cases, key=lambda x: x.get('order', 0))
    
    for case_data in sorted_cases:
        test_case_id = case_data.get('test_case_id')
        modified_script = case_data.get('modified_script')
        
        # 获取测试用例
        result = await db.execute(
            select(TestCase).where(TestCase.id == test_case_id)
        )
        test_case = result.scalar_one_or_none()
        
        if not test_case:
            continue
        
        # 确定使用的脚本
        script_to_debug = modified_script or test_case.script_content
        
        if not script_to_debug:
            continue
        
        # 创建调试记录
        debug_record = DebugRecord(
            test_case_id=test_case.id,
            scenario_name=case_data.get('scenario_name') or test_case.name,
            original_script=test_case.script_content,
            modified_script=modified_script,
            platform=request.platform,
            status=DebugStatus.PENDING,
            created_by=None,
            progress=0
        )
        
        db.add(debug_record)
        await db.flush()
        
        # 使用Celery异步执行调试
        celery_task = execute_debug_task.delay(
            debug_record.id,
            script_to_debug,
            request.platform.value,
            request.collect_only,
            request.timeout
        )
        
        # 保存Celery任务ID
        debug_record.celery_task_id = celery_task.id
        debug_records.append(debug_record)
    
    await db.commit()
    
    # 刷新所有记录
    for record in debug_records:
        await db.refresh(record)
    
    return debug_records


@router.post("/records/{record_id}/pause")
async def pause_debug_task(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """暂停调试任务"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    debug_record = result.scalar_one_or_none()
    
    if not debug_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    if debug_record.status not in [DebugStatus.PENDING, DebugStatus.RUNNING]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot pause task in {debug_record.status} status"
        )
    
    debug_record.status = DebugStatus.PAUSED
    await db.commit()
    
    return {"success": True, "message": "Task paused"}


@router.post("/records/{record_id}/resume")
async def resume_debug_task(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """继续调试任务"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    debug_record = result.scalar_one_or_none()
    
    if not debug_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    if debug_record.status != DebugStatus.PAUSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot resume task in {debug_record.status} status"
        )
    
    debug_record.status = DebugStatus.PENDING
    await db.commit()
    
    # 如果任务ID存在，重新启动任务
    if debug_record.celery_task_id:
        # 获取原始脚本
        script_to_debug = debug_record.modified_script or debug_record.original_script
        if script_to_debug:
            celery_task = execute_debug_task.delay(
                debug_record.id,
                script_to_debug,
                debug_record.platform.value,
                True,  # collect_only
                60  # timeout
            )
            debug_record.celery_task_id = celery_task.id
            await db.commit()
    
    return {"success": True, "message": "Task resumed"}


@router.post("/records/{record_id}/retry")
async def retry_debug_task(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """重试调试任务"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    debug_record = result.scalar_one_or_none()
    
    if not debug_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    if debug_record.status not in [DebugStatus.FAILED, DebugStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot retry task in {debug_record.status} status"
        )
    
    # 重置状态
    debug_record.status = DebugStatus.PENDING
    debug_record.progress = 0
    debug_record.error_message = None
    debug_record.completed_at = None
    await db.commit()
    
    # 获取原始脚本
    script_to_debug = debug_record.modified_script or debug_record.original_script
    if not script_to_debug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No script content available"
        )
    
    # 重新启动任务
    celery_task = execute_debug_task.delay(
        debug_record.id,
        script_to_debug,
        debug_record.platform.value,
        True,  # collect_only
        60  # timeout
    )
    
    debug_record.celery_task_id = celery_task.id
    await db.commit()
    await db.refresh(debug_record)
    
    return {"success": True, "message": "Task retried", "debug_record": debug_record}


@router.post("/records/{record_id}/cancel")
async def cancel_debug_task(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """取消调试任务"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    debug_record = result.scalar_one_or_none()
    
    if not debug_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    if debug_record.status in [DebugStatus.SUCCESS, DebugStatus.CANCELLED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel task in {debug_record.status} status"
        )
    
    # 取消Celery任务
    if debug_record.celery_task_id:
        celery_app.control.revoke(debug_record.celery_task_id, terminate=True)
    
    debug_record.status = DebugStatus.CANCELLED
    debug_record.completed_at = datetime.utcnow()
    await db.commit()
    
    return {"success": True, "message": "Task cancelled"}


@router.get("/records/{record_id}/status")
async def get_debug_task_status(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取调试任务状态和进度"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    debug_record = result.scalar_one_or_none()
    
    if not debug_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    # 获取Celery任务状态
    celery_status = None
    if debug_record.celery_task_id:
        try:
            task_result = AsyncResult(debug_record.celery_task_id, app=celery_app)
            celery_status = {
                "state": task_result.state,
                "ready": task_result.ready(),
                "successful": task_result.successful() if task_result.ready() else None,
                "failed": task_result.failed() if task_result.ready() else None,
            }
        except Exception as e:
            logger.error(f"Error getting celery task status: {e}")
    
    return {
        "debug_record": debug_record,
        "celery_status": celery_status
    }


@router.get("/records", response_model=List[DebugRecordResponse])
async def list_debug_records(
    test_case_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """获取调试记录列表"""
    query = select(DebugRecord)
    
    if test_case_id:
        query = query.where(DebugRecord.test_case_id == test_case_id)
    
    query = query.offset(skip).limit(limit).order_by(DebugRecord.created_at.desc())
    
    result = await db.execute(query)
    records = result.scalars().all()
    
    return records


@router.get("/records/{record_id}", response_model=DebugRecordResponse)
async def get_debug_record(
    record_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取调试记录详情"""
    result = await db.execute(
        select(DebugRecord).where(DebugRecord.id == record_id)
    )
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug record not found"
        )
    
    return record


@router.post("/select-scenarios")
async def select_scenarios_for_debug(
    request: ScenarioSelectionRequest,
    db: AsyncSession = Depends(get_db)
):
    """获取可调试的场景列表（用于弹窗选择）"""
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(TestCase.id.in_(request.test_case_ids))
    )
    test_cases = result.scalars().all()
    
    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No test cases found"
        )
    
    # 构建场景列表
    scenarios = []
    for test_case in test_cases:
        scenarios.append({
            "test_case_id": test_case.id,
            "scenario_name": test_case.name,
            "description": test_case.description,
            "platform": test_case.platform.value,
            "has_script": bool(test_case.script_content),
            "script_preview": test_case.script_content[:200] if test_case.script_content else None
        })
    
    return {
        "success": True,
        "scenarios": scenarios,
        "total": len(scenarios)
    }


@router.get("/devices")
async def list_available_devices(
    platform: Optional[str] = None
):
    """列出可用的设备"""
    from app.services.device_validator import device_validator
    
    if platform:
        devices = await device_validator.list_available_devices(platform.lower())
    else:
        # 列出所有平台的设备
        android_devices = await device_validator.list_available_devices("android")
        ios_devices = await device_validator.list_available_devices("ios")
        web_devices = await device_validator.list_available_devices("web")
        devices = android_devices + ios_devices + web_devices
    
    return {
        "success": True,
        "devices": devices,
        "total": len(devices)
    }

