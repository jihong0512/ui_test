"""
数据同步管理器
解决Redis与MySQL数据一致性问题
"""
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.test_task import TestTask, TaskStatus
from app.models.test_case import TestCase
from app.models.test_report import TestReport
from app.utils.redis_storage import (
    store_test_task_to_redis,
    get_test_task_from_redis,
    store_test_case_to_redis,
    get_test_case_from_redis,
    store_test_report_to_redis,
    get_test_report_from_redis
)
from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service


class DataSyncManager:
    """数据同步管理器"""
    
    def __init__(self):
        self.sync_interval = 60  # 同步间隔（秒）
        self.last_sync_time: Dict[str, datetime] = {}
    
    async def sync_task_to_redis(self, task: TestTask, force: bool = False) -> bool:
        """
        同步任务到Redis
        
        Args:
            task: 测试任务
            force: 是否强制同步
            
        Returns:
            是否同步成功
        """
        try:
            # 记录同步时间
            sync_key = f"task_sync_time:{task.id}"
            await enhanced_ui_analysis_service.init_redis()
            
            if enhanced_ui_analysis_service.redis_client:
                last_sync = await enhanced_ui_analysis_service.redis_client.get(sync_key)
                if last_sync and not force:
                    last_sync_time = datetime.fromisoformat(last_sync.decode())
                    if (datetime.utcnow() - last_sync_time).total_seconds() < self.sync_interval:
                        return True  # 最近已同步，跳过
                
                # 执行同步
                result = await store_test_task_to_redis(task)
                if result:
                    await enhanced_ui_analysis_service.redis_client.setex(
                        sync_key,
                        30 * 24 * 3600,  # 30天
                        datetime.utcnow().isoformat()
                    )
                    logger.debug(f"Synced task {task.id} to Redis")
                return result
            return False
        except Exception as e:
            logger.error(f"Failed to sync task {task.id} to Redis: {e}")
            return False
    
    async def sync_task_from_redis(self, task_id: int, db: AsyncSession) -> Optional[TestTask]:
        """
        从Redis同步任务到数据库（如果Redis数据更新）
        
        Args:
            task_id: 任务ID
            db: 数据库会话
            
        Returns:
            更新后的任务对象
        """
        try:
            redis_data = await get_test_task_from_redis(task_id)
            if not redis_data:
                return None
            
            # 获取数据库中的任务
            result = await db.execute(select(TestTask).where(TestTask.id == task_id))
            task = result.scalar_one_or_none()
            if not task:
                return None
            
            # 比较更新时间
            redis_updated = datetime.fromisoformat(redis_data.get("updated_at", datetime.utcnow().isoformat()))
            if redis_updated > task.updated_at:
                # Redis数据更新，同步到数据库
                task.status = TaskStatus(redis_data["status"])
                task.progress = redis_data.get("progress", 0)
                task.result = redis_data.get("result")
                task.error_message = redis_data.get("error_message")
                task.sub_status = redis_data.get("sub_status")
                task.current_step = redis_data.get("current_step")
                task.updated_at = redis_updated
                
                await db.commit()
                await db.refresh(task)
                logger.info(f"Synced task {task_id} from Redis to DB")
                return task
            
            return task
        except Exception as e:
            logger.error(f"Failed to sync task {task_id} from Redis: {e}")
            return None
    
    async def verify_data_consistency(
        self, 
        entity_type: str, 
        entity_id: int, 
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        验证Redis和MySQL数据一致性
        
        Args:
            entity_type: 实体类型（test_task, test_case, test_report）
            entity_id: 实体ID
            db: 数据库会话
            
        Returns:
            一致性检查结果
        """
        result = {
            "consistent": True,
            "differences": [],
            "redis_data": None,
            "db_data": None
        }
        
        try:
            await enhanced_ui_analysis_service.init_redis()
            
            if entity_type == "test_task":
                redis_data = await get_test_task_from_redis(entity_id)
                db_result = await db.execute(
                    select(TestTask).where(TestTask.id == entity_id)
                )
                db_task = db_result.scalar_one_or_none()
                
                if not redis_data and not db_task:
                    return result
                
                if not redis_data or not db_task:
                    result["consistent"] = False
                    result["differences"].append("One side missing data")
                    return result
                
                # 比较关键字段
                key_fields = ["status", "progress", "result", "error_message"]
                for field in key_fields:
                    redis_value = redis_data.get(field)
                    db_value = getattr(db_task, field, None)
                    
                    if field == "status":
                        redis_value = redis_data.get("status")
                        db_value = db_task.status.value if hasattr(db_task.status, 'value') else str(db_task.status)
                    
                    if redis_value != db_value:
                        result["consistent"] = False
                        result["differences"].append({
                            "field": field,
                            "redis": redis_value,
                            "db": db_value
                        })
                
                result["redis_data"] = redis_data
                result["db_data"] = {
                    "id": db_task.id,
                    "status": db_task.status.value if hasattr(db_task.status, 'value') else str(db_task.status),
                    "progress": db_task.progress,
                    "result": db_task.result,
                    "error_message": db_task.error_message
                }
            
            return result
        except Exception as e:
            logger.error(f"Failed to verify consistency for {entity_type}:{entity_id}: {e}")
            result["consistent"] = False
            result["error"] = str(e)
            return result
    
    async def batch_sync_tasks(self, task_ids: List[int], db: AsyncSession) -> Dict[str, Any]:
        """
        批量同步任务
        
        Args:
            task_ids: 任务ID列表
            db: 数据库会话
            
        Returns:
            同步结果
        """
        results = {
            "total": len(task_ids),
            "success": 0,
            "failed": 0,
            "details": []
        }
        
        for task_id in task_ids:
            try:
                result = await db.execute(select(TestTask).where(TestTask.id == task_id))
                task = result.scalar_one_or_none()
                if task:
                    success = await self.sync_task_to_redis(task, force=True)
                    if success:
                        results["success"] += 1
                    else:
                        results["failed"] += 1
                        results["details"].append({"task_id": task_id, "error": "Sync failed"})
                else:
                    results["failed"] += 1
                    results["details"].append({"task_id": task_id, "error": "Task not found"})
            except Exception as e:
                results["failed"] += 1
                results["details"].append({"task_id": task_id, "error": str(e)})
        
        return results
    
    async def auto_sync_on_update(
        self,
        entity_type: str,
        entity_id: int,
        db: AsyncSession
    ) -> bool:
        """
        更新时自动同步
        
        Args:
            entity_type: 实体类型
            entity_id: 实体ID
            db: 数据库会话
            
        Returns:
            是否同步成功
        """
        try:
            if entity_type == "test_task":
                result = await db.execute(select(TestTask).where(TestTask.id == entity_id))
                task = result.scalar_one_or_none()
                if task:
                    return await self.sync_task_to_redis(task, force=True)
            elif entity_type == "test_case":
                result = await db.execute(select(TestCase).where(TestCase.id == entity_id))
                test_case = result.scalar_one_or_none()
                if test_case:
                    return await store_test_case_to_redis(test_case)
            elif entity_type == "test_report":
                result = await db.execute(select(TestReport).where(TestReport.id == entity_id))
                report = result.scalar_one_or_none()
                if report:
                    return await store_test_report_to_redis(report)
            return False
        except Exception as e:
            logger.error(f"Failed to auto sync {entity_type}:{entity_id}: {e}")
            return False


# 全局实例
data_sync_manager = DataSyncManager()

