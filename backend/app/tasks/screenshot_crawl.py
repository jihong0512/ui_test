"""
截图爬取任务
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional, List
from loguru import logger

from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.test_task import TestTask, TaskStatus
from app.models.screenshot import Screenshot
from app.models.project import PlatformEnum
from app.services.web_automation import web_automation_service
from app.services.android_automation import android_automation_service
from sqlalchemy import select
from app.utils.minio_client import minio_client


@celery_app.task(bind=True, name="app.tasks.screenshot_crawl.execute_crawl_task")
def execute_crawl_task(self, task_id: int):
    """
    执行截图爬取任务
    
    Args:
        task_id: 任务ID
    """
    async def run_task():
        async with AsyncSessionLocal() as db:
            try:
                # 获取任务
                result = await db.execute(select(TestTask).where(TestTask.id == task_id))
                task = result.scalar_one_or_none()
                
                if not task:
                    logger.error(f"Task {task_id} not found")
                    return
                
                # 检查任务状态
                if task.status == TaskStatus.CANCELLED:
                    logger.info(f"Task {task_id} is cancelled, skipping")
                    return
                
                # 更新任务状态
                if task.status == TaskStatus.PENDING:
                    task.status = TaskStatus.RUNNING
                    task.started_at = datetime.utcnow()
                    await db.commit()
                
                # 获取爬取配置
                crawl_config = task.crawl_config or {}
                platform = task.platform
                
                # 恢复断点续传数据
                resume_data = task.resume_data or {}
                visited_urls = set(resume_data.get("visited_urls", []))
                completed_screenshots = resume_data.get("completed_screenshots", 0)
                
                # 根据平台执行爬取
                if platform == PlatformEnum.WEB:
                    screenshots = await crawl_web_task(
                        task, crawl_config, visited_urls, completed_screenshots, db
                    )
                elif platform == PlatformEnum.ANDROID:
                    screenshots = await crawl_android_task(
                        task, crawl_config, visited_urls, completed_screenshots, db
                    )
                else:
                    raise ValueError(f"Unsupported platform: {platform}")
                
                # 更新任务状态
                task.status = TaskStatus.COMPLETED
                task.progress = 100
                task.screenshot_count = len(screenshots)
                task.completed_at = datetime.utcnow()
                task.result = {
                    "screenshot_count": len(screenshots),
                    "screenshot_ids": [s.id for s in screenshots]
                }
                task.resume_data = None  # 清除断点续传数据
                
                await db.commit()
                logger.info(f"Crawl task {task_id} completed with {len(screenshots)} screenshots")
                
            except Exception as e:
                logger.error(f"Error in crawl task {task_id}: {e}")
                if task:
                    task.status = TaskStatus.FAILED
                    task.error_message = str(e)
                    task.completed_at = datetime.utcnow()
                    await db.commit()
    
    # 运行异步任务
    asyncio.run(run_task())


async def crawl_web_task(
    task: TestTask,
    crawl_config: Dict[str, Any],
    visited_urls: set,
    completed_screenshots: int,
    db
) -> List[Screenshot]:
    """
    执行Web爬取任务
    
    Args:
        task: 任务对象
        crawl_config: 爬取配置
        visited_urls: 已访问的URL集合
        completed_screenshots: 已完成的截图数量
        db: 数据库会话
        
    Returns:
        截图列表
    """
    screenshots = []
    url = crawl_config.get("url")
    username = crawl_config.get("username")
    password = crawl_config.get("password")
    project_id = task.project_id
    
    if not url:
        raise ValueError("URL is required for web crawl")
    
    try:
        # 调用Web自动化服务进行爬取
        screenshot_data_list = await web_automation_service.crawl_and_screenshot(
            url=url,
            username=username,
            password=password,
            project_id=project_id
        )
        
        # 保存截图到数据库
        for screenshot_data in screenshot_data_list:
            # 检查任务是否被取消
            await db.refresh(task)
            if task.status == TaskStatus.CANCELLED:
                logger.info(f"Task {task.id} cancelled, stopping crawl")
                break
            
            # 检查任务是否被暂停
            if task.status == TaskStatus.PAUSED:
                # 保存断点续传数据
                task.resume_data = {
                    "visited_urls": list(visited_urls),
                    "completed_screenshots": len(screenshots)
                }
                await db.commit()
                logger.info(f"Task {task.id} paused, saved resume data")
                break
            
            # 创建截图记录
            screenshot = Screenshot(
                project_id=project_id,
                task_id=task.id,
                file_path=screenshot_data.get("file_path", ""),
                minio_path=screenshot_data.get("minio_path", ""),
                page_title=screenshot_data.get("page_title"),
                page_url=screenshot_data.get("page_url"),
                platform=PlatformEnum.WEB,
                meta_data=screenshot_data.get("metadata", {})
            )
            
            db.add(screenshot)
            await db.flush()  # 获取ID
            
            screenshots.append(screenshot)
            
            # 更新任务进度
            task.screenshot_count = len(screenshots)
            if task.total_screenshots > 0:
                task.progress = int((len(screenshots) / task.total_screenshots) * 100)
            else:
                task.progress = min(99, len(screenshots) * 2)  # 估算进度
            
            await db.commit()
            
            # 记录已访问的URL
            if screenshot_data.get("page_url"):
                visited_urls.add(screenshot_data["page_url"])
        
        return screenshots
        
    except Exception as e:
        logger.error(f"Error in web crawl task: {e}")
        raise


async def crawl_android_task(
    task: TestTask,
    crawl_config: Dict[str, Any],
    visited_urls: set,
    completed_screenshots: int,
    db
) -> List[Screenshot]:
    """
    执行Android爬取任务
    
    Args:
        task: 任务对象
        crawl_config: 爬取配置
        visited_urls: 已访问的URL集合（Android中可能是Activity名称）
        completed_screenshots: 已完成的截图数量
        db: 数据库会话
        
    Returns:
        截图列表
    """
    screenshots = []
    package = crawl_config.get("package")
    activity = crawl_config.get("activity")
    username = crawl_config.get("username")
    password = crawl_config.get("password")
    project_id = task.project_id
    
    if not package or not activity:
        raise ValueError("Package and activity are required for Android crawl")
    
    try:
        # 调用Android自动化服务进行爬取
        screenshot_data_list = android_automation_service.crawl_and_screenshot(
            package=package,
            activity=activity,
            username=username,
            password=password,
            project_id=project_id
        )
        
        # 保存截图到数据库
        for screenshot_data in screenshot_data_list:
            # 检查任务是否被取消
            await db.refresh(task)
            if task.status == TaskStatus.CANCELLED:
                logger.info(f"Task {task.id} cancelled, stopping crawl")
                break
            
            # 检查任务是否被暂停
            if task.status == TaskStatus.PAUSED:
                # 保存断点续传数据
                task.resume_data = {
                    "visited_urls": list(visited_urls),
                    "completed_screenshots": len(screenshots)
                }
                await db.commit()
                logger.info(f"Task {task.id} paused, saved resume data")
                break
            
            # 创建截图记录
            screenshot = Screenshot(
                project_id=project_id,
                task_id=task.id,
                file_path=screenshot_data.get("file_path", ""),
                minio_path=screenshot_data.get("minio_path", ""),
                page_title=screenshot_data.get("page_title") or screenshot_data.get("screen_name"),
                page_url=screenshot_data.get("page_url") or screenshot_data.get("activity_name"),
                platform=PlatformEnum.ANDROID,
                meta_data=screenshot_data.get("metadata", {})
            )
            
            db.add(screenshot)
            await db.flush()  # 获取ID
            
            screenshots.append(screenshot)
            
            # 更新任务进度
            task.screenshot_count = len(screenshots)
            if task.total_screenshots > 0:
                task.progress = int((len(screenshots) / task.total_screenshots) * 100)
            else:
                task.progress = min(99, len(screenshots) * 2)  # 估算进度
            
            await db.commit()
            
            # 记录已访问的Activity
            if screenshot_data.get("activity_name"):
                visited_urls.add(screenshot_data["activity_name"])
        
        return screenshots
        
    except Exception as e:
        logger.error(f"Error in Android crawl task: {e}")
        raise

