"""
定时任务
"""
import asyncio
from datetime import datetime, timedelta
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.tasks.celery_app import celery_app
from app.core.config import settings
from app.models.test_task import TestTask, ExecutionType, TaskStatus
from app.models.script_generation_task import ScriptGenerationTask, ScriptGenerationStatus
from app.tasks.test_execution import execute_test_task


def check_if_task_stuck(current_time, started_at, updated_at, progress, task_type):
    """
    检查任务是否卡住

    Args:
        current_time: 当前时间
        started_at: 任务开始时间
        updated_at: 任务最后更新时间
        progress: 任务进度（百分比）
        task_type: 任务类型

    Returns:
        tuple: (is_stuck: bool, stuck_reason: str)
    """
    is_stuck = False
    stuck_reason = None

    # 检查运行时间
    if started_at:
        running_time = current_time - started_at

        # 根据任务类型设置不同的超时阈值
        if task_type == "ScriptGenerationTask":
            # 脚本生成任务超时设置：20分钟进度为0，30分钟超时
            if running_time > timedelta(minutes=20) and (progress is None or progress <= 0):
                is_stuck = True
                stuck_reason = f"Script generation running for {running_time.total_seconds() / 60:.1f} minutes with 0% progress"
            # 如果运行超过30分钟，认为卡住
            elif running_time > timedelta(minutes=30):
                is_stuck = True
                stuck_reason = f"Script generation running for {running_time.total_seconds() / 60:.1f} minutes (timeout)"
        else:  # TestTask
            # 测试执行任务超时设置：1小时进度为0，2小时超时
            if running_time > timedelta(hours=1) and (progress is None or progress <= 0):
                is_stuck = True
                stuck_reason = f"Test execution running for {running_time.total_seconds() / 3600:.1f} hours with 0% progress"
            # 如果运行超过2小时，认为卡住
            elif running_time > timedelta(hours=2):
                is_stuck = True
                stuck_reason = f"Test execution running for {running_time.total_seconds() / 3600:.1f} hours (timeout)"
    else:
        # 如果没有started_at但状态是RUNNING，可能是异常情况
        is_stuck = True
        stuck_reason = "No started_at timestamp but status is running"

    # 检查最后更新时间（如果还没有通过运行时间判断为卡住）
    if not is_stuck and updated_at:
        last_update = current_time - updated_at

        if task_type == "ScriptGenerationTask":
            # 脚本生成任务15分钟没有更新认为可能卡住
            if last_update > timedelta(minutes=15):
                is_stuck = True
                stuck_reason = f"Script generation not updated for {last_update.total_seconds() / 60:.1f} minutes"
        else:  # TestTask
            # 测试执行任务30分钟没有更新认为可能卡住
            if last_update > timedelta(minutes=30):
                is_stuck = True
                stuck_reason = f"Test execution not updated for {last_update.total_seconds() / 60:.1f} minutes"

    return is_stuck, stuck_reason


@celery_app.task(name="app.tasks.scheduled_tasks.check_scheduled_tasks")
def check_scheduled_tasks():
    """
    检查并执行定时任务
    """
    async def check_tasks(task_engine):
        # 创建任务专用的会话工厂
        TaskAsyncSessionLocal = async_sessionmaker(
            task_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
        
        async with TaskAsyncSessionLocal() as db:
            try:
                # 查找需要执行的定时任务
                now = datetime.utcnow()
                
                result = await db.execute(
                    select(TestTask).where(
                        TestTask.execution_type == ExecutionType.SCHEDULED,
                        TestTask.status == TaskStatus.PENDING,
                        TestTask.scheduled_time <= now
                    )
                )
                
                tasks = result.scalars().all()
                
                logger.info(f"Found {len(tasks)} scheduled tasks to execute")
                
                # 触发任务执行
                for task in tasks:
                    logger.info(f"Triggering scheduled task: {task.id}")
                    from app.tasks.celery_app import EXECUTION_TASK_PRIORITY

                    execute_test_task.apply_async(
                        args=[task.id],
                        queue="execution",
                        priority=EXECUTION_TASK_PRIORITY,
                    )
                
            except Exception as e:
                logger.error(f"Error checking scheduled tasks: {e}")
                raise
    
    # 运行异步任务
    # 在 Celery worker 中，需要手动管理事件循环
    # 为每个任务创建独立的数据库引擎，避免全局引擎的事件循环冲突
    loop = None
    task_engine = None
    
    try:
        # 检查是否已有正在运行的事件循环
        try:
            asyncio.get_running_loop()
            logger.error("Event loop is already running in Celery worker, this should not happen")
            return
        except RuntimeError:
            # 没有正在运行的循环，这是正常情况
            pass
        
        # 清除任何已设置但未运行的事件循环
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass
        
        # 创建新的事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # 创建任务专用的数据库引擎，绑定到当前事件循环
        task_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=2,  # 定时任务使用较小的连接池
            max_overflow=5,
        )
        
        # 运行异步任务
        loop.run_until_complete(check_tasks(task_engine))
        
    except Exception as e:
        logger.error(f"Error running scheduled tasks check: {e}")
        raise
    finally:
        # 清理资源：先关闭数据库引擎，再关闭事件循环
        if task_engine is not None:
            try:
                # 如果循环还没有关闭，使用它来清理引擎
                if loop and not loop.is_closed():
                    loop.run_until_complete(task_engine.dispose())
                else:
                    # 如果循环已关闭，创建一个临时循环来清理
                    temp_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(temp_loop)
                    try:
                        temp_loop.run_until_complete(task_engine.dispose())
                    finally:
                        temp_loop.close()
                        asyncio.set_event_loop(None)
            except Exception as e:
                logger.debug(f"Error disposing task engine: {e}")
        
        # 清理事件循环
        if loop is not None:
            try:
                # 先取消所有未完成的任务
                try:
                    if not loop.is_closed():
                        pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                        for task in pending:
                            try:
                                task.cancel()
                            except Exception:
                                pass
                except (RuntimeError, AttributeError):
                    pass
                
                # 关闭事件循环
                if not loop.is_closed():
                    loop.close()
            except Exception as e:
                logger.debug(f"Error closing event loop: {e}")
        
        # 清除事件循环引用
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass


@celery_app.task(name="app.tasks.scheduled_tasks.check_stuck_tasks")
def check_stuck_tasks():
    """
    检查并恢复卡住的任务
    每10分钟检查一次运行中的任务，如果发现卡住的任务，自动取消或重试
    """
    async def check_tasks(task_engine):
        # 创建任务专用的会话工厂
        TaskAsyncSessionLocal = async_sessionmaker(
            task_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )

        async with TaskAsyncSessionLocal() as db:
            try:
                # 查找运行中的测试任务
                result = await db.execute(
                    select(TestTask).where(
                        TestTask.status == TaskStatus.RUNNING
                    )
                )

                test_tasks = result.scalars().all()

                # 查找运行中的脚本生成任务
                result = await db.execute(
                    select(ScriptGenerationTask).where(
                        ScriptGenerationTask.status == ScriptGenerationStatus.running
                    )
                )

                script_tasks = result.scalars().all()

                total_tasks = len(test_tasks) + len(script_tasks)
                logger.info(f"Checking {total_tasks} running tasks for stuck detection (TestTasks: {len(test_tasks)}, ScriptTasks: {len(script_tasks)})")

                # 检查测试任务
                for task in test_tasks:
                    is_stuck, stuck_reason = check_if_task_stuck(
                        current_time, task.started_at, task.updated_at,
                        task.progress if hasattr(task, 'progress') else None,
                        task_type="TestTask"
                    )

                    if is_stuck:
                        stuck_count += 1
                        logger.warning(f"Found stuck TestTask {task.id}: {stuck_reason}")

                        # 自动取消卡住的任务
                        task.status = TaskStatus.CANCELLED
                        task.completed_at = datetime.utcnow()
                        task.error_message = f"Task cancelled automatically due to being stuck: {stuck_reason}"
                        if task.execution_log:
                            task.execution_log += f"\n[{datetime.utcnow().isoformat()}] Task cancelled automatically: {stuck_reason}\n"
                        else:
                            task.execution_log = f"[{datetime.utcnow().isoformat()}] Task cancelled automatically: {stuck_reason}\n"

                        # 更新 Redis
                        from app.utils.redis_storage import store_test_task_to_redis
                        await store_test_task_to_redis(task)

                        logger.info(f"Cancelled stuck TestTask {task.id}")

                # 检查脚本生成任务
                for task in script_tasks:
                    is_stuck, stuck_reason = check_if_task_stuck(
                        current_time, task.started_at, task.updated_at,
                        task.progress_percentage if hasattr(task, 'progress_percentage') else None,
                        task_type="ScriptGenerationTask"
                    )

                    if is_stuck:
                        stuck_count += 1
                        logger.warning(f"Found stuck ScriptGenerationTask {task.id}: {stuck_reason}")

                        # 自动取消卡住的任务
                        task.status = ScriptGenerationStatus.cancelled
                        task.completed_at = datetime.utcnow()
                        task.error_message = f"Task cancelled automatically due to being stuck: {stuck_reason}"

                        # 更新 Redis
                        from app.utils.redis_storage import store_script_generation_task_to_redis
                        await store_script_generation_task_to_redis(task)

                        logger.info(f"Cancelled stuck ScriptGenerationTask {task.id}")
                
                if stuck_count > 0:
                    await db.commit()
                    logger.info(f"Auto-cancelled {stuck_count} stuck task(s)")
                else:
                    logger.info("No stuck tasks found")
                
            except Exception as e:
                logger.error(f"Error checking stuck tasks: {e}")
                raise
    
    # 运行异步任务
    loop = None
    task_engine = None
    
    try:
        # 检查是否已有正在运行的事件循环
        try:
            asyncio.get_running_loop()
            logger.error("Event loop is already running in Celery worker, this should not happen")
            return
        except RuntimeError:
            pass
        
        # 清除任何已设置但未运行的事件循环
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass
        
        # 创建新的事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # 创建任务专用的数据库引擎
        task_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=2,
            max_overflow=5,
        )
        
        # 运行异步任务
        loop.run_until_complete(check_tasks(task_engine))
        
    except Exception as e:
        logger.error(f"Error running stuck tasks check: {e}")
        raise
    finally:
        # 清理资源
        if task_engine is not None:
            try:
                if loop and not loop.is_closed():
                    loop.run_until_complete(task_engine.dispose())
                else:
                    temp_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(temp_loop)
                    try:
                        temp_loop.run_until_complete(task_engine.dispose())
                    finally:
                        temp_loop.close()
                        asyncio.set_event_loop(None)
            except Exception as e:
                logger.debug(f"Error disposing task engine: {e}")
        
        if loop is not None:
            try:
                if not loop.is_closed():
                    pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                    for task in pending:
                        try:
                            task.cancel()
                        except Exception:
                            pass
                if not loop.is_closed():
                    loop.close()
            except Exception as e:
                logger.debug(f"Error closing event loop: {e}")
        
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass
