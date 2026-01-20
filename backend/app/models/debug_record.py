"""
调试记录模型
"""
from datetime import datetime
import enum
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Enum,
    JSON,
)

from app.core.database import Base
from app.models.project import PlatformEnum


class DebugStatus(str, enum.Enum):
    """调试状态"""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DebugRecord(Base):
    """调试记录表"""

    __tablename__ = "debug_records"

    id = Column(Integer, primary_key=True, index=True)
    test_case_id = Column(
        Integer, ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_name = Column(String(200))
    original_script = Column(Text)
    modified_script = Column(Text)
    platform = Column(
        Enum(PlatformEnum, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True,
    )
    status = Column(
        Enum(DebugStatus, values_callable=lambda x: [e.value for e in x]),
        default=DebugStatus.PENDING,
        nullable=False,
        index=True,
    )
    exit_code = Column(Integer)
    stdout = Column(Text)
    stderr = Column(Text)
    debug_log = Column(Text)
    execution_time = Column(Integer)
    error_message = Column(Text)
    extra_metadata = Column(JSON)
    created_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    celery_task_id = Column(String(255))
    progress = Column(Integer, default=0)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)



