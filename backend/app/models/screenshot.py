"""
截图模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, JSON
from app.core.database import Base
from app.models.project import PlatformEnum


class Screenshot(Base):
    """截图表"""
    __tablename__ = "screenshots"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("test_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    file_path = Column(String(500), nullable=False)
    minio_path = Column(String(500), nullable=False)
    file_name = Column(String(255), nullable=False, default="")
    file_hash = Column(String(32), nullable=True, index=True)  # MD5 hash for duplicate detection
    page_title = Column(String(200))
    page_url = Column(String(500))
    platform = Column(Enum(PlatformEnum, values_callable=lambda x: [e.value for e in x]), nullable=False, index=True)
    meta_data = Column(JSON)
    component_count = Column(Integer, default=0)  # Number of detected UI components
    created_at = Column(DateTime, default=datetime.utcnow)

