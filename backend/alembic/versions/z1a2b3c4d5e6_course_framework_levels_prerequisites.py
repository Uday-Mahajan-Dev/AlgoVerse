"""Course framework levels and prerequisites

Revision ID: z1a2b3c4d5e6
Revises: y4a2b3c4d5e6
Create Date: 2026-11-05 04:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'z1a2b3c4d5e6'
down_revision: Union[str, None] = 'y4a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update courses table
    op.add_column('courses', sa.Column('summary', sa.String(length=512), nullable=True))
    op.add_column('courses', sa.Column('difficulty_range', sa.String(length=100), nullable=True))
    op.add_column('courses', sa.Column('display_order', sa.Integer(), server_default='0', nullable=False))
    op.add_column('courses', sa.Column('icon', sa.String(length=100), nullable=True))

    # 2. Update course_modules table
    op.add_column('course_modules', sa.Column('level', sa.Integer(), server_default='1', nullable=False))
    op.add_column('course_modules', sa.Column('level_title', sa.String(length=255), nullable=True))
    op.add_column(
        'course_modules',
        sa.Column(
            'recommended_prerequisites',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )

    # 3. Update lessons table
    op.add_column(
        'lessons',
        sa.Column(
            'recommended_prerequisites',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column('lessons', 'recommended_prerequisites')
    op.drop_column('course_modules', 'recommended_prerequisites')
    op.drop_column('course_modules', 'level_title')
    op.drop_column('course_modules', 'level')
    op.drop_column('courses', 'icon')
    op.drop_column('courses', 'display_order')
    op.drop_column('courses', 'difficulty_range')
    op.drop_column('courses', 'summary')

