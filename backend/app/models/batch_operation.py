"""
批量操作模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, JSON, DateTime, ForeignKey, Enum
from app.core.database import Base
import enum


class OperationStatus(str, enum.Enum):
    """操作状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class BatchOperation(Base):
    """批量操作表"""
    __tablename__ = "batch_operations"
    
    id = Column(Integer, primary_key=True, index=True)
    operation_type = Column(String(50), nullable=False, comment="操作类型：delete, execute, update")
    entity_type = Column(String(50), nullable=False, comment="实体类型：test_case, test_task")
    total_count = Column(Integer, nullable=False, comment="总数")
    success_count = Column(Integer, default=0, comment="成功数")
    failed_count = Column(Integer, default=0, comment="失败数")
    status = Column(
        Enum(OperationStatus, values_callable=lambda x: [e.value for e in x]),
        default=OperationStatus.PENDING,
        index=True
    )
    result = Column(JSON, comment="操作结果详情")
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

