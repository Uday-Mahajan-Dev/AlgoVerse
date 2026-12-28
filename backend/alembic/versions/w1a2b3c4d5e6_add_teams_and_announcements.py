"""add_teams_and_announcements

Revision ID: w1a2b3c4d5e6
Revises: v1a2b3c4d5e6
Create Date: 2026-11-04 23:00:00.000000

"""
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'w1a2b3c4d5e6'
down_revision: Union[str, None] = 'v1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create teams table
    op.create_table(
        'teams',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('teacher_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('description', sa.String(length=300), nullable=True),
        sa.Column('subject', sa.String(length=100), nullable=True),
        sa.Column('visibility', sa.String(length=10), server_default='PRIVATE', nullable=False),
        sa.Column('class_code', sa.String(length=20), nullable=True),
        sa.Column('capacity', sa.Integer(), server_default='100', nullable=True),
        sa.Column('accepting_requests', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_teams_teacher_id'), 'teams', ['teacher_id'], unique=False)
    op.create_index(op.f('ix_teams_visibility'), 'teams', ['visibility'], unique=False)
    op.create_index(op.f('ix_teams_class_code'), 'teams', ['class_code'], unique=True)
    op.create_index(op.f('ix_teams_is_active'), 'teams', ['is_active'], unique=False)

    # 2. Create team_members table
    op.create_table(
        'team_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('team_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('teams.id', ondelete='CASCADE'), nullable=False),
        sa.Column('student_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('joined_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='ACTIVE', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_team_members_team_id'), 'team_members', ['team_id'], unique=False)
    op.create_index(op.f('ix_team_members_student_id'), 'team_members', ['student_id'], unique=False)
    op.create_index(op.f('ix_team_members_status'), 'team_members', ['status'], unique=False)
    op.create_index(
        'uq_team_members_active',
        'team_members',
        ['team_id', 'student_id'],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )

    # 3. Create team_announcements table
    op.create_table(
        'team_announcements',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('team_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('teams.id', ondelete='CASCADE'), nullable=False),
        sa.Column('teacher_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(length=80), nullable=False),
        sa.Column('message', sa.String(length=1000), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_team_announcements_team_id'), 'team_announcements', ['team_id'], unique=False)
    op.create_index(op.f('ix_team_announcements_teacher_id'), 'team_announcements', ['teacher_id'], unique=False)

    # 4. Add team_id to mentorship_requests
    op.add_column('mentorship_requests', sa.Column('team_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key('fk_mentorship_requests_team_id', 'mentorship_requests', 'teams', ['team_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_mentorship_requests_team_id'), 'mentorship_requests', ['team_id'], unique=False)

    # 5. Backfill:
    # - For every teacher profile that has a class code: create one PRIVATE team named "My Classroom" with the SAME
    #   class_code, capacity, accepting state and is_class_active -> is_active.
    # - Every APPROVED student_teachers link -> ACTIVE team_members row in that team.
    # - Every PENDING mentorship request -> team_id = that team.
    conn = op.get_bind()
    tp_rows = conn.execute(
        sa.text(
            "SELECT user_id, class_code, max_students, is_accepting_requests, is_class_active, subject_expertise "
            "FROM teacher_profiles WHERE class_code IS NOT NULL AND class_code != ''"
        )
    ).fetchall()

    for tp in tp_rows:
        user_id = tp[0]
        class_code = tp[1]
        max_students = tp[2] or 100
        is_accepting = tp[3] if tp[3] is not None else True
        is_active = tp[4] if tp[4] is not None else True
        subject = tp[5] or "Data Structures & Algorithms"
        team_id = uuid.uuid4()

        conn.execute(
            sa.text(
                "INSERT INTO teams (id, teacher_id, name, description, subject, visibility, class_code, capacity, accepting_requests, is_active, created_at, updated_at) "
                "VALUES (:id, :teacher_id, 'My Classroom', 'Default classroom', :subject, 'PRIVATE', :class_code, :capacity, :accepting, :active, NOW(), NOW())"
            ),
            {
                "id": team_id,
                "teacher_id": user_id,
                "subject": subject,
                "class_code": class_code,
                "capacity": max_students,
                "accepting": is_accepting,
                "active": is_active,
            }
        )

        # Backfill team_members from student_teachers
        st_rows = conn.execute(
            sa.text("SELECT student_id, approved_at FROM student_teachers WHERE teacher_id = :tid"),
            {"tid": user_id}
        ).fetchall()

        for st in st_rows:
            member_id = uuid.uuid4()
            conn.execute(
                sa.text(
                    "INSERT INTO team_members (id, team_id, student_id, joined_at, status, created_at, updated_at) "
                    "VALUES (:id, :team_id, :student_id, :joined_at, 'ACTIVE', NOW(), NOW()) "
                    "ON CONFLICT DO NOTHING"
                ),
                {
                    "id": member_id,
                    "team_id": team_id,
                    "student_id": st[0],
                    "joined_at": st[1] or datetime.now(timezone.utc),
                }
            )

        # Backfill pending mentorship requests
        conn.execute(
            sa.text(
                "UPDATE mentorship_requests "
                "SET team_id = :team_id "
                "WHERE teacher_id = :teacher_id AND (team_id IS NULL)"
            ),
            {"team_id": team_id, "teacher_id": user_id}
        )


def downgrade() -> None:
    op.drop_constraint('fk_mentorship_requests_team_id', 'mentorship_requests', type_='foreignkey')
    op.drop_index(op.f('ix_mentorship_requests_team_id'), table_name='mentorship_requests')
    op.drop_column('mentorship_requests', 'team_id')

    op.drop_index(op.f('ix_team_announcements_teacher_id'), table_name='team_announcements')
    op.drop_index(op.f('ix_team_announcements_team_id'), table_name='team_announcements')
    op.drop_table('team_announcements')

    op.drop_index('uq_team_members_active', table_name='team_members')
    op.drop_index(op.f('ix_team_members_status'), table_name='team_members')
    op.drop_index(op.f('ix_team_members_student_id'), table_name='team_members')
    op.drop_index(op.f('ix_team_members_team_id'), table_name='team_members')
    op.drop_table('team_members')

    op.drop_index(op.f('ix_teams_is_active'), table_name='teams')
    op.drop_index(op.f('ix_teams_class_code'), table_name='teams')
    op.drop_index(op.f('ix_teams_visibility'), table_name='teams')
    op.drop_index(op.f('ix_teams_teacher_id'), table_name='teams')
    op.drop_table('teams')

