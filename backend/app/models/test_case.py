"""
测试用例模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum, JSON
from app.core.database import Base
from app.models.project import PlatformEnum
import enum


class TestCaseStatus(str, enum.Enum):
    """测试用例状态"""
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class TestCase(Base):
    """测试用例表"""
    __tablename__ = "test_cases"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    test_steps = Column(JSON, nullable=False, default=[])
    expected_result = Column(Text)
    priority = Column(String(20), default="medium")
    tags = Column(JSON, default=[])
    platform = Column(
        Enum(PlatformEnum, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True
    )
    test_type = Column(String(50))
    script_content = Column(Text)
    script_language = Column(String(20), default="python")
    status = Column(
        Enum(TestCaseStatus, values_callable=lambda x: [e.value for e in x]),
        default=TestCaseStatus.DRAFT,
        index=True
    )
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    script_generation_task_id = Column(Integer, ForeignKey("script_generation_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

