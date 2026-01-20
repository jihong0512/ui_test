"""
项目模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum, JSON
from app.core.database import Base
import enum


class PlatformEnum(str, enum.Enum):
    """平台枚举"""
    WEB = "web"
    ANDROID = "android"
    IOS = "ios"


class Project(Base):
    """项目表"""
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    platform = Column(Enum(PlatformEnum, values_callable=lambda x: [e.value for e in x]), nullable=False, index=True)
    config = Column(JSON)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

