"""
多设备并行测试执行API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.models.user import User
from app.models.project import PlatformEnum
from app.core.distributed_test_executor import distributed_test_executor

router = APIRouter()


class DeviceRegisterRequest(BaseModel):
    """设备注册请求模型"""
    device_id: str
    device_info: Dict[str, Any]


class DeviceResponse(BaseModel):
    """设备响应模型"""
    device_id: str
    platform: Optional[str]
    status: str
    capabilities: Dict[str, Any]
    registered_at: str


class DistributedTestRequest(BaseModel):
    """分布式测试请求模型"""
    test_case_ids: List[int]
    execution_config: Dict[str, Any]
    project_id: int
    platform: PlatformEnum


class DistributedTestResponse(BaseModel):
    """分布式测试响应模型"""
    execution_id: str
    success: bool
    total_tests: int
    passed_tests: int
    failed_tests: int
    success_rate: float
    execution_time: float
    resource_results: List[Dict[str, Any]]
    schedule_info: Dict[str, Any]


@router.post("/devices/register", response_model=DeviceResponse)
async def register_device(
    request: DeviceRegisterRequest,
):
    """
    注册设备到设备池
    """
    success = await distributed_test_executor.register_device(
        request.device_id,
        request.device_info
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="设备注册失败"
        )
    
    device_info = await distributed_test_executor.device_pool.get_device_info(
        request.device_id
    )
    
    return DeviceResponse(
        device_id=request.device_id,
        platform=device_info.get('platform'),
        status=device_info.get('status', 'available'),
        capabilities=device_info.get('capabilities', {}),
        registered_at=device_info.get('registered_at', datetime.now().isoformat())
    )


@router.get("/devices", response_model=List[DeviceResponse])
async def list_devices(
    platform: Optional[str] = None,
    status: Optional[str] = None,
):
    """
    列出设备池中的设备
    """
    devices = await distributed_test_executor.list_devices(
        platform=platform.lower() if platform else None,
        status=status
    )
    
    return [
        DeviceResponse(
            device_id=d['device_id'],
            platform=d.get('platform'),
            status=d.get('status', 'unknown'),
            capabilities=d.get('capabilities', {}),
            registered_at=d.get('registered_at', datetime.now().isoformat())
        )
        for d in devices
    ]


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unregister_device(
    device_id: str,
):
    """
    注销设备
    """
    success = await distributed_test_executor.device_pool.unregister_device(device_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )
    
    return None


@router.post("/execute", response_model=DistributedTestResponse)
async def execute_distributed_tests(
    request: DistributedTestRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    执行分布式测试
    """
    from sqlalchemy import select
    from app.models.test_case import TestCase
    
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(
            TestCase.id.in_(request.test_case_ids),
            TestCase.project_id == request.project_id
        )
    )
    test_cases = result.scalars().all()
    
    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到测试用例"
        )
    
    # 转换为字典格式
    test_case_dicts = [
        {
            'id': tc.id,
            'name': tc.name,
            'script_content': tc.script_content,
            'platform': tc.platform.value
        }
        for tc in test_cases
    ]
    
    # 定义测试执行函数
    async def test_executor(test_case, execution_config, device_id):
        """测试执行函数"""
        # 这里应该调用实际的测试执行逻辑
        # 简化实现
        return {
            'name': test_case.get('name', '未知'),
            'success': True,
            'execution_time': 1.0
        }
    
    # 执行分布式测试
    execution_result = await distributed_test_executor.execute_distributed_tests(
        test_case_dicts,
        request.execution_config,
        test_executor
    )
    
    execution_id = f"distributed_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    return DistributedTestResponse(
        execution_id=execution_id,
        success=execution_result.get('success', False),
        total_tests=execution_result.get('total_tests', 0),
        passed_tests=execution_result.get('passed_tests', 0),
        failed_tests=execution_result.get('failed_tests', 0),
        success_rate=execution_result.get('success_rate', 0),
        execution_time=execution_result.get('execution_time', 0),
        resource_results=execution_result.get('resource_results', []),
        schedule_info=execution_result.get('schedule_info', {})
    )













