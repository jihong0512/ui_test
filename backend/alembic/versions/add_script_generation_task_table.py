"""add script generation task table

Revision ID: add_script_gen_task
Revises: 
Create Date: 2025-11-14

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = 'add_script_gen_task'
down_revision = None  # 设置为上一个迁移的revision ID
branch_labels = None
depends_on = None


def upgrade():
    """创建script_generation_tasks表"""
    op.create_table(
        'script_generation_tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('task_name', sa.String(200), nullable=False),
        sa.Column('status', sa.Enum('pending', 'running', 'paused', 'completed', 'failed', 'cancelled', name='scriptgenerationstatus'), nullable=False),
        sa.Column('total_scenarios', sa.Integer(), default=0),
        sa.Column('completed_scenarios', sa.Integer(), default=0),
        sa.Column('current_scenario', sa.String(200), nullable=True),
        sa.Column('progress_percentage', sa.Float(), default=0.0),
        sa.Column('scenarios', sa.JSON(), nullable=True),
        sa.Column('screenshot_ids', sa.JSON(), nullable=True),
        sa.Column('platform', sa.String(20), nullable=False),
        sa.Column('generation_config', sa.JSON(), nullable=True),
        sa.Column('generated_test_case_ids', sa.JSON(), nullable=True),
        sa.Column('generation_log', sa.Text(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('celery_task_id', sa.String(100), nullable=True),
        sa.Column('pause_data', sa.JSON(), nullable=True),
        sa.Column('pause_time', sa.DateTime(), nullable=True),
        sa.Column('resume_time', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('total_tokens_used', sa.Integer(), default=0),
        sa.Column('total_cost', sa.Float(), default=0.0),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('idx_project_id', 'project_id'),
        sa.Index('idx_status', 'status'),
        sa.Index('idx_celery_task_id', 'celery_task_id', unique=True),
    )


def downgrade():
    """删除script_generation_tasks表"""
    op.drop_table('script_generation_tasks')
    op.execute("DROP TYPE IF EXISTS scriptgenerationstatus")

