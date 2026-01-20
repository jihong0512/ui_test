"""
API endpoints for screenshot analysis and test script generation
Integrates the complete flow from screenshot upload to test script generation
"""
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core.database import get_db
from app.models.project import Project
from app.models.screenshot import Screenshot
from app.models.test_script import TestScript
from app.tasks.screenshot_analysis import analyze_screenshot_task, batch_analyze_screenshots_task
from app.tasks.test_script_generation import generate_test_scripts_task, generate_comprehensive_test_suite_task
from app.services.screenshot_service import screenshot_service
from app.core.config import settings
from app.api.dependencies import get_current_user
from app.models.user import User

router = APIRouter()


@router.post("/upload-and-analyze", response_model=Dict[str, Any])
async def upload_and_analyze_screenshots(
    background_tasks: BackgroundTasks,
    project_id: int,
    platform: str = Form(...),
    screenshots: List[UploadFile] = File(...),
    page_title: Optional[str] = Form(None),
    auto_generate_scripts: bool = Form(True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    上传截图并自动分析，可选择是否自动生成测试脚本

    Args:
        background_tasks: FastAPI background tasks
        project_id: 项目ID
        platform: 平台类型 (web, android, ios)
        screenshots: 截图文件列表
        page_title: 页面标题
        auto_generate_scripts: 是否自动生成测试脚本
        db: 数据库会话
        current_user: 当前用户

    Returns:
        处理结果
    """
    try:
        # 验证项目
        result = await db.execute(
            "SELECT id FROM projects WHERE id = %s AND user_id = %s",
            (project_id, current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 上传截图
        uploaded_screenshots = []
        for i, screenshot_file in enumerate(screenshots):
            screenshot_title = page_title or f"Screenshot_{i+1}"

            # 保存截图文件
            screenshot_path = await screenshot_service.save_screenshot(
                file=screenshot_file,
                project_id=project_id,
                platform=platform,
                page_title=screenshot_title
            )

            uploaded_screenshots.append({
                "path": screenshot_path,
                "title": screenshot_title,
                "filename": screenshot_file.filename
            })

        # 提交批量分析任务
        screenshot_ids = [s["id"] for s in uploaded_screenshots]  # 需要从保存结果中获取ID

        batch_task = batch_analyze_screenshots_task.delay(
            screenshot_ids=screenshot_ids,
            max_workers=4
        )

        logger.info(f"Submitted batch analysis task {batch_task.id} for {len(uploaded_screenshots)} screenshots")

        # 如果启用自动生成脚本，在分析完成后生成脚本
        if auto_generate_scripts:
            # 这里可以使用Celery的链式任务或监听分析完成事件
            # 简化处理，直接在后台任务中添加脚本生成任务
            background_tasks.add_task(
                schedule_script_generation_after_analysis,
                project_id=project_id,
                platform=platform,
                screenshot_ids=screenshot_ids
            )

        return {
            "success": True,
            "project_id": project_id,
            "platform": platform,
            "uploaded_count": len(uploaded_screenshots),
            "screenshot_ids": screenshot_ids,
            "analysis_task_id": batch_task.id,
            "auto_generate_scripts": auto_generate_scripts,
            "screenshots": uploaded_screenshots
        }

    except Exception as e:
        logger.error(f"Error in upload_and_analyze_screenshots: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def schedule_script_generation_after_analysis(
    project_id: int,
    platform: str,
    screenshot_ids: List[int],
    max_wait_minutes: int = 10
):
    """
    等待分析完成后自动生成测试脚本

    Args:
        project_id: 项目ID
        platform: 平台类型
        screenshot_ids: 截图ID列表
        max_wait_minutes: 最大等待时间（分钟）
    """
    import asyncio
    from datetime import datetime, timedelta

    logger.info(f"Scheduling script generation after analysis for project {project_id}")

    # 等待分析任务完成
    start_time = datetime.utcnow()
    max_wait_time = timedelta(minutes=max_wait_minutes)

    async with AsyncSessionLocal() as db:
        while datetime.utcnow() - start_time < max_wait_time:
            # 检查所有截图是否分析完成
            result = await db.execute(
                """
                SELECT COUNT(*) as total,
                       SUM(CASE WHEN JSON_EXTRACT(meta_data, '$.analysis_status') = 'completed' THEN 1 ELSE 0 END) as completed
                FROM screenshots
                WHERE id IN %s AND project_id = %s
                """,
                (tuple(screenshot_ids), project_id)
            )
            stats = result.fetchone()

            total_count = stats.total if stats else 0
            completed_count = stats.completed if stats else 0

            if completed_count == total_count and total_count > 0:
                # 所有截图分析完成，生成脚本
                logger.info(f"All screenshots analyzed, generating script for project {project_id}")
                generate_test_scripts_task.delay(
                    project_id=project_id,
                    platform=platform,
                    screenshot_ids=screenshot_ids
                )
                return

            # 等待30秒后再检查
            await asyncio.sleep(30)

        logger.warning(f"Timeout waiting for analysis completion for project {project_id}")


@router.post("/generate-scripts", response_model=Dict[str, Any])
async def generate_test_scripts_from_analyzed_screenshots(
    project_id: int,
    platform: str,
    screenshot_ids: Optional[List[int]] = None,
    generation_config: Optional[Dict[str, Any]] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    从已分析的截图生成测试脚本

    Args:
        project_id: 项目ID
        platform: 平台类型
        screenshot_ids: 可选的截图ID列表
        generation_config: 生成配置
        db: 数据库会话
        current_user: 当前用户

    Returns:
        生成任务结果
    """
    try:
        # 验证项目
        result = await db.execute(
            "SELECT id FROM projects WHERE id = %s AND user_id = %s",
            (project_id, current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 提交脚本生成任务
        task = generate_test_scripts_task.delay(
            project_id=project_id,
            platform=platform,
            screenshot_ids=screenshot_ids,
            generation_config=generation_config
        )

        logger.info(f"Submitted script generation task {task.id} for project {project_id}")

        return {
            "success": True,
            "project_id": project_id,
            "platform": platform,
            "screenshot_ids": screenshot_ids,
            "task_id": task.id,
            "message": "Test script generation task submitted"
        }

    except Exception as e:
        logger.error(f"Error in generate_test_scripts_from_analyzed_screenshots: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-comprehensive-suite", response_model=Dict[str, Any])
async def generate_comprehensive_test_suite(
    project_id: int,
    screenshot_ids: Optional[List[int]] = None,
    generation_config: Optional[Dict[str, Any]] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    生成全面的测试套件（多平台）

    Args:
        project_id: 项目ID
        screenshot_ids: 可选的截图ID列表
        generation_config: 生成配置
        db: 数据库会话
        current_user: 当前用户

    Returns:
        生成任务结果
    """
    try:
        # 验证项目
        result = await db.execute(
            "SELECT id FROM projects WHERE id = %s AND user_id = %s",
            (project_id, current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 提交全面测试套件生成任务
        task = generate_comprehensive_test_suite_task.delay(
            project_id=project_id,
            screenshot_ids=screenshot_ids,
            generation_config=generation_config
        )

        logger.info(f"Submitted comprehensive test suite generation task {task.id} for project {project_id}")

        return {
            "success": True,
            "project_id": project_id,
            "screenshot_ids": screenshot_ids,
            "task_id": task.id,
            "message": "Comprehensive test suite generation task submitted"
        }

    except Exception as e:
        logger.error(f"Error in generate_comprehensive_test_suite: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/task-status/{task_id}", response_model=Dict[str, Any])
async def get_task_status(task_id: str):
    """
    获取Celery任务状态

    Args:
        task_id: 任务ID

    Returns:
        任务状态信息
    """
    try:
        from celery.result import AsyncResult
        from app.tasks.celery_app import celery_app

        task_result = AsyncResult(task_id, app=celery_app)

        response = {
            "task_id": task_id,
            "state": task_result.state,
            "ready": task_result.ready(),
            "successful": task_result.successful(),
            "failed": task_result.failed()
        }

        if task_result.ready():
            if task_result.successful():
                response["result"] = task_result.result
            else:
                response["error"] = str(task_result.info)
        else:
            response["info"] = str(task_result.info)

        return response

    except Exception as e:
        logger.error(f"Error getting task status for {task_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/project/{project_id}/analysis-status", response_model=Dict[str, Any])
async def get_project_analysis_status(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取项目的截图分析状态

    Args:
        project_id: 项目ID
        db: 数据库会话
        current_user: 当前用户

    Returns:
        分析状态信息
    """
    try:
        # 验证项目
        result = await db.execute(
            "SELECT id FROM projects WHERE id = %s AND user_id = %s",
            (project_id, current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 获取分析统计
        result = await db.execute(
            """
            SELECT
                COUNT(*) as total_screenshots,
                SUM(CASE WHEN JSON_EXTRACT(meta_data, '$.analysis_status') = 'completed' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN JSON_EXTRACT(meta_data, '$.analysis_status') = 'processing' THEN 1 ELSE 0 END) as processing,
                SUM(CASE WHEN JSON_EXTRACT(meta_data, '$.analysis_status') = 'failed' THEN 1 ELSE 0 END) as failed,
                SUM(CASE WHEN JSON_EXTRACT(meta_data, '$.is_duplicate') = true THEN 1 ELSE 0 END) as duplicates
            FROM screenshots
            WHERE project_id = %s
            """,
            (project_id,)
        )
        stats = result.fetchone()

        # 获取已生成的脚本数量
        result = await db.execute(
            "SELECT COUNT(*) as script_count FROM test_scripts WHERE project_id = %s",
            (project_id,)
        )
        script_stats = result.fetchone()

        analysis_status = {
            "project_id": project_id,
            "total_screenshots": stats.total_screenshots if stats else 0,
            "completed": stats.completed if stats else 0,
            "processing": stats.processing if stats else 0,
            "failed": stats.failed if stats else 0,
            "duplicates": stats.duplicates if stats else 0,
            "pending": (stats.total_screenshots - stats.completed - stats.processing - stats.failed) if stats else 0,
            "generated_scripts": script_stats.script_count if script_stats else 0,
            "completion_rate": (stats.completed / stats.total_screenshots * 100) if stats and stats.total_screenshots > 0 else 0
        }

        return {
            "success": True,
            "analysis_status": analysis_status
        }

    except Exception as e:
        logger.error(f"Error getting project analysis status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/project/{project_id}/generated-scripts", response_model=Dict[str, Any])
async def get_project_generated_scripts(
    project_id: int,
    platform: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取项目已生成的测试脚本

    Args:
        project_id: 项目ID
        platform: 可选的平台过滤
        db: 数据库会话
        current_user: 当前用户

    Returns:
        生成的脚本列表
    """
    try:
        # 验证项目
        result = await db.execute(
            "SELECT id FROM projects WHERE id = %s AND user_id = %s",
            (project_id, current_user.id)
        )
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 构建查询
        query = "SELECT * FROM test_scripts WHERE project_id = %s"
        params = [project_id]

        if platform:
            query += " AND platform = %s"
            params.append(platform)

        query += " ORDER BY created_at DESC"

        result = await db.execute(query, params)
        scripts = result.fetchall()

        script_list = []
        for script in scripts:
            script_list.append({
                "id": script.id,
                "script_name": script.script_name,
                "platform": script.platform,
                "created_at": script.created_at.isoformat() if script.created_at else None,
                "generation_config": script.generation_config,
                "content_preview": script.script_content[:500] + "..." if len(script.script_content) > 500 else script.script_content
            })

        return {
            "success": True,
            "project_id": project_id,
            "platform": platform,
            "total_scripts": len(script_list),
            "scripts": script_list
        }

    except Exception as e:
        logger.error(f"Error getting project generated scripts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/script/{script_id}/content", response_model=Dict[str, Any])
async def get_script_content(
    script_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    获取测试脚本的完整内容

    Args:
        script_id: 脚本ID
        db: 数据库会话
        current_user: 当前用户

    Returns:
        脚本内容
    """
    try:
        # 获取脚本并验证权限
        result = await db.execute(
            """
            SELECT ts.*, p.user_id
            FROM test_scripts ts
            JOIN projects p ON ts.project_id = p.id
            WHERE ts.id = %s
            """,
            (script_id,)
        )
        script = result.fetchone()

        if not script:
            raise HTTPException(status_code=404, detail="Script not found")

        if script.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

        return {
            "success": True,
            "script": {
                "id": script.id,
                "script_name": script.script_name,
                "platform": script.platform,
                "project_id": script.project_id,
                "content": script.script_content,
                "generation_config": script.generation_config,
                "created_at": script.created_at.isoformat() if script.created_at else None
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting script content: {e}")
        raise HTTPException(status_code=500, detail=str(e))