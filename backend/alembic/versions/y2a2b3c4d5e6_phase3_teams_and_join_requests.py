"""phase3_teams_and_join_requests

Revision ID: y2a2b3c4d5e6
Revises: y1a2b3c4d5e6
Create Date: 2026-11-05 03:00:00.000000

"""
import random
import string
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'y2a2b3c4d5e6'
down_revision: Union[str, None] = 'y1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def upgrade() -> None:
    # 1. Add institution_id and team_code to teams
    op.add_column('teams', sa.Column('institution_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('teams', sa.Column('team_code', sa.String(length=10), nullable=True))

    op.create_foreign_key(
        'fk_teams_institution_id',
        'teams',
        'institutions',
        ['institution_id'],
        ['id'],
        ondelete='SET NULL'
    )
    op.create_index(op.f('ix_teams_institution_id'), 'teams', ['institution_id'], unique=False)
    op.create_index(op.f('ix_teams_team_code'), 'teams', ['team_code'], unique=True)

    # 2. Create team_join_requests table
    op.create_table(
        'team_join_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('team_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('teams.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='PENDING', nullable=False),
        sa.Column('decided_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_team_join_requests_team_id'), 'team_join_requests', ['team_id'], unique=False)
    op.create_index(op.f('ix_team_join_requests_user_id'), 'team_join_requests', ['user_id'], unique=False)
    op.create_index(op.f('ix_team_join_requests_status'), 'team_join_requests', ['status'], unique=False)
    op.create_index(
        'uq_team_join_requests_pending',
        'team_join_requests',
        ['team_id', 'user_id'],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'")
    )

    # 3. Backfill team_code for existing private teams that lack one
    conn = op.get_bind()
    teams = conn.execute(sa.text("SELECT id, class_code, visibility FROM teams")).fetchall()
    used_codes = set()
    for team_row in teams:
        t_id, c_code, vis = team_row[0], team_row[1], team_row[2]
        if vis == "PRIVATE":
            # Generate unique 6-char code
            code = None
            if c_code and len(c_code) <= 10 and c_code not in used_codes:
                code = c_code.upper()
            else:
                while not code or code in used_codes:
                    code = "".join(random.choices(CODE_ALPHABET, k=6))
            used_codes.add(code)
            conn.execute(
                sa.text("UPDATE teams SET team_code = :code WHERE id = :id"),
                {"code": code, "id": t_id}
            )


def downgrade() -> None:
    op.drop_table('team_join_requests')
    op.drop_index(op.f('ix_teams_team_code'), table_name='teams')
    op.drop_index(op.f('ix_teams_institution_id'), table_name='teams')
    op.drop_constraint('fk_teams_institution_id', 'teams', type_='foreignkey')
    op.drop_column('teams', 'team_code')
    op.drop_column('teams', 'institution_id')

