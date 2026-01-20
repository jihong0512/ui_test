"""
数据库模型
"""
from app.models.user import User
from app.models.project import Project
from app.models.screenshot import Screenshot
from app.models.element import Element
from app.models.test_case import TestCase
from app.models.test_task import TestTask
from app.models.test_report import TestReport
from app.models.debug_record import DebugRecord

__all__ = [
    "User",
    "Project",
    "Screenshot",
    "Element",
    "TestCase",
    "TestTask",
    "TestReport",
    "DebugRecord",
]

