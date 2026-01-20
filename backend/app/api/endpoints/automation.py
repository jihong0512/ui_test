"""
自动化遍历API端点
支持Web、Android、iOS自动化遍历
"""
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.models.user import User
from app.models.test_task import TestTask, ExecutionType, TaskStatus
from app.models.test_case import TestCase, TestCaseStatus
from app.models.screenshot import Screenshot
from app.models.project import PlatformEnum, Project
from app.services.web_automation_service import web_automation_service
from app.services.android_automation_service import android_automation_service
from app.services.ios_automation_service import ios_automation_service
from app.utils.minio_client import minio_client
from loguru import logger

router = APIRouter()


class WebAutomationRequest(BaseModel):
    """Web自动化请求"""
    project_id: int
    url: str
    login_username: Optional[str] = None
    login_password: Optional[str] = None
    max_pages: int = Field(default=10, ge=1, le=50)
    create_test_case: bool = Field(default=True, description="是否创建测试用例")
    execution_type: ExecutionType = ExecutionType.IMMEDIATE


class AndroidAutomationRequest(BaseModel):
    """Android自动化请求"""
    project_id: int
    app_package: str
    main_activity: str
    device_id: Optional[str] = None
    max_screens: int = Field(default=10, ge=1, le=50)
    create_test_case: bool = Field(default=True, description="是否创建测试用例")
    execution_type: ExecutionType = ExecutionType.IMMEDIATE


class IOSAutomationRequest(BaseModel):
    """iOS自动化请求"""
    project_id: int
    bundle_id: str
    device_id: Optional[str] = None
    max_screens: int = Field(default=10, ge=1, le=50)
    create_test_case: bool = Field(default=True, description="是否创建测试用例")
    execution_type: ExecutionType = ExecutionType.IMMEDIATE


class IOSUploadScreenshotsRequest(BaseModel):
    """iOS上传截图请求"""
    project_id: int
    create_test_case: bool = Field(default=True, description="是否创建测试用例")


@router.post("/web/traverse")
async def web_automation_traverse(
    request: WebAutomationRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Web自动化遍历"""
    # 验证项目存在
    result = await db.execute(select(Project).where(Project.id == request.project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # 创建测试任务
    task = TestTask(
        name=f"Web自动化遍历 - {request.url}",
        project_id=request.project_id,
        platform=PlatformEnum.WEB,
        test_case_ids=[],
        execution_type=request.execution_type,
        status=TaskStatus.PENDING,
        created_by=None
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 后台执行遍历
    async def execute_traversal():
        async with db.begin():
            try:
                # 更新任务状态
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.utcnow()
                await db.commit()
                
                # 执行遍历
                result = await web_automation_service.traverse_and_test(
                    url=request.url,
                    login_username=request.login_username,
                    login_password=request.login_password,
                    max_pages=request.max_pages,
                    task_id=task.id,
                    project_id=request.project_id,
                    screenshot_callback=None
                )
                
                # 保存截图
                screenshot_ids = []
                for screenshot_data in result.get("screenshots", []):
                    screenshot = Screenshot(
                        project_id=request.project_id,
                        task_id=task.id,
                        file_path=screenshot_data["file_path"],
                        minio_path=screenshot_data["minio_path"],
                        page_title=screenshot_data["page_title"],
                        page_url=screenshot_data["page_url"],
                        platform=PlatformEnum.WEB,
                        meta_data={
                            "actions": result.get("actions", []),
                            "visited_urls": result.get("visited_urls", [])
                        }
                    )
                    db.add(screenshot)
                    await db.flush()
                    screenshot_ids.append(screenshot.id)
                
                # 创建测试用例（如果需要）
                if request.create_test_case and screenshot_ids:
                    test_case = TestCase(
                        project_id=request.project_id,
                        name=f"Web自动化测试 - {request.url}",
                        description=f"自动遍历生成的测试用例，访问了{len(result.get('visited_urls', []))}个页面",
                        platform=PlatformEnum.WEB,
                        test_type="auto_traverse",
                        status=TestCaseStatus.ACTIVE,
                        created_by=None
                    )
                    db.add(test_case)
                    await db.flush()
                    
                    # 更新任务关联测试用例
                    task.test_case_ids = [test_case.id]
                
                # 更新任务状态
                task.status = TaskStatus.COMPLETED
                task.progress = 100
                task.result = {
                    "visited_urls": result.get("visited_urls", []),
                    "screenshots_count": len(screenshot_ids),
                    "actions_count": result.get("actions_count", 0)
                }
                task.completed_at = datetime.utcnow()
                
                await db.commit()
            
            except Exception as e:
                logger.error(f"Error in web automation traversal: {e}")
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                task.completed_at = datetime.utcnow()
                await db.commit()
    
    if request.execution_type == ExecutionType.IMMEDIATE:
        background_tasks.add_task(execute_traversal)
    
    return {
        "success": True,
        "task_id": task.id,
        "message": "Web automation task created"
    }


@router.post("/android/traverse")
async def android_automation_traverse(
    request: AndroidAutomationRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Android自动化遍历"""
    # 验证项目存在
    result = await db.execute(select(Project).where(Project.id == request.project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # 创建测试任务
    task = TestTask(
        name=f"Android自动化遍历 - {request.app_package}",
        project_id=request.project_id,
        platform=PlatformEnum.ANDROID,
        test_case_ids=[],
        execution_type=request.execution_type,
        status=TaskStatus.PENDING,
        created_by=None
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 后台执行遍历
    async def execute_traversal():
        async with db.begin():
            try:
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.utcnow()
                await db.commit()
                
                result = await android_automation_service.traverse_and_test(
                    app_package=request.app_package,
                    main_activity=request.main_activity,
                    device_id=request.device_id,
                    max_screens=request.max_screens,
                    task_id=task.id,
                    project_id=request.project_id
                )
                
                # 保存截图
                screenshot_ids = []
                for screenshot_data in result.get("screenshots", []):
                    screenshot = Screenshot(
                        project_id=request.project_id,
                        task_id=task.id,
                        file_path=screenshot_data["file_path"],
                        minio_path=screenshot_data["minio_path"],
                        page_title=screenshot_data["page_title"],
                        page_url=screenshot_data["page_url"],
                        platform=PlatformEnum.ANDROID,
                        meta_data={
                            "actions": result.get("actions", []),
                            "visited_screens": result.get("visited_screens", [])
                        }
                    )
                    db.add(screenshot)
                    await db.flush()
                    screenshot_ids.append(screenshot.id)
                
                # 创建测试用例
                if request.create_test_case and screenshot_ids:
                    test_case = TestCase(
                        project_id=request.project_id,
                        name=f"Android自动化测试 - {request.app_package}",
                        description=f"自动遍历生成的测试用例，访问了{len(result.get('visited_screens', []))}个屏幕",
                        platform=PlatformEnum.ANDROID,
                        test_type="auto_traverse",
                        status=TestCaseStatus.ACTIVE,
                        created_by=None
                    )
                    db.add(test_case)
                    await db.flush()
                    task.test_case_ids = [test_case.id]
                
                task.status = TaskStatus.COMPLETED
                task.progress = 100
                task.result = {
                    "visited_screens": result.get("visited_screens", []),
                    "screenshots_count": len(screenshot_ids),
                    "actions_count": result.get("actions_count", 0)
                }
                task.completed_at = datetime.utcnow()
                await db.commit()
            
            except Exception as e:
                logger.error(f"Error in Android automation traversal: {e}")
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                task.completed_at = datetime.utcnow()
                await db.commit()
    
    if request.execution_type == ExecutionType.IMMEDIATE:
        background_tasks.add_task(execute_traversal)
    
    return {
        "success": True,
        "task_id": task.id,
        "message": "Android automation task created"
    }


@router.post("/ios/upload-screenshots")
async def ios_upload_screenshots(
    project_id: int,
    files: List[UploadFile] = File(...),
    create_test_case: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """iOS上传截图"""
    # 验证项目存在
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # 创建测试任务
    task = TestTask(
        name=f"iOS截图上传 - {len(files)}张",
        project_id=project_id,
        platform=PlatformEnum.IOS,
        test_case_ids=[],
        execution_type=ExecutionType.IMMEDIATE,
        status=TaskStatus.PENDING,
        created_by=None
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 处理上传的截图
    screenshot_files = []
    filenames = []
    for file in files:
        content = await file.read()
        screenshot_files.append(content)
        filenames.append(file.filename or "screenshot.png")
    
    # 处理截图
    result = await ios_automation_service.process_uploaded_screenshots(
        screenshot_files=screenshot_files,
        filenames=filenames,
        task_id=task.id,
        project_id=project_id
    )
    
    # 保存截图到数据库
    screenshot_ids = []
    for screenshot_data in result.get("screenshots", []):
        screenshot = Screenshot(
            project_id=project_id,
            task_id=task.id,
            file_path=screenshot_data["file_path"],
            minio_path=screenshot_data["minio_path"],
            page_title=screenshot_data["page_title"],
            page_url=screenshot_data["page_url"],
            platform=PlatformEnum.IOS,
            meta_data={}
        )
        db.add(screenshot)
        await db.flush()
        screenshot_ids.append(screenshot.id)
    
    # 创建测试用例
    if create_test_case and screenshot_ids:
        test_case = TestCase(
            project_id=project_id,
            name=f"iOS测试用例 - {len(screenshot_ids)}张截图",
            description=f"手动上传的iOS截图，共{len(screenshot_ids)}张",
            platform=PlatformEnum.IOS,
            test_type="manual_upload",
            status=TestCaseStatus.ACTIVE,
            created_by=None
        )
        db.add(test_case)
        await db.flush()
        task.test_case_ids = [test_case.id]
    
    # 更新任务状态
    task.status = TaskStatus.COMPLETED
    task.progress = 100
    task.result = {
        "screenshots_count": len(screenshot_ids)
    }
    task.completed_at = datetime.utcnow()
    await db.commit()
    
    return {
        "success": True,
        "task_id": task.id,
        "screenshots_count": len(screenshot_ids),
        "message": "iOS screenshots uploaded successfully"
    }


@router.post("/ios/traverse")
async def ios_automation_traverse(
    request: IOSAutomationRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """iOS自动化遍历"""
    # 验证项目存在
    result = await db.execute(select(Project).where(Project.id == request.project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # 创建测试任务
    task = TestTask(
        name=f"iOS自动化遍历 - {request.bundle_id}",
        project_id=request.project_id,
        platform=PlatformEnum.IOS,
        test_case_ids=[],
        execution_type=request.execution_type,
        status=TaskStatus.PENDING,
        created_by=None
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 后台执行遍历
    async def execute_traversal():
        async with db.begin():
            try:
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.utcnow()
                await db.commit()
                
                result = await ios_automation_service.traverse_and_test(
                    bundle_id=request.bundle_id,
                    device_id=request.device_id,
                    max_screens=request.max_screens,
                    task_id=task.id,
                    project_id=request.project_id
                )
                
                # 保存截图
                screenshot_ids = []
                for screenshot_data in result.get("screenshots", []):
                    screenshot = Screenshot(
                        project_id=request.project_id,
                        task_id=task.id,
                        file_path=screenshot_data["file_path"],
                        minio_path=screenshot_data["minio_path"],
                        page_title=screenshot_data["page_title"],
                        page_url=screenshot_data["page_url"],
                        platform=PlatformEnum.IOS,
                        meta_data={
                            "actions": result.get("actions", []),
                            "visited_screens": result.get("visited_screens", [])
                        }
                    )
                    db.add(screenshot)
                    await db.flush()
                    screenshot_ids.append(screenshot.id)
                
                # 创建测试用例
                if request.create_test_case and screenshot_ids:
                    test_case = TestCase(
                        project_id=request.project_id,
                        name=f"iOS自动化测试 - {request.bundle_id}",
                        description=f"自动遍历生成的测试用例，访问了{len(result.get('visited_screens', []))}个屏幕",
                        platform=PlatformEnum.IOS,
                        test_type="auto_traverse",
                        status=TestCaseStatus.ACTIVE,
                        created_by=None
                    )
                    db.add(test_case)
                    await db.flush()
                    task.test_case_ids = [test_case.id]
                
                task.status = TaskStatus.COMPLETED
                task.progress = 100
                task.result = {
                    "visited_screens": result.get("visited_screens", []),
                    "screenshots_count": len(screenshot_ids),
                    "actions_count": result.get("actions_count", 0)
                }
                task.completed_at = datetime.utcnow()
                await db.commit()
            
            except Exception as e:
                logger.error(f"Error in iOS automation traversal: {e}")
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                task.completed_at = datetime.utcnow()
                await db.commit()
    
    if request.execution_type == ExecutionType.IMMEDIATE:
        background_tasks.add_task(execute_traversal)
    
    return {
        "success": True,
        "task_id": task.id,
        "message": "iOS automation task created"
    }













