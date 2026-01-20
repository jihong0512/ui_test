"""
元素识别结果模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, JSON
from app.core.database import Base


class Element(Base):
    """元素识别结果表"""
    __tablename__ = "elements"
    
    id = Column(Integer, primary_key=True, index=True)
    screenshot_id = Column(Integer, ForeignKey("screenshots.id", ondelete="CASCADE"), nullable=False, index=True)
    element_type = Column(String(50))
    element_text = Column(Text)
    element_position = Column(JSON)
    element_attributes = Column(JSON)
    confidence = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

