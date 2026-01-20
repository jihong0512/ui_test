"""
测试报告API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional, Dict
from pathlib import Path
import io
from datetime import datetime

from app.core.database import get_db
from app.core.pagination import MAX_LIST_LIMIT
from app.models.user import User
from app.models.test_task import TestTask
from app.models.test_report import TestReport
from app.utils.minio_client import minio_client
from app.utils.redis_storage import get_static_summary, enqueue_store_static_summary
from loguru import logger

BACKEND_ROOT = Path(__file__).resolve().parents[3]
router = APIRouter()


@router.get("/task/{task_id}")
async def get_task_report(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取测试任务的报告"""
    # 验证任务存在
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 获取报告 - 先从数据库查询获取最新的报告ID
    result = await db.execute(
        select(TestReport).where(TestReport.task_id == task_id)
        .order_by(TestReport.created_at.desc())
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test report not found"
        )
    
    # 优先从 Redis 获取报告数据
    from app.utils.redis_storage import get_test_report_from_redis, store_test_report_to_redis
    redis_data = await get_test_report_from_redis(report.id)
    
    if redis_data:
        # 使用 Redis 数据，但确保 task_id 正确
        return {
            "id": redis_data["id"],
            "task_id": redis_data["task_id"],
            "report_type": redis_data["report_type"],
            "report_path": redis_data["report_path"],
            "summary": redis_data.get("summary"),
            "total_tests": redis_data.get("total_tests", 0),
            "passed_tests": redis_data.get("passed_tests", 0),
            "failed_tests": redis_data.get("failed_tests", 0),
            "skipped_tests": redis_data.get("skipped_tests", 0),
            "duration": redis_data.get("duration", 0),
            "created_at": datetime.fromisoformat(redis_data["created_at"]) if redis_data.get("created_at") else report.created_at
        }
    
    # Redis 中没有，使用数据库数据并存储到 Redis
    await store_test_report_to_redis(report)
    
    return {
        "id": report.id,
        "task_id": report.task_id,
        "report_type": report.report_type,
        "report_path": report.report_path,
        "summary": report.summary,
        "total_tests": report.total_tests,
        "passed_tests": report.passed_tests,
        "failed_tests": report.failed_tests,
        "skipped_tests": report.skipped_tests,
        "duration": report.duration,
        "created_at": report.created_at
    }


@router.get("/task/{task_id}/view")
async def view_task_report(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """查看测试报告（HTML）"""
    # 验证任务存在
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 获取报告
    result = await db.execute(
        select(TestReport).where(TestReport.task_id == task_id)
        .order_by(TestReport.created_at.desc())
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test report not found"
        )
    
    # 如果报告类型是custom_html，从MinIO读取
    if report.report_type == "custom_html" and report.report_path:
        try:
            # report_path是MinIO对象路径（如：reports/task_1_xxx/index.html）
            html_content = minio_client.download_file(report.report_path)
            return HTMLResponse(content=html_content.decode('utf-8'))
        except Exception as e:
            logger.error(f"Error reading report from MinIO: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to read report from MinIO: {str(e)}"
            )
    
    # 检查报告文件是否存在（本地文件）
    report_path = Path(report.report_path)
    if not report_path.is_absolute():
        report_path = BACKEND_ROOT / report_path
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report file not found"
        )
    
    # 如果是HTML文件，直接返回
    if report_path.suffix == ".html":
        return FileResponse(
            report_path,
            media_type="text/html",
            filename=report_path.name
        )
    
    # 否则返回JSON格式的报告信息
    return {
        "report_type": report.report_type,
        "report_path": report.report_path,
        "summary": report.summary,
        "total_tests": report.total_tests,
        "passed_tests": report.passed_tests,
        "failed_tests": report.failed_tests,
        "skipped_tests": report.skipped_tests,
        "duration": report.duration
    }


@router.get("/task/{task_id}/download")
async def download_task_report(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """下载测试报告"""
    # 验证任务存在
    result = await db.execute(select(TestTask).where(TestTask.id == task_id))
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test task not found"
        )
    
    # 获取报告
    result = await db.execute(
        select(TestReport).where(TestReport.task_id == task_id)
        .order_by(TestReport.created_at.desc())
    )
    report = result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test report not found"
        )
    
    # 如果是存储在 MinIO 的自定义 HTML 报告，直接返回 MinIO 文件
    if report.report_type == "custom_html" and report.report_path:
        try:
            file_content = minio_client.download_file(report.report_path)
            file_buffer = io.BytesIO(file_content)
            return StreamingResponse(
                file_buffer,
                media_type="text/html",
                headers={
                    "Content-Disposition": f'attachment; filename="report_task_{task_id}.html"'
                }
            )
        except Exception as e:
            logger.error(f"Error downloading report from MinIO: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to download report from MinIO: {str(e)}"
            )

    # 检查报告文件是否存在（本地文件）
    report_path = Path(report.report_path)
    if not report_path.is_absolute():
        report_path = BACKEND_ROOT / report_path
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report file not found"
        )
    
    # 如果是目录（如Allure报告），返回index.html
    if report_path.is_dir():
        index_file = report_path / "index.html"
        if index_file.exists():
            return FileResponse(
                index_file,
                media_type="text/html",
                filename=f"report_task_{task_id}.html"
            )
    
    # 返回文件
    return FileResponse(
        report_path,
        filename=report_path.name
    )


@router.get("/", response_model=List[dict])
async def list_test_reports(
    task_id: Optional[int] = Query(None, description="任务ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    summary_only: bool = Query(
        False,
        description="仅返回摘要信息（计数、通过/失败统计），减少大列表传输"
    ),
    db: AsyncSession = Depends(get_db)
):
    """获取测试报告列表 - 优先从 Redis 获取"""
    query = select(TestReport)
    
    if task_id:
        query = query.where(TestReport.task_id == task_id)
    
    query = query.order_by(TestReport.created_at.desc()).offset(skip).limit(limit)

    summary_cache_key = f"{task_id if task_id is not None else 'all'}"
    cached_summary = await get_static_summary("test_report_list", summary_cache_key) if summary_only else None
    if summary_only and cached_summary:
        return cached_summary

    summary_query = select(
        func.count().label("total"),
        func.sum(TestReport.passed_tests).label("passed_tests"),
        func.sum(TestReport.failed_tests).label("failed_tests"),
        func.max(TestReport.created_at).label("latest_created_at"),
    )
    if task_id:
        summary_query = summary_query.where(TestReport.task_id == task_id)
    summary_row = (await db.execute(summary_query)).one()
    summary_payload = {
        "scope": summary_cache_key,
        "total": summary_row.total or 0,
        "passed_tests": summary_row.passed_tests or 0,
        "failed_tests": summary_row.failed_tests or 0,
        "latest_created_at": summary_row.latest_created_at.isoformat() if summary_row.latest_created_at else None,
    }

    if summary_only:
        await enqueue_store_static_summary("test_report_list", summary_cache_key, summary_payload)
        return summary_payload
    
    result = await db.execute(query)
    reports = result.scalars().all()
    
    # 预先获取关联的测试任务信息，用于补充平台、设备类型等字段
    task_map: Dict[int, TestTask] = {}
    task_ids = {report.task_id for report in reports}
    if task_ids:
        task_result = await db.execute(select(TestTask).where(TestTask.id.in_(task_ids)))
        task_map = {task.id: task for task in task_result.scalars().all()}
    
    # 尝试从 Redis 获取更新的数据，如果 Redis 中有则使用 Redis 数据
    from app.utils.redis_storage import get_test_report_from_redis, store_test_report_to_redis
    
    def serialize_report(report_obj: TestReport, redis_payload: Optional[dict], task: Optional[TestTask]) -> dict:
        data = {
            "id": report_obj.id,
            "task_id": report_obj.task_id,
            "report_type": report_obj.report_type,
            "report_path": report_obj.report_path,
            "summary": report_obj.summary,
            "total_tests": report_obj.total_tests,
            "passed_tests": report_obj.passed_tests,
            "failed_tests": report_obj.failed_tests,
            "skipped_tests": report_obj.skipped_tests,
            "duration": report_obj.duration,
            "created_at": report_obj.created_at,
            "task_name": None,
            "project_id": None,
            "platform": None,
            "device_type": None,
            "task_status": None,
            "execution_type": None
        }
        
        if redis_payload:
            data.update({
                "report_type": redis_payload.get("report_type", data["report_type"]),
                "report_path": redis_payload.get("report_path", data["report_path"]),
                "summary": redis_payload.get("summary", data["summary"]),
                "total_tests": redis_payload.get("total_tests", data["total_tests"]),
                "passed_tests": redis_payload.get("passed_tests", data["passed_tests"]),
                "failed_tests": redis_payload.get("failed_tests", data["failed_tests"]),
                "skipped_tests": redis_payload.get("skipped_tests", data["skipped_tests"]),
                "duration": redis_payload.get("duration", data["duration"]),
                "created_at": datetime.fromisoformat(redis_payload["created_at"]) if redis_payload.get("created_at") else data["created_at"]
            })
        
        if task:
            platform_value = getattr(task.platform, "value", task.platform) if task.platform else None
            platform_value = str(platform_value).lower() if platform_value else None
            data.update({
                "task_name": task.name,
                "project_id": task.project_id,
                "platform": platform_value,
                "device_type": task.device_type,
                "task_status": getattr(task.status, "value", task.status) if task.status else None,
                "execution_type": getattr(task.execution_type, "value", task.execution_type) if task.execution_type else None
            })
        
        return data
    
    optimized_reports = []
    for report in reports:
        redis_data = await get_test_report_from_redis(report.id)
        if not redis_data:
            # Redis 中没有，使用数据库数据并存储到 Redis
            await store_test_report_to_redis(report)
        optimized_reports.append(serialize_report(report, redis_data, task_map.get(report.task_id)))

    # 将统计摘要异步写入缓存（每小时刷新一次）
    try:
        await enqueue_store_static_summary("test_report_list", summary_cache_key, summary_payload)
    except Exception:
        pass
    
    return optimized_reports


@router.get("/task/{task_id}/analyze")
async def analyze_task_report(
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """分析测试任务的失败模式"""
    from app.services.test_result_analyzer import test_result_analyzer
    
    result = await test_result_analyzer.analyze_failure_patterns(task_id, db)
    return result


@router.get("/project/{project_id}/trends")
async def get_project_trends(
    project_id: int,
    days: int = Query(30, ge=1, le=365, description="分析天数"),
    db: AsyncSession = Depends(get_db)
):
    """获取项目的测试趋势"""
    from app.services.test_result_analyzer import test_result_analyzer
    
    result = await test_result_analyzer.analyze_trends(project_id, days, db)
    return result


@router.get("/compare")
async def compare_reports(
    report_id_1: int = Query(..., description="第一个报告ID"),
    report_id_2: int = Query(..., description="第二个报告ID"),
    db: AsyncSession = Depends(get_db)
):
    """对比两个测试报告"""
    from app.services.report_comparator import report_comparator
    
    result = await report_comparator.compare_reports(report_id_1, report_id_2, db)
    return result


@router.get("/project/{project_id}/history")
async def get_project_history(
    project_id: int,
    days: int = Query(30, ge=1, le=365, description="历史天数"),
    db: AsyncSession = Depends(get_db)
):
    """获取项目的历史趋势数据"""
    from app.services.report_comparator import report_comparator
    
    result = await report_comparator.get_historical_trends(project_id, days, db)
    return result
