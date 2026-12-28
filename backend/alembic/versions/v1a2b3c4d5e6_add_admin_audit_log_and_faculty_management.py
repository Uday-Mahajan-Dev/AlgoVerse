"""add_admin_audit_log_and_faculty_management

Revision ID: v1a2b3c4d5e6
Revises: u1a2b3c4d5e6
Create Date: 2026-11-04 21:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'v1a2b3c4d5e6'
down_revision: Union[str, None] = 'u1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create admin_audit_log table
    op.create_table(
        'admin_audit_log',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('admin_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(length=50), nullable=False),
        sa.Column('target_type', sa.String(length=50), nullable=False),
        sa.Column('target_id', sa.String(length=100), nullable=True),
        sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index(op.f('ix_admin_audit_log_admin_id'), 'admin_audit_log', ['admin_id'], unique=False)
    op.create_index(op.f('ix_admin_audit_log_action'), 'admin_audit_log', ['action'], unique=False)
    op.create_index(op.f('ix_admin_audit_log_target_type'), 'admin_audit_log', ['target_type'], unique=False)
    op.create_index(op.f('ix_admin_audit_log_target_id'), 'admin_audit_log', ['target_id'], unique=False)
    op.create_index(op.f('ix_admin_audit_log_created_at'), 'admin_audit_log', ['created_at'], unique=False)

    # 2. Add columns to teacher_profiles
    op.add_column(
        'teacher_profiles',
        sa.Column('status', sa.String(length=20), server_default='PENDING', nullable=False)
    )
    op.add_column(
        'teacher_profiles',
        sa.Column('is_class_active', sa.Boolean(), server_default=sa.true(), nullable=False)
    )
    op.add_column(
        'teacher_profiles',
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        'teacher_profiles',
        sa.Column('approved_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    )

    # Backfill teacher_profiles status based on is_verified
    op.execute("UPDATE teacher_profiles SET status = 'VERIFIED' WHERE is_verified = true")
    op.execute("UPDATE teacher_profiles SET status = 'PENDING' WHERE is_verified = false")

    # 3. Add is_published to custom_problems
    op.add_column(
        'custom_problems',
        sa.Column('is_published', sa.Boolean(), server_default=sa.true(), nullable=False)
    )

    # 4. Add is_published to quizzes
    op.add_column(
        'quizzes',
        sa.Column('is_published', sa.Boolean(), server_default=sa.true(), nullable=False)
    )


def downgrade() -> None:
    op.drop_column('quizzes', 'is_published')
    op.drop_column('custom_problems', 'is_published')
    op.drop_column('teacher_profiles', 'approved_by')
    op.drop_column('teacher_profiles', 'approved_at')
    op.drop_column('teacher_profiles', 'is_class_active')
    op.drop_column('teacher_profiles', 'status')
    op.drop_index(op.f('ix_admin_audit_log_created_at'), table_name='admin_audit_log')
    op.drop_index(op.f('ix_admin_audit_log_target_id'), table_name='admin_audit_log')
    op.drop_index(op.f('ix_admin_audit_log_target_type'), table_name='admin_audit_log')
    op.drop_index(op.f('ix_admin_audit_log_action'), table_name='admin_audit_log')
    op.drop_index(op.f('ix_admin_audit_log_admin_id'), table_name='admin_audit_log')
    op.drop_table('admin_audit_log')

