"""
测试任务模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum, JSON
from app.core.database import Base
from app.models.project import PlatformEnum
import enum


class ExecutionType(str, enum.Enum):
    """执行类型"""
    IMMEDIATE = "immediate"
    SCHEDULED = "scheduled"


class TaskStatus(str, enum.Enum):
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TestTask(Base):
    """测试任务表"""
    __tablename__ = "test_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    platform = Column(
        Enum(PlatformEnum, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True
    )
    test_case_ids = Column(JSON)
    execution_type = Column(
        Enum(ExecutionType, values_callable=lambda x: [e.value for e in x]),
        default=ExecutionType.IMMEDIATE,
        index=True
    )
    scheduled_time = Column(DateTime, nullable=True)
    # 设备选择相关字段
    device_id = Column(String(200), nullable=True)  # 设备ID（如Android设备ID、iOS UDID、浏览器名称）
    device_type = Column(String(50), nullable=True)  # 设备类型（android/ios/web）
    execution_log = Column(Text, nullable=True)  # 执行日志
    status = Column(
        Enum(TaskStatus, values_callable=lambda x: [e.value for e in x]),
        default=TaskStatus.PENDING,
        index=True
    )
    progress = Column(Integer, default=0)
    result = Column(JSON)
    error_message = Column(Text)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    # 截图爬取任务相关字段
    task_type = Column(String(50), default="test")  # "test" 或 "crawl"
    crawl_config = Column(JSON)  # 爬取配置信息
    screenshot_count = Column(Integer, default=0)  # 已完成的截图数量
    total_screenshots = Column(Integer, default=0)  # 预计总截图数量
    resume_data = Column(JSON)  # 断点续传数据
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

