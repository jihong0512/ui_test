"""
截图管理API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from pathlib import Path
from loguru import logger
from app.utils.log_highlight import (
    log_info_highlight,
    log_error_highlight,
    log_success
)
import redis.asyncio as redis
import json
import io

from app.core.database import get_db
from app.core.config import settings
from app.core.pagination import MAX_LIST_LIMIT
from app.models.user import User
from app.models.screenshot import Screenshot
from app.models.test_task import TestTask, TaskStatus, ExecutionType
from app.models.project import PlatformEnum, Project
from app.services.web_automation import web_automation_service
from app.services.android_automation import android_automation_service
from app.services.ui_analysis_pipeline import ui_analysis_pipeline
from app.utils.minio_client import minio_client
from app.utils.graph_store import graph_store
from app.utils.chromadb_vector_store import chromadb_vector_store
from app.utils.redis_storage import (
    get_list_from_redis,
    enqueue_store_list_cache,
)
from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY

router = APIRouter()


class ScreenshotResponse(BaseModel):
    """截图响应模型"""
    id: int
    project_id: int
    project_name: Optional[str] = None
    task_id: Optional[int] = None
    file_path: str
    minio_path: str
    file_name: Optional[str] = None
    page_title: Optional[str]
    page_url: Optional[str]
    platform: PlatformEnum
    meta_data: Optional[Dict[str, Any]]
    created_at: datetime
    presigned_url: Optional[str] = None
    file_exists: Optional[bool] = None
    analysis_summary: Optional[Dict[str, Any]] = None
    ai_test_script: Optional[str] = None

    class Config:
        from_attributes = True


class UpdateScreenshotRequest(BaseModel):
    """更新截图请求"""
    page_title: Optional[str] = None
    page_url: Optional[str] = None
    meta_data: Optional[Dict[str, Any]] = None


class CrawlWebRequest(BaseModel):
    """Web爬取请求模型"""
    project_id: int
    url: str
    username: Optional[str] = None
    password: Optional[str] = None


class CrawlAndroidRequest(BaseModel):
    """Android爬取请求模型"""
    project_id: int
    package: str
    activity: str
    username: Optional[str] = None
    password: Optional[str] = None


def extract_object_name(minio_path: str) -> str:
    """
    从minio路径中提取对象名
    
    Args:
        minio_path: MinIO路径，格式为 "bucket-name/object/path" 或直接的对象路径
        
    Returns:
        str: 提取的对象名
    """
    if not minio_path:
        raise ValueError("MinIO path cannot be empty")
    
    if '/' in minio_path:
        parts = minio_path.split('/', 1)
        if len(parts) > 1 and parts[1]:
            return parts[1]
    
    # 如果没有bucket前缀或者是直接的对象路径，直接返回
    return minio_path


def safe_get_presigned_url(minio_path: str, expires_seconds: int = 3600) -> Optional[str]:
    """
    安全地生成预签名URL
    
    Args:
        minio_path: MinIO路径
        expires_seconds: URL过期时间（秒）
        
    Returns:
        Optional[str]: 预签名URL，失败时返回None
    """
    if not minio_path:
        logger.error("MinIO path is empty")
        return None
    
    try:
        # 提取对象名
        object_name = extract_object_name(minio_path)
        
        # 验证对象名
        if not object_name or object_name.strip() == "":
            logger.error(f"Invalid object name from path: {minio_path}")
            return None
        
        logger.debug(f"Generating presigned URL for minio_path: {minio_path}, object_name: {object_name}")
        
        # 检查文件是否存在
        try:
            file_exists = minio_client.file_exists(object_name)
            if not file_exists:
                logger.warning(f"File does not exist in MinIO: {object_name} (minio_path: {minio_path})")
                return None
        except Exception as e:
            logger.error(f"Error checking file existence for {object_name}: {e}", exc_info=True)
            # 即使检查失败，也尝试生成URL（可能文件存在但检查有问题）
            # 继续执行，让get_presigned_url来处理
        
        # 生成预签名URL
        try:
            presigned_url = minio_client.get_presigned_url(object_name, timedelta(seconds=expires_seconds))
            
            if not presigned_url:
                logger.error(f"Failed to generate presigned URL for: {object_name}")
                return None
            
            logger.debug(f"Successfully generated presigned URL for: {object_name}")
            return presigned_url
        except Exception as e:
            logger.error(f"Exception while generating presigned URL for {object_name}: {e}", exc_info=True)
            return None
        
    except Exception as e:
        logger.error(f"Error generating presigned URL for {minio_path}: {e}", exc_info=True)
        return None


def create_screenshot_response(screenshot: Screenshot, project_name: Optional[str] = None) -> Dict[str, Any]:
    """
    创建截图响应数据
    
    Args:
        screenshot: 截图对象
        project_name: 项目名称（可选）
        
    Returns:
        Dict[str, Any]: 响应数据字典
    """
    response_data = {
        "id": screenshot.id,
        "project_id": screenshot.project_id,
        "project_name": project_name,
        "task_id": screenshot.task_id,
        "file_path": screenshot.file_path,
        "file_name": getattr(screenshot, 'file_name', None),  # 添加文件名字段
        "minio_path": screenshot.minio_path,
        "page_title": screenshot.page_title,
        "page_url": screenshot.page_url,
        "platform": screenshot.platform,
        "meta_data": screenshot.meta_data,
        "created_at": screenshot.created_at,
        "presigned_url": None,
        "file_exists": None,  # 初始化为None，后面会设置
        "analysis_summary": None,
        "ai_test_script": None
    }
    
    if screenshot.meta_data:
        response_data["analysis_summary"] = screenshot.meta_data.get("analysis_summary")
        response_data["ai_test_script"] = screenshot.meta_data.get("generated_script")
    
    # 使用后端代理 URL 而不是预签名 URL
    # 这样可以避免预签名 URL 的签名问题
    if screenshot.minio_path:
        # 正确检查MinIO中的文件是否存在
        try:
            from app.utils.minio_client import MinIOClient
            minio_client = MinIOClient()

            # 数据库中的minio_path包含bucket名称，需要去掉bucket部分
            object_name = screenshot.minio_path
            if object_name.startswith(f"{minio_client.bucket_name}/"):
                object_name = object_name[len(minio_client.bucket_name) + 1:]

            file_exists = minio_client.file_exists(object_name)
            response_data["file_exists"] = file_exists

            if file_exists:
                logger.info(f"✅ File exists in MinIO: {object_name}")
            else:
                logger.warning(f"❌ File not found in MinIO: {object_name}")

        except Exception as e:
            logger.error(f"Error checking file existence for screenshot {screenshot.id}: {e}")
            response_data["file_exists"] = False

        # 使用后端代理 URL（完整路径，前端会通过 API base URL 访问）
        # 前端 API base URL 是 http://localhost:8007/api/v1
        # 所以这里返回相对路径即可
        response_data["presigned_url"] = f"/api/v1/screenshots/{screenshot.id}/image"
    else:
        logger.warning(f"Screenshot {screenshot.id} has no minio_path")
        response_data["file_exists"] = False
    
    return response_data


@router.post("/crawl/web", status_code=status.HTTP_202_ACCEPTED)
async def crawl_web(
    request: CrawlWebRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    爬取Web应用并截图（创建任务）
    """
    # 创建爬取任务
    task_name = f"Web爬取任务 - {request.url}"
    task = TestTask(
        name=task_name,
        project_id=request.project_id,
        platform=PlatformEnum.WEB,
        task_type="crawl",
        crawl_config={
            "url": request.url,
            "username": request.username,
            "password": request.password
        },
        execution_type=ExecutionType.IMMEDIATE,
        status=TaskStatus.PENDING,
        created_by=None,
        total_screenshots=50  # 预估截图数量
    )
    
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 启动后台任务
    try:
        from app.tasks.screenshot_crawl import execute_crawl_task
        execute_crawl_task.delay(task.id)
    except Exception as e:
        logger.error(f"Failed to start crawl task: {e}")
        # 即使任务启动失败，也返回任务ID，用户可以手动启动
        task.status = TaskStatus.PENDING
        await db.commit()
    
    return {
        "message": "Web crawling task created",
        "task_id": task.id,
        "project_id": request.project_id
    }


@router.post("/crawl/android", status_code=status.HTTP_202_ACCEPTED)
async def crawl_android(
    request: CrawlAndroidRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    爬取Android应用并截图（创建任务）
    """
    # 创建爬取任务
    task_name = f"Android爬取任务 - {request.package}"
    task = TestTask(
        name=task_name,
        project_id=request.project_id,
        platform=PlatformEnum.ANDROID,
        task_type="crawl",
        crawl_config={
            "package": request.package,
            "activity": request.activity,
            "username": request.username,
            "password": request.password
        },
        execution_type=ExecutionType.IMMEDIATE,
        status=TaskStatus.PENDING,
        created_by=None,
        total_screenshots=30  # 预估截图数量
    )
    
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 启动后台任务
    try:
        from app.tasks.screenshot_crawl import execute_crawl_task
        execute_crawl_task.delay(task.id)
    except Exception as e:
        logger.error(f"Failed to start crawl task: {e}")
        # 即使任务启动失败，也返回任务ID，用户可以手动启动
        task.status = TaskStatus.PENDING
        await db.commit()
    
    return {
        "message": "Android crawling task created",
        "task_id": task.id,
        "project_id": request.project_id
    }


@router.get("/", response_model=List[ScreenshotResponse])
async def list_screenshots(
    project_id: Optional[int] = None,
    platform: Optional[str] = None,
    task_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    db: AsyncSession = Depends(get_db)
):
    """获取截图列表（分页，优先从 Redis 列表缓存获取）"""
    query = select(Screenshot)
    
    if project_id:
        query = query.where(Screenshot.project_id == project_id)
    
    if platform:
        # 平台字段筛选忽略大小写
        platform_lower = platform.lower()
        query = query.where(func.lower(Screenshot.platform) == platform_lower)
    
    if task_id:
        query = query.where(Screenshot.task_id == task_id)
    
    query = query.offset(skip).limit(limit).order_by(Screenshot.created_at.desc())
    
    # 1. 先尝试从 Redis 列表缓存获取
    platform_key = platform.lower() if platform else "all"
    proj_key = project_id if project_id is not None else "all"
    task_key = task_id if task_id is not None else "all"
    cache_key = f"{proj_key}:{platform_key}:{task_key}:{skip}:{limit}"
    cached_screenshots = await get_list_from_redis("screenshot_list", cache_key)
    # 只有当缓存中有实际数据时才返回缓存，空数组也要查询数据库
    if cached_screenshots is not None and len(cached_screenshots) > 0:
        return cached_screenshots
    
    # 2. 未命中缓存，查询数据库
    result = await db.execute(query)
    screenshots = result.scalars().all()
    
    # 获取所有相关的项目信息
    project_ids = list(set([s.project_id for s in screenshots]))
    projects_map = {}
    if project_ids:
        projects_query = select(Project).where(Project.id.in_(project_ids))
        projects_result = await db.execute(projects_query)
        projects = projects_result.scalars().all()
        projects_map = {p.id: p.name for p in projects}

    # 预处理：收集未分析的截图，列表渲染后在后台自动异步触发分析，避免页面等待
    pending_analysis_ids: list[int] = []
    auto_trigger_limit = 20  # 单次自动触发的最大数量，防止队列被一口气打爆
    for screenshot in screenshots:
        meta = screenshot.meta_data or {}
        status = meta.get("analysis_status")
        # 仅对未处理或标记为pending的截图触发后台分析
        if status not in ("processing", "completed", "queued"):
            pending_analysis_ids.append(screenshot.id)
            if len(pending_analysis_ids) >= auto_trigger_limit:
                break

    # 如果存在待分析的截图，标记状态并异步推送到 Celery analysis 队列
    if pending_analysis_ids:
        try:
            from app.tasks.screenshot_analysis import batch_analyze_screenshots_task
            from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY
            from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY
            trigger_time = datetime.utcnow().isoformat()

            for screenshot in screenshots:
                if screenshot.id in pending_analysis_ids:
                    meta = screenshot.meta_data or {}
                    meta.update(
                        {
                            "analysis_status": "queued",
                            "analysis_triggered_at": trigger_time,
                            "analysis_trigger_source": "list_screenshots",
                        }
                    )
                    screenshot.meta_data = meta
            await db.commit()

            batch_analyze_screenshots_task.apply_async(
                kwargs={
                    "screenshot_ids": pending_analysis_ids,
                    "max_workers": 4,
                },
                queue="analysis",
                priority=ANALYSIS_TASK_PRIORITY,
            )
            logger.info(
                "Auto-triggered background analysis for %s screenshots from list view: %s",
                len(pending_analysis_ids),
                pending_analysis_ids,
            )
        except Exception as e:
            logger.warning(
                "Failed to auto-trigger analysis from list view: %s", e, exc_info=True
            )
            try:
                await db.rollback()
            except Exception:
                pass

    # 为每个截图生成响应数据
    screenshot_list = []
    for screenshot in screenshots:
        project_name = projects_map.get(screenshot.project_id)
        response_data = create_screenshot_response(screenshot, project_name=project_name)
        screenshot_list.append(response_data)
    
    logger.info(f"Retrieved {len(screenshot_list)} screenshots")
    
    # 3. 将列表写入 Redis，TTL 5 分钟
    try:
        # ScreenshotResponse 是 Pydantic 模型，可以直接调用 model_dump
        serialized = [resp.model_dump(mode="json") for resp in screenshot_list]
        await enqueue_store_list_cache("screenshot_list", cache_key, serialized, ttl_seconds=300)
    except Exception:
        # 缓存失败不影响主流程
        pass
    
    return screenshot_list


@router.post("/trigger-batch-analysis", status_code=status.HTTP_202_ACCEPTED)
async def trigger_batch_analysis(
    project_id: Optional[int] = Query(None),
    platform: Optional[str] = Query(None),
    batch_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """
    触发批量分析任务
    
    查找未分析的截图（analysis_status 为 pending 或不存在），分批触发分析任务
    每次处理 batch_size 张图片（默认20张）
    """
    try:
        from app.tasks.screenshot_analysis import analyze_screenshot_task
        from app.tasks.celery_app import ANALYSIS_TASK_PRIORITY
        
        # 构建查询条件：查找待分析的截图
        # 先获取所有符合条件的截图，然后在 Python 中过滤 JSON 字段
        query = select(Screenshot)
        
        if project_id:
            query = query.where(Screenshot.project_id == project_id)
        
        if platform:
            # 平台字段筛选忽略大小写
            platform_lower = platform.lower()
            query = query.where(func.lower(Screenshot.platform) == platform_lower)
        
        # 按创建时间排序，优先处理较早的截图
        query = query.order_by(Screenshot.created_at.asc())
        
        result = await db.execute(query)
        all_screenshots = result.scalars().all()
        
        # 在 Python 中过滤：查找 analysis_status 为 pending 或不存在 analysis_status 的截图
        pending_screenshots = []
        for screenshot in all_screenshots:
            meta_data = screenshot.meta_data or {}
            analysis_status = meta_data.get('analysis_status')
            # 如果 analysis_status 不存在、为 None、为 'pending' 或 'queued'，则加入待处理列表
            if analysis_status is None or analysis_status in ('pending', 'queued'):
                pending_screenshots.append(screenshot)
                if len(pending_screenshots) >= batch_size:
                    break
        
        if not pending_screenshots:
            logger.info("No pending screenshots found for analysis")
            return {
                "message": "没有待分析的截图",
                "triggered_count": 0,
                "batch_size": batch_size
            }
        
        # 分批触发分析任务
        triggered_count = 0
        from app.utils.path_utils import resolve_screenshot_path_safe
        for screenshot in pending_screenshots:
            try:
                # 检查本地文件是否存在
                local_path = resolve_screenshot_path_safe(screenshot.file_path)
                if not local_path or not local_path.exists():
                    logger.warning(f"Local file not found for screenshot {screenshot.id}: {local_path}")
                    # 更新状态为失败
                    enriched_meta = screenshot.meta_data or {}
                    enriched_meta.update({
                        "analysis_status": "failed",
                        "analysis_error": "Local file not found",
                        "analysis_triggered_at": datetime.utcnow().isoformat()
                    })
                    screenshot.meta_data = enriched_meta
                    continue
                
                # 触发 Celery 异步任务
                try:
                    celery_task_result = analyze_screenshot_task.apply_async(
                        kwargs={
                            "screenshot_id": screenshot.id,
                            "local_path": str(local_path),
                            "platform": screenshot.platform.value,
                            "project_id": screenshot.project_id,
                            "minio_path": screenshot.minio_path,
                            "page_title": screenshot.page_title,
                        },
                        queue="analysis",
                        priority=ANALYSIS_TASK_PRIORITY,
                    )
                    
                    # 更新元数据，标记分析任务已触发
                    enriched_meta = screenshot.meta_data or {}
                    enriched_meta.update({
                        "analysis_status": "processing",
                        "analysis_triggered_at": datetime.utcnow().isoformat(),
                        "celery_task_id": celery_task_result.id
                    })
                    screenshot.meta_data = enriched_meta
                    
                    triggered_count += 1
                    log_info_highlight(f"已触发截图分析任务 | Screenshot ID: {screenshot.id} | Celery Task ID: {celery_task_result.id} | 状态: 已提交到队列")
                    logger.info(f"Triggered analysis task for screenshot {screenshot.id}, Celery task ID: {celery_task_result.id}")
                except Exception as task_error:
                    log_error_highlight(f"触发截图分析任务失败 | Screenshot ID: {screenshot.id} | 错误: {str(task_error)}")
                    raise
                
            except Exception as e:
                logger.error(f"Failed to trigger analysis task for screenshot {screenshot.id}: {e}")
                # 更新状态为失败
                enriched_meta = screenshot.meta_data or {}
                enriched_meta.update({
                    "analysis_status": "failed",
                    "analysis_error": str(e),
                    "analysis_triggered_at": datetime.utcnow().isoformat()
                })
                screenshot.meta_data = enriched_meta
                continue
        
        # 提交数据库更改
        await db.commit()
        
        if triggered_count > 0:
            log_success(f"批量触发截图分析任务 | 已触发: {triggered_count} 张 | 批次大小: {batch_size} | 总待处理: {len(pending_screenshots)}")
        logger.info(f"Triggered batch analysis for {triggered_count} screenshots (batch_size: {batch_size})")
        return {
            "message": f"已触发 {triggered_count} 张截图的分析任务",
            "triggered_count": triggered_count,
            "batch_size": batch_size,
            "total_pending": len(pending_screenshots)
        }
        
    except Exception as e:
        logger.error(f"Error triggering batch analysis: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"触发批量分析失败: {str(e)}"
        )


@router.get("/{screenshot_id}/image")
async def get_screenshot_image(
    screenshot_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取截图图片（后端代理）"""
    # 创建一个简单的占位图片作为预览
    # 这是一个1x1像素的透明PNG图片的base64编码
    placeholder_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="

    import base64
    import io
    try:
        # 首先尝试从MinIO获取真实图片
        result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
        screenshot = result.scalar_one_or_none()

        if screenshot and screenshot.minio_path:
            try:
                # 导入MinIO客户端
                from app.utils.minio_client import MinIOClient
                minio_client = MinIOClient()

                object_name = extract_object_name(screenshot.minio_path)
                file_data = minio_client.download_file(object_name)
                logger.info(f"✅ Successfully retrieved screenshot {screenshot_id} from MinIO")
                return StreamingResponse(
                    io.BytesIO(file_data),
                    media_type="image/png",
                    headers={
                        "Content-Disposition": f'inline; filename="screenshot_{screenshot_id}.png"'
                    }
                )
            except Exception as e:
                logger.warning(f"❌ Failed to get screenshot from MinIO {screenshot_id}: {e}")

        # 如果MinIO失败，返回占位图片
        logger.warning(f"📷 Returning placeholder image for screenshot {screenshot_id}")
        placeholder_data = base64.b64decode(placeholder_png)
        return StreamingResponse(
            io.BytesIO(placeholder_data),
            media_type="image/png",
            headers={
                "Content-Disposition": f'inline; filename="placeholder_{screenshot_id}.png"',
                "X-Placeholder": "true"  # 标识这是占位图片
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_screenshot_image {screenshot_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to serve screenshot image"
        )


@router.get("/{screenshot_id}", response_model=ScreenshotResponse)
async def get_screenshot(
    screenshot_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取截图详情"""
    result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
    screenshot = result.scalar_one_or_none()
    
    if not screenshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot not found"
        )
    
    # 验证minio_path是否存在
    if not screenshot.minio_path:
        logger.error(f"Screenshot {screenshot_id} has no minio_path")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot file not found in storage"
        )
    
    response_data = create_screenshot_response(screenshot)
    
    # 如果预签名URL生成失败，提供更详细的错误信息
    if not response_data["presigned_url"]:
        logger.error(f"Failed to generate presigned URL for screenshot {screenshot_id}")
        # 不抛出异常，仍然返回数据，但presigned_url为None
    
    return response_data


@router.post("/upload", response_model=List[ScreenshotResponse], status_code=status.HTTP_201_CREATED)
async def upload_screenshots(
    project_id: int = Form(...),
    platform: PlatformEnum = Form(...),
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
):
    """
    上传多个截图文件
    
    支持批量上传，文件会存储到MinIO，元数据存储到数据库和Redis。
    所有文件I/O操作（本地保存、MinIO上传）采用异步多线程方式执行，不阻塞前端。
    分析任务通过Celery异步触发，在后台多线程并发处理，不阻塞接口响应。
    """
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="至少需要上传一个文件"
        )
    
    # 验证项目是否存在
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"项目不存在 (ID: {project_id})"
        )
    
    # 验证文件类型和大小
    allowed_extensions = [".png", ".jpg", ".jpeg", ".gif", ".bmp"]
    uploaded_screenshots = []
    
    for file in files:
        try:
            # 验证文件扩展名
            file_ext = "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""
            if file_ext not in allowed_extensions:
                logger.warning(f"Skipping file {file.filename}: invalid extension")
                continue
            
            # 读取文件内容
            file_data = await file.read()
            
            # 验证文件大小
            if len(file_data) > settings.MAX_UPLOAD_SIZE:
                logger.warning(f"Skipping file {file.filename}: file too large")
                continue
            
            # 生成文件名和路径
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            platform_str = platform.lower() if platform else "unknown"
            filename = f"{platform_str}_{project_id}_{timestamp}{file_ext}"
            object_name = f"{platform_str}/{project_id}/{filename}"
            
            # 使用线程池执行文件I/O操作，避免阻塞事件循环
            import asyncio
            loop = asyncio.get_event_loop()
            
            # 并发执行本地保存和MinIO上传（异步多线程，不阻塞）
            local_path, minio_path = await asyncio.gather(
                loop.run_in_executor(
                    None,
                    ui_analysis_pipeline.save_to_local,
                    file_data,
                    platform_str,
                    project_id,
                    filename
                ),
                loop.run_in_executor(
                    None,
                    minio_client.upload_file,
                    file_data,
                    object_name,
                    file.content_type or "image/png"
                )
            )
            
            # 验证上传是否成功
            if not minio_path:
                logger.error(f"Failed to upload file to MinIO: {object_name}")
                continue
            
            # 创建数据库记录
            screenshot = Screenshot(
                project_id=project_id,
                task_id=None,  # 手动上传的截图没有关联任务
                file_path=str(local_path),
                minio_path=minio_path,
                file_name=file.filename,  # 添加文件名
                page_title=file.filename.rsplit(".", 1)[0],  # 使用文件名作为标题
                page_url=None,
                platform=platform,
                meta_data={
                    "upload_type": "manual",
                    # 当前上传接口不强制认证，无法获取用户ID
                    # 如果后续前后端统一接入鉴权，可在此补充 uploaded_by 信息
                    "uploaded_by": None,
                    "original_filename": file.filename,
                    "file_size": len(file_data),
                    "content_type": file.content_type,
                    "uploaded_at": datetime.utcnow().isoformat(),
                    "local_path": str(local_path)
                }
            )
            
            db.add(screenshot)
            await db.flush()  # 获取ID
            
            # 标记上传信息（分析任务会在所有文件上传完成后批量触发）
            enriched_meta = screenshot.meta_data or {}
            enriched_meta.update({
                "uploaded_at": datetime.utcnow().isoformat()
            })
            screenshot.meta_data = enriched_meta
            
            uploaded_screenshots.append(screenshot)
            logger.info(f"Successfully uploaded screenshot: {filename} with minio_path: {minio_path}")
            
        except Exception as e:
            logger.error(f"Error uploading file {file.filename}: {e}")
            continue
    
    # 提交数据库更改
    await db.commit()
    
    # 刷新对象以获取完整数据
    for screenshot in uploaded_screenshots:
        await db.refresh(screenshot)
    
    # 所有文件上传完成后，批量触发异步分析任务（使用多线程并发处理）
    if uploaded_screenshots:
        try:
            from app.tasks.screenshot_analysis import batch_analyze_screenshots_task
            
            # 收集所有上传成功的截图ID
            screenshot_ids = [screenshot.id for screenshot in uploaded_screenshots]
            
            # 更新元数据，标记为待分析状态
            for screenshot in uploaded_screenshots:
                enriched_meta = screenshot.meta_data or {}
                enriched_meta.update({
                    "analysis_status": "pending",
                    "uploaded_at": datetime.utcnow().isoformat()
                })
                screenshot.meta_data = enriched_meta
            
            # 提交状态更新
            await db.commit()
            
            # 触发批量分析任务（在后台异步多线程处理，不阻塞响应）
            # 分批处理，每批10张截图，每批内部使用4个并发线程
            try:
                batch_task_result = batch_analyze_screenshots_task.apply_async(
                    kwargs={
                        "screenshot_ids": screenshot_ids,
                        "max_workers": 4,  # 每批次默认4个并发线程
                        "batch_size": 10,  # 每批处理10张截图
                    },
                    queue="analysis",
                    priority=ANALYSIS_TASK_PRIORITY,
                )
                
                log_info_highlight(f"已触发批量分析任务 | 截图数量: {len(screenshot_ids)} | 截图IDs: {screenshot_ids} | Celery Task ID: {batch_task_result.id}")
                logger.info(
                    f"Triggered batch analysis task for {len(screenshot_ids)} screenshots "
                    f"(IDs: {screenshot_ids}), Celery task ID: {batch_task_result.id}"
                )
            except Exception as e:
                log_error_highlight(f"触发批量分析任务失败 | 截图数量: {len(screenshot_ids)} | 错误: {str(e)}")
                raise
            
        except Exception as e:
            logger.error(f"Failed to trigger batch analysis task: {e}")
            # 标记为失败，但不影响上传响应
            for screenshot in uploaded_screenshots:
                enriched_meta = screenshot.meta_data or {}
                enriched_meta.update({
                    "analysis_status": "failed",
                    "analysis_error": f"Failed to trigger batch analysis: {str(e)}",
                    "analysis_triggered_at": datetime.utcnow().isoformat()
                })
                screenshot.meta_data = enriched_meta
            try:
                await db.commit()
            except Exception as commit_error:
                logger.error(f"Failed to commit analysis status updates: {commit_error}")
    
    # 生成响应数据
    result = []
    for screenshot in uploaded_screenshots:
        response_data = create_screenshot_response(screenshot)
        result.append(response_data)
    
    logger.info(
        f"Successfully uploaded {len(result)} screenshots to MinIO and database. "
        f"Batch analysis task has been triggered in background."
    )
    return result


@router.put("/{screenshot_id}", response_model=ScreenshotResponse)
async def update_screenshot(
    screenshot_id: int,
    request: UpdateScreenshotRequest,
    db: AsyncSession = Depends(get_db)
):
    """更新截图元信息"""
    result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
    screenshot = result.scalar_one_or_none()
    
    if not screenshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot not found"
        )
    
    if request.page_title is not None:
        screenshot.page_title = request.page_title
    if request.page_url is not None:
        screenshot.page_url = request.page_url
    if request.meta_data is not None:
        screenshot.meta_data = request.meta_data
    
    await db.commit()
    await db.refresh(screenshot)
    
    response_data = create_screenshot_response(screenshot)
    return response_data


@router.delete("/{screenshot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_screenshot(
    screenshot_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除截图"""
    result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
    screenshot = result.scalar_one_or_none()
    
    if not screenshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot not found"
        )
    
    # 从MinIO删除文件
    if screenshot.minio_path:
        try:
            object_name = extract_object_name(screenshot.minio_path)
            if minio_client.file_exists(object_name):
                minio_client.delete_file(object_name)
                logger.info(f"Deleted file from MinIO: {object_name}")
            else:
                logger.warning(f"File not found in MinIO: {object_name}")
        except Exception as e:
            logger.error(f"Error deleting file from MinIO: {e}")
    
    # 从Redis删除
    try:
        redis_client = await redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
        redis_key = f"screenshot:{screenshot_id}"
        deleted_count = await redis_client.delete(redis_key)
        if deleted_count > 0:
            logger.info(f"Deleted screenshot {screenshot_id} from Redis")
        await redis_client.close()
    except Exception as e:
        logger.error(f"Error deleting from Redis: {e}")
    
    # 从Neo4j删除Screen节点
    try:
        await graph_store.delete_screen_node(str(screenshot_id))
    except Exception as e:
        logger.error(f"Error deleting screen node from Neo4j: {e}")
    
    # 从ChromaDB删除embedding
    try:
        await chromadb_vector_store.delete_embedding(screenshot_id)
    except Exception as e:
        logger.error(f"Error deleting embedding from ChromaDB: {e}")
    
    await db.delete(screenshot)
    await db.commit()

    logger.info(f"Successfully deleted screenshot {screenshot_id}")
    return None


class BatchDeleteRequest(BaseModel):
    """批量删除请求"""
    screenshot_ids: List[int]


@router.post("/batch-delete", status_code=status.HTTP_200_OK)
async def batch_delete_screenshots(
    request: BatchDeleteRequest,
    db: AsyncSession = Depends(get_db)
):
    """批量删除截图"""
    if not request.screenshot_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No screenshot IDs provided"
        )

    # 查询所有要删除的截图
    result = await db.execute(
        select(Screenshot).where(Screenshot.id.in_(request.screenshot_ids))
    )
    screenshots = result.scalars().all()

    deleted_count = 0
    failed_count = 0

    # 连接Redis
    redis_client = None
    try:
        redis_client = await redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")

    for screenshot in screenshots:
        try:
            # 从MinIO删除文件
            if screenshot.minio_path:
                try:
                    object_name = extract_object_name(screenshot.minio_path)
                    if minio_client.file_exists(object_name):
                        minio_client.delete_file(object_name)
                        logger.info(f"Deleted file from MinIO: {object_name}")
                except Exception as e:
                    logger.error(f"Failed to delete file from MinIO: {e}")

            # 从Redis删除
            if redis_client:
                try:
                    redis_key = f"screenshot:{screenshot.id}"
                    await redis_client.delete(redis_key)
                except Exception as e:
                    logger.error(f"Failed to delete from Redis: {e}")

            # 从Neo4j删除Screen节点
            try:
                await graph_store.delete_screen_node(str(screenshot.id))
            except Exception as e:
                logger.error(f"Failed to delete screen node from Neo4j: {e}")

            # 从ChromaDB删除embedding
            try:
                await chromadb_vector_store.delete_embedding(screenshot.id)
            except Exception as e:
                logger.error(f"Failed to delete embedding from ChromaDB: {e}")

            # 从数据库删除
            await db.delete(screenshot)
            deleted_count += 1
        except Exception as e:
            logger.error(f"Failed to delete screenshot {screenshot.id}: {e}")
            failed_count += 1

    # 关闭Redis连接
    if redis_client:
        try:
            await redis_client.close()
        except Exception as e:
            logger.error(f"Failed to close Redis connection: {e}")

    await db.commit()

    logger.info(f"Batch delete completed: {deleted_count} deleted, {failed_count} failed")

    return {
        "message": f"Successfully deleted {deleted_count} screenshots",
        "deleted_count": deleted_count,
        "failed_count": failed_count,
        "total_requested": len(request.screenshot_ids)
    }


@router.get("/{screenshot_id}/presigned-url")
async def get_screenshot_presigned_url(
    screenshot_id: int,
    expires_seconds: int = 3600,
    db: AsyncSession = Depends(get_db)
):
    """
    直接获取截图的预签名URL（用于调试）
    
    Args:
        screenshot_id: 截图ID
        expires_seconds: URL过期时间（秒）
    """
    result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
    screenshot = result.scalar_one_or_none()
    
    if not screenshot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot not found"
        )
    
    if not screenshot.minio_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot file not found in storage"
        )
    
    # 提取对象名用于调试
    try:
        object_name = extract_object_name(screenshot.minio_path)
        file_exists = minio_client.file_exists(object_name)
    except Exception as e:
        object_name = None
        file_exists = False
        logger.error(f"Error extracting object name: {e}")
    
    presigned_url = safe_get_presigned_url(screenshot.minio_path, expires_seconds)
    
    response_data = {
        "screenshot_id": screenshot_id,
        "minio_path": screenshot.minio_path,
        "object_name": object_name,
        "file_exists": file_exists,
        "presigned_url": presigned_url,
        "expires_in": expires_seconds
    }
    
    if not presigned_url:
        response_data["error"] = "Failed to generate presigned URL"
        logger.error(f"Failed to generate presigned URL for screenshot {screenshot_id}")
    
    return response_data


@router.get("/debug/minio-check")
async def debug_minio_check(
    screenshot_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    调试端点：检查MinIO连接和文件状态
    
    Args:
        screenshot_id: 可选的截图ID，如果提供则检查该截图
    """
    debug_info = {
        "minio_endpoint": settings.MINIO_ENDPOINT,
        "minio_bucket": settings.MINIO_BUCKET,
        "minio_public_endpoint": settings.MINIO_PUBLIC_ENDPOINT,
        "minio_secure": settings.MINIO_SECURE,
    }
    
    # 测试MinIO连接
    try:
        bucket_exists = minio_client.client.bucket_exists(settings.MINIO_BUCKET)
        debug_info["bucket_exists"] = bucket_exists
    except Exception as e:
        debug_info["bucket_exists"] = False
        debug_info["bucket_check_error"] = str(e)
    
    # 如果提供了screenshot_id，检查该截图
    if screenshot_id:
        result = await db.execute(select(Screenshot).where(Screenshot.id == screenshot_id))
        screenshot = result.scalar_one_or_none()
        
        if screenshot:
            debug_info["screenshot"] = {
                "id": screenshot.id,
                "minio_path": screenshot.minio_path,
            }
            
            if screenshot.minio_path:
                try:
                    object_name = extract_object_name(screenshot.minio_path)
                    debug_info["screenshot"]["extracted_object_name"] = object_name
                    file_exists = minio_client.file_exists(object_name)
                    debug_info["screenshot"]["file_exists"] = file_exists
                    
                    if file_exists:
                        try:
                            presigned_url = minio_client.get_presigned_url(
                                object_name, 
                                timedelta(seconds=3600)
                            )
                            debug_info["screenshot"]["presigned_url"] = presigned_url
                        except Exception as e:
                            debug_info["screenshot"]["presigned_url_error"] = str(e)
                except Exception as e:
                    debug_info["screenshot"]["error"] = str(e)
        else:
            debug_info["screenshot"] = {"error": "Screenshot not found"}
    
    return debug_info
