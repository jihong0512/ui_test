"""
截图识别API端点
使用 Midscene + Qwen-VL-Plus 实现截图识别、元素识别和UI组件操作
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List, Optional
from pathlib import Path

from app.core.database import get_db
from app.models.user import User
from app.models.screenshot import Screenshot
from app.services.screenshot_recognition_service import screenshot_recognition_service
from loguru import logger

router = APIRouter()


class RecognitionRequest(BaseModel):
    """识别请求"""
    screenshot_id: Optional[int] = None
    screenshot_path: Optional[str] = None
    recognition_type: str = "full"  # full, elements, text, ui_components


class ElementLocationRequest(BaseModel):
    """元素定位请求"""
    screenshot_id: Optional[int] = None
    screenshot_path: Optional[str] = None
    element_description: str


@router.post("/recognize")
async def recognize_screenshot(
    request: RecognitionRequest,
    db: AsyncSession = Depends(get_db)
):
    """识别截图内容"""
    screenshot_path = None
    
    # 如果提供了screenshot_id，从数据库获取路径
    if request.screenshot_id:
        result = await db.execute(
            select(Screenshot).where(Screenshot.id == request.screenshot_id)
        )
        screenshot = result.scalar_one_or_none()
        if not screenshot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Screenshot not found"
            )
        screenshot_path = screenshot.file_path
    
    # 如果提供了screenshot_path，直接使用
    elif request.screenshot_path:
        screenshot_path = request.screenshot_path
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either screenshot_id or screenshot_path must be provided"
        )
    
    # 检查文件是否存在
    from app.utils.path_utils import resolve_screenshot_path_safe
    resolved_path = resolve_screenshot_path_safe(screenshot_path)
    if not resolved_path or not resolved_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot file not found"
        )
    screenshot_path = str(resolved_path)
    
    # 执行识别
    result = await screenshot_recognition_service.recognize_screenshot(
        screenshot_path=screenshot_path,
        recognition_type=request.recognition_type
    )
    
    return result


@router.post("/recognize-upload")
async def recognize_uploaded_screenshot(
    file: UploadFile = File(...),
    recognition_type: str = "full"
):
    """识别上传的截图"""
    # 保存上传的文件
    temp_dir = Path("/tmp/uitest_uploads")
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    temp_file = temp_dir / file.filename
    content = await file.read()
    temp_file.write_bytes(content)
    
    try:
        # 执行识别
        result = await screenshot_recognition_service.recognize_screenshot(
            screenshot_path=str(temp_file),
            recognition_type=recognition_type
        )
        
        return result
    
    finally:
        # 清理临时文件
        if temp_file.exists():
            temp_file.unlink()


@router.post("/locate-element")
async def locate_element(
    request: ElementLocationRequest,
    db: AsyncSession = Depends(get_db)
):
    """在截图中定位元素"""
    screenshot_path = None
    
    # 如果提供了screenshot_id，从数据库获取路径
    if request.screenshot_id:
        result = await db.execute(
            select(Screenshot).where(Screenshot.id == request.screenshot_id)
        )
        screenshot = result.scalar_one_or_none()
        if not screenshot:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Screenshot not found"
            )
        screenshot_path = screenshot.file_path
    
    # 如果提供了screenshot_path，直接使用
    elif request.screenshot_path:
        screenshot_path = request.screenshot_path
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either screenshot_id or screenshot_path must be provided"
        )
    
    # 检查文件是否存在
    from app.utils.path_utils import resolve_screenshot_path_safe
    resolved_path = resolve_screenshot_path_safe(screenshot_path)
    if not resolved_path or not resolved_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot file not found"
        )
    screenshot_path = str(resolved_path)
    
    # 执行元素定位
    result = await screenshot_recognition_service.locate_element_in_screenshot(
        screenshot_path=screenshot_path,
        element_description=request.element_description
    )
    
    return result


@router.post("/batch-recognize")
async def batch_recognize_screenshots(
    screenshot_ids: List[int],
    recognition_type: str = "full",
    db: AsyncSession = Depends(get_db)
):
    """批量识别截图"""
    # 获取截图列表
    result = await db.execute(
        select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
    )
    screenshots = result.scalars().all()
    
    if not screenshots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots found"
        )
    
    # 批量识别
    from app.utils.path_utils import resolve_screenshot_path_safe
    results = []
    for screenshot in screenshots:
        local_path = resolve_screenshot_path_safe(screenshot.file_path)
        if not local_path or not local_path.exists():
            results.append({
                "screenshot_id": screenshot.id,
                "success": False,
                "error": "File not found"
            })
            continue
        
        try:
            result = await screenshot_recognition_service.recognize_screenshot(
                screenshot_path=str(local_path),
                recognition_type=recognition_type
            )
            results.append({
                "screenshot_id": screenshot.id,
                **result
            })
        except Exception as e:
            logger.error(f"Error recognizing screenshot {screenshot.id}: {e}")
            results.append({
                "screenshot_id": screenshot.id,
                "success": False,
                "error": str(e)
            })
    
    return {
        "success": True,
        "results": results,
        "total": len(results)
    }













