"""add script_generation_task_id to test_cases

Revision ID: add_script_gen_task_id_to_test_cases
Revises: add_created_at_idx
Create Date: 2025-01-20

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'add_script_gen_task_id_to_test_cases'
down_revision = 'add_created_at_idx'
branch_labels = None
depends_on = None


def upgrade():
    """为test_cases表添加script_generation_task_id字段"""
    # 添加外键字段
    op.add_column(
        'test_cases',
        sa.Column('script_generation_task_id', sa.Integer(), nullable=True)
    )
    
    # 添加外键约束
    op.create_foreign_key(
        'fk_test_cases_script_generation_task_id',
        'test_cases',
        'script_generation_tasks',
        ['script_generation_task_id'],
        ['id'],
        ondelete='SET NULL'
    )
    
    # 添加索引
    op.create_index(
        'idx_script_generation_task_id',
        'test_cases',
        ['script_generation_task_id'],
        unique=False
    )


def downgrade():
    """删除script_generation_task_id字段"""
    op.drop_index('idx_script_generation_task_id', table_name='test_cases')
    op.drop_constraint('fk_test_cases_script_generation_task_id', 'test_cases', type_='foreignkey')
    op.drop_column('test_cases', 'script_generation_task_id')



