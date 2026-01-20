"""
设备管理API
- 列出当前可用设备（android / ios / web）
- 校验指定设备
"""
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query

from app.services.device_validator import DeviceValidator

router = APIRouter()


@router.get("/available")
async def list_available_devices(platform: Optional[str] = Query(None, description="平台：android/ios/web 或留空表示全部")):
    """
    列出当前可用的设备/目标。
    """
    data = await DeviceValidator.list_devices(platform)
    return data


@router.get("/validate")
async def validate_device(
    device_id: str = Query(..., description="设备ID/浏览器名称"),
    device_type: str = Query(..., description="设备类型：android/ios/web"),
    platform: str = Query(..., description="平台：android/ios/web"),
):
    """
    校验单个设备可用性。
    """
    result = await DeviceValidator.validate_device(device_id, device_type, platform)
    if not result.get("valid"):
        raise HTTPException(status_code=400, detail=result)
    return result
