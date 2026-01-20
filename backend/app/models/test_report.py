"""
测试报告模型
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON
from app.core.database import Base


class TestReport(Base):
    """测试报告表"""
    __tablename__ = "test_reports"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("test_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type = Column(String(50), default="allure")
    report_path = Column(String(500))
    summary = Column(JSON)
    total_tests = Column(Integer, default=0)
    passed_tests = Column(Integer, default=0)
    failed_tests = Column(Integer, default=0)
    skipped_tests = Column(Integer, default=0)
    duration = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

