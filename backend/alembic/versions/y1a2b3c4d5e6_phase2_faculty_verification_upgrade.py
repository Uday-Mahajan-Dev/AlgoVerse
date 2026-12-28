"""phase2_faculty_verification_upgrade

Revision ID: y1a2b3c4d5e6
Revises: x1a2b3c4d5e6
Create Date: 2026-11-05 02:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'y1a2b3c4d5e6'
down_revision: Union[str, None] = 'x1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add institution_id, department_id, admin_feedback to educator_applications
    op.add_column('educator_applications', sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('educator_applications', sa.Column('department_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('educator_applications', sa.Column('admin_feedback', sa.Text(), nullable=True))

    op.create_foreign_key(
        'fk_educator_applications_institution_id',
        'educator_applications',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL'
    )
    op.create_foreign_key(
        'fk_educator_applications_department_id',
        'educator_applications',
        'departments',
        ['department_id'],
        ['id'],
        ondelete='SET NULL'
    )
    op.create_index(op.f('ix_educator_applications_institution_id'), 'educator_applications', ['institution_id'], unique=False)
    op.create_index(op.f('ix_educator_applications_department_id'), 'educator_applications', ['department_id'], unique=False)

    # 2. Update unique index for active pending/needs_info applications
    op.drop_index('uq_educator_app_user_pending', table_name='educator_applications')
    op.create_index(
        'uq_educator_app_user_pending',
        'educator_applications',
        ['user_id'],
        unique=True,
        postgresql_where=sa.text("status IN ('PENDING', 'NEEDS_INFO')")
    )


def downgrade() -> None:
    op.drop_index('uq_educator_app_user_pending', table_name='educator_applications')
    op.create_index(
        'uq_educator_app_user_pending',
        'educator_applications',
        ['user_id'],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'")
    )

    op.drop_index(op.f('ix_educator_applications_department_id'), table_name='educator_applications')
    op.drop_index(op.f('ix_educator_applications_institution_id'), table_name='educator_applications')
    op.drop_constraint('fk_educator_applications_department_id', 'educator_applications', type_='foreignkey')
    op.drop_constraint('fk_educator_applications_institution_id', 'educator_applications', type_='foreignkey')
    op.drop_column('educator_applications', 'admin_feedback')
    op.drop_column('educator_applications', 'department_id')
    op.drop_column('educator_applications', 'institution_id')

