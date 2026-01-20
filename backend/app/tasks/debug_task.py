"""
调试任务
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
from loguru import logger
from celery import Task
from celery.exceptions import Retry

from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.debug_record import DebugRecord, DebugStatus
from app.services.script_debugger import script_debugger
from sqlalchemy import select


class DebugTask(Task):
    """可暂停的调试任务"""
    
    def on_success(self, retval, task_id, args, kwargs):
        """任务成功回调"""
        logger.info(f"Debug task {task_id} completed successfully")
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """任务失败回调"""
        logger.error(f"Debug task {task_id} failed: {exc}")


@celery_app.task(
    bind=True,
    base=DebugTask,
    name="app.tasks.debug_task.execute_debug_task",
    max_retries=3
)
def execute_debug_task(
    self,
    debug_record_id: int,
    script_content: str,
    platform: str,
    collect_only: bool = True,
    timeout: int = 60,
    device_id: Optional[str] = None,
    device_type: Optional[str] = None
):
    """
    执行调试任务（Celery异步任务）
    
    Args:
        debug_record_id: 调试记录ID
        script_content: 脚本内容
        platform: 平台类型
        collect_only: 是否仅收集
        timeout: 超时时间（秒）
    """
    async def run_task():
        async with AsyncSessionLocal() as db:
            try:
                # 获取调试记录
                result = await db.execute(
                    select(DebugRecord).where(DebugRecord.id == debug_record_id)
                )
                debug_record = result.scalar_one_or_none()
                
                if not debug_record:
                    logger.error(f"Debug record {debug_record_id} not found")
                    return
                
                # 检查是否被取消
                if debug_record.status == DebugStatus.CANCELLED:
                    logger.info(f"Debug record {debug_record_id} was cancelled")
                    return
                
                # 检查是否被暂停
                if debug_record.status == DebugStatus.PAUSED:
                    logger.info(f"Debug record {debug_record_id} is paused, waiting...")
                    # 等待一段时间后重试
                    raise self.retry(countdown=5, exc=Exception("Task paused"))
                
                # 更新状态为运行中
                if debug_record.status == DebugStatus.PENDING:
                    debug_record.status = DebugStatus.RUNNING
                    debug_record.started_at = datetime.utcnow()
                    debug_record.progress = 10
                    await db.commit()
                
                # 如果指定了设备，再次校验设备（防止设备在任务执行前断开）
                if device_id and device_type:
                    from app.services.device_validator import device_validator
                    validation_result = await device_validator.validate_device(
                        device_id,
                        device_type,
                        platform
                    )
                    
                    if not validation_result.get("valid"):
                        debug_record.status = DebugStatus.FAILED
                        debug_record.error_message = f"Device validation failed: {validation_result.get('error')}"
                        debug_record.completed_at = datetime.utcnow()
                        await db.commit()
                        return
                
                # 更新进度
                debug_record.progress = 20
                await db.commit()
                
                # 执行调试
                start_time = datetime.utcnow()
                
                # 更新进度
                debug_record.progress = 40
                await db.commit()
                
                # 构建调试日志
                debug_log_lines = []
                debug_log_lines.append(f"[{datetime.utcnow().isoformat()}] Starting debug session...")
                debug_log_lines.append(f"Platform: {platform}")
                debug_log_lines.append(f"Collect only: {collect_only}")
                if device_id:
                    debug_log_lines.append(f"Device: {device_id} ({device_type})")
                
                debug_result = await script_debugger.run_debug_session(
                    script_content=script_content,
                    platform=platform,
                    collect_only=collect_only,
                    timeout=timeout,
                    device_id=device_id,
                    device_type=device_type
                )
                
                # 添加调试结果到日志
                debug_log_lines.append(f"[{datetime.utcnow().isoformat()}] Debug session completed")
                debug_log_lines.append(f"Success: {debug_result.get('success')}")
                if debug_result.get('stdout'):
                    debug_log_lines.append(f"\n--- STDOUT ---\n{debug_result.get('stdout')}")
                if debug_result.get('stderr'):
                    debug_log_lines.append(f"\n--- STDERR ---\n{debug_result.get('stderr')}")
                
                end_time = datetime.utcnow()
                execution_time = int((end_time - start_time).total_seconds())
                
                # 更新进度
                debug_record.progress = 80
                await db.commit()
                
                # 更新调试记录
                debug_record.status = DebugStatus.SUCCESS if debug_result.get('success') else DebugStatus.FAILED
                debug_record.exit_code = debug_result.get('exit_code')
                debug_record.stdout = debug_result.get('stdout')
                debug_record.stderr = debug_result.get('stderr')
                debug_record.debug_log = '\n'.join(debug_log_lines)
                debug_record.execution_time = execution_time
                debug_record.error_message = debug_result.get('error')
                debug_record.extra_metadata = {
                    'command': debug_result.get('command'),
                    'collect_only': collect_only,
                    'platform': platform,
                    'device_id': device_id,
                    'device_type': device_type
                }
                debug_record.completed_at = datetime.utcnow()
                debug_record.progress = 100
                
                await db.commit()
                
                logger.info(f"Debug record {debug_record_id} completed with status {debug_record.status}")
                
            except Exception as e:
                logger.error(f"Error executing debug {debug_record_id}: {e}")
                
                # 更新状态为失败
                try:
                    result = await db.execute(
                        select(DebugRecord).where(DebugRecord.id == debug_record_id)
                    )
                    debug_record = result.scalar_one_or_none()
                    
                    if debug_record:
                        debug_record.status = DebugStatus.FAILED
                        debug_record.error_message = str(e)
                        debug_record.completed_at = datetime.utcnow()
                        await db.commit()
                except Exception as commit_error:
                    logger.error(f"Error updating debug record status: {commit_error}")
                
                # 如果是暂停状态，不抛出异常，让任务等待
                if "paused" in str(e).lower():
                    raise self.retry(countdown=5, exc=e)
                
                raise
    
    # 运行异步任务
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_task())
    finally:
        loop.close()

