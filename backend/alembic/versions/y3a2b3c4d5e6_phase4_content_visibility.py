"""phase4_content_visibility

Revision ID: y3a2b3c4d5e6
Revises: y2a2b3c4d5e6
Create Date: 2026-11-05 03:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'y3a2b3c4d5e6'
down_revision: Union[str, None] = 'y2a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. custom_problems: add institution_id and is_hidden
    op.add_column(
        'custom_problems',
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        'fk_custom_problems_institution_id',
        'custom_problems',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL'
    )
    op.create_index(op.f('ix_custom_problems_institution_id'), 'custom_problems', ['institution_id'], unique=False)

    op.add_column(
        'custom_problems',
        sa.Column('is_hidden', sa.Boolean(), server_default='false', nullable=False)
    )

    # Change server default for visibility and backfill existing rows
    op.alter_column('custom_problems', 'visibility', server_default='CLASSROOM')
    op.execute("UPDATE custom_problems SET visibility = 'CLASSROOM' WHERE visibility = 'CLASS_ONLY'")

    # 2. quizzes: add institution_id and is_hidden
    op.add_column(
        'quizzes',
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        'fk_quizzes_institution_id',
        'quizzes',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL'
    )
    op.create_index(op.f('ix_quizzes_institution_id'), 'quizzes', ['institution_id'], unique=False)

    op.add_column(
        'quizzes',
        sa.Column('is_hidden', sa.Boolean(), server_default='false', nullable=False)
    )

    # Change server default for visibility and backfill existing rows
    op.alter_column('quizzes', 'visibility', server_default='CLASSROOM')
    op.execute("UPDATE quizzes SET visibility = 'CLASSROOM' WHERE visibility = 'CLASS_ONLY'")

    # 3. Backfill institution_id from teacher's active verified institution membership if available
    op.execute("""
        UPDATE custom_problems cp
        SET institution_id = im.institution_id
        FROM institution_members im
        WHERE cp.teacher_id = im.user_id
          AND im.verification IN ('EMAIL_VERIFIED', 'ADMIN_VERIFIED')
          AND cp.institution_id IS NULL
    """)

    op.execute("""
        UPDATE quizzes q
        SET institution_id = im.institution_id
        FROM institution_members im
        WHERE q.teacher_id = im.user_id
          AND im.verification IN ('EMAIL_VERIFIED', 'ADMIN_VERIFIED')
          AND q.institution_id IS NULL
    """)


def downgrade() -> None:
    op.drop_index(op.f('ix_quizzes_institution_id'), table_name='quizzes')
    op.drop_constraint('fk_quizzes_institution_id', 'quizzes', type_='foreignkey')
    op.drop_column('quizzes', 'is_hidden')
    op.drop_column('quizzes', 'institution_id')

    op.drop_index(op.f('ix_custom_problems_institution_id'), table_name='custom_problems')
    op.drop_constraint('fk_custom_problems_institution_id', 'custom_problems', type_='foreignkey')
    op.drop_column('custom_problems', 'is_hidden')
    op.drop_column('custom_problems', 'institution_id')

