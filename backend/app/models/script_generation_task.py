"""
脚本生成任务模型
支持暂停、取消、停止、重新执行，实时进度更新
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Float, Enum as SQLEnum
from sqlalchemy.sql import func
from datetime import datetime
from typing import List, Optional
import enum

from app.core.database import Base


class ScriptGenerationStatus(str, enum.Enum):
    """脚本生成任务状态"""
    pending = "pending"  # 等待中
    running = "running"  # 运行中
    paused = "paused"  # 已暂停
    completed = "completed"  # 已完成
    failed = "failed"  # 失败
    cancelled = "cancelled"  # 已取消


class ScriptGenerationTask(Base):
    """脚本生成任务"""
    __tablename__ = "script_generation_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    task_name = Column(String(200), nullable=False)
    
    # 任务状态
    status = Column(SQLEnum(ScriptGenerationStatus),
                   default=ScriptGenerationStatus.pending, nullable=False)
    
    # 进度信息
    total_scenarios = Column(Integer, default=0)  # 总场景数
    completed_scenarios = Column(Integer, default=0)  # 已完成场景数
    current_scenario = Column(String(200))  # 当前正在生成的场景
    progress_percentage = Column(Float, default=0.0)  # 进度百分比
    
    # 场景信息
    scenarios = Column(JSON)  # 场景列表
    screenshot_ids = Column(JSON)  # 截图ID列表
    
    # 生成配置
    platform = Column(String(20), nullable=False)  # web, android, ios
    generation_config = Column(JSON)  # 生成配置（包括AI模型参数等）
    
    # 生成结果
    generated_test_case_ids = Column(JSON)  # 生成的测试用例ID列表
    generation_log = Column(Text)  # 生成日志
    error_message = Column(Text)  # 错误信息
    
    # Celery任务信息
    celery_task_id = Column(String(100), unique=True, index=True)  # Celery任务ID
    
    # 暂停/恢复信息
    pause_data = Column(JSON)  # 暂停时的状态数据，用于恢复
    pause_time = Column(DateTime)  # 暂停时间
    resume_time = Column(DateTime)  # 恢复时间
    
    # 时间戳
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime)  # 开始时间
    completed_at = Column(DateTime)  # 完成时间
    
    # 统计信息
    total_tokens_used = Column(Integer, default=0)  # 使用的token总数
    total_cost = Column(Float, default=0.0)  # 总成本
    
    def update_progress(self, completed: int, current_scenario: str = None):
        """更新进度"""
        self.completed_scenarios = completed
        if current_scenario:
            self.current_scenario = current_scenario
        if self.total_scenarios > 0:
            self.progress_percentage = (completed / self.total_scenarios) * 100
        self.updated_at = datetime.now()
    
    def mark_as_running(self):
        """标记为运行中"""
        self.status = ScriptGenerationStatus.running
        if not self.started_at:
            self.started_at = datetime.now()
        self.updated_at = datetime.now()
    
    def mark_as_paused(self, pause_data: dict = None):
        """标记为已暂停"""
        self.status = ScriptGenerationStatus.paused
        self.pause_time = datetime.now()
        if pause_data:
            self.pause_data = pause_data
        self.updated_at = datetime.now()
    
    def mark_as_resumed(self):
        """标记为已恢复"""
        self.status = ScriptGenerationStatus.running
        self.resume_time = datetime.now()
        self.updated_at = datetime.now()
    
    def mark_as_completed(self):
        """标记为已完成"""
        self.status = ScriptGenerationStatus.completed
        self.completed_at = datetime.now()
        self.progress_percentage = 100.0
        self.updated_at = datetime.now()
    
    def mark_as_failed(self, error_message: str):
        """标记为失败"""
        self.status = ScriptGenerationStatus.failed
        self.error_message = error_message
        self.completed_at = datetime.now()
        self.updated_at = datetime.now()
    
    def mark_as_cancelled(self):
        """标记为已取消"""
        self.status = ScriptGenerationStatus.cancelled
        self.completed_at = datetime.now()
        self.updated_at = datetime.now()
    
    def can_pause(self) -> bool:
        """是否可以暂停"""
        return self.status == ScriptGenerationStatus.running
    
    def can_resume(self) -> bool:
        """是否可以恢复"""
        return self.status == ScriptGenerationStatus.paused
    
    def can_cancel(self) -> bool:
        """是否可以取消"""
        return self.status in [ScriptGenerationStatus.pending, ScriptGenerationStatus.running, ScriptGenerationStatus.paused]
    
    def can_restart(self) -> bool:
        """是否可以重新执行"""
        return self.status in [ScriptGenerationStatus.failed, ScriptGenerationStatus.cancelled, ScriptGenerationStatus.completed]

