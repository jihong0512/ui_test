"""add created_at index to script_generation_tasks

Revision ID: add_created_at_idx
Revises: add_script_gen_task
Create Date: 2025-11-15

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_created_at_idx'
down_revision = 'add_script_gen_task'
branch_labels = None
depends_on = None


def upgrade():
    """为script_generation_tasks表的created_at字段添加索引"""
    op.create_index(
        'idx_created_at',
        'script_generation_tasks',
        ['created_at'],
        unique=False
    )


def downgrade():
    """删除created_at索引"""
    op.drop_index('idx_created_at', table_name='script_generation_tasks')


