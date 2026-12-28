"""add_universities_institutions_departments

Revision ID: x1a2b3c4d5e6
Revises: w1a2b3c4d5e6
Create Date: 2026-11-05 01:40:00.000000

"""
import uuid
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'x1a2b3c4d5e6'
down_revision: Union[str, None] = 'w1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create universities table
    op.create_table(
        'universities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('short_name', sa.String(length=50), nullable=True),
        sa.Column('state', sa.String(length=100), nullable=False),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('website', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='PENDING', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_universities_name'), 'universities', ['name'], unique=True)
    op.create_index(op.f('ix_universities_status'), 'universities', ['status'], unique=False)

    # 2. Create institutions table
    op.create_table(
        'institutions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('university_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('universities.id', ondelete='SET NULL'), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('state', sa.String(length=100), nullable=False),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('website', sa.String(length=255), nullable=True),
        sa.Column('official_email', sa.String(length=255), nullable=True),
        sa.Column('email_domains', postgresql.ARRAY(sa.String()), server_default='{}', nullable=False),
        sa.Column('status', sa.String(length=20), server_default='PENDING', nullable=False),
        sa.Column('submitted_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('verified_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_institutions_name'), 'institutions', ['name'], unique=False)
    op.create_index(op.f('ix_institutions_university_id'), 'institutions', ['university_id'], unique=False)
    op.create_index(op.f('ix_institutions_status'), 'institutions', ['status'], unique=False)
    op.create_index(op.f('ix_institutions_submitted_by'), 'institutions', ['submitted_by'], unique=False)
    op.create_index(op.f('ix_institutions_verified_by'), 'institutions', ['verified_by'], unique=False)

    # 3. Create departments table
    op.create_table(
        'departments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('institutions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('code', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('institution_id', 'name', name='uq_institution_department_name'),
    )
    op.create_index(op.f('ix_departments_institution_id'), 'departments', ['institution_id'], unique=False)

    # 4. Create institution_members table
    op.create_table(
        'institution_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('institution_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('institutions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('department_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('departments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('role_in_institution', sa.String(length=20), server_default='STUDENT', nullable=False),
        sa.Column('verification', sa.String(length=30), server_default='UNVERIFIED', nullable=False),
        sa.Column('college_email', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('joined_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(op.f('ix_institution_members_user_id'), 'institution_members', ['user_id'], unique=False)
    op.create_index(op.f('ix_institution_members_institution_id'), 'institution_members', ['institution_id'], unique=False)
    op.create_index(op.f('ix_institution_members_department_id'), 'institution_members', ['department_id'], unique=False)
    op.create_index(op.f('ix_institution_members_verification'), 'institution_members', ['verification'], unique=False)
    op.create_index(op.f('ix_institution_members_is_active'), 'institution_members', ['is_active'], unique=False)

    # 5. Idempotent Seed: University of Mumbai + Vidyalankar Institute of Technology + Departments
    bind = op.get_bind()
    mu_id = uuid.uuid4()
    vit_id = uuid.uuid4()

    # Check if University of Mumbai already exists
    existing_mu = bind.execute(
        sa.text("SELECT id FROM universities WHERE name = 'University of Mumbai'")
    ).fetchone()

    if not existing_mu:
        bind.execute(
            sa.text(
                """
                INSERT INTO universities (id, name, short_name, state, city, website, status, created_at, updated_at)
                VALUES (:id, 'University of Mumbai', 'MU', 'Maharashtra', 'Mumbai', 'https://mu.ac.in', 'VERIFIED', NOW(), NOW())
                """
            ),
            {"id": mu_id},
        )
    else:
        mu_id = existing_mu[0]

    # Check if VIT already exists
    existing_vit = bind.execute(
        sa.text("SELECT id FROM institutions WHERE name = 'Vidyalankar Institute of Technology'")
    ).fetchone()

    if not existing_vit:
        bind.execute(
            sa.text(
                """
                INSERT INTO institutions (id, name, university_id, city, state, address, website, official_email, email_domains, status, verified_at, created_at, updated_at)
                VALUES (:id, 'Vidyalankar Institute of Technology', :univ_id, 'Mumbai', 'Maharashtra',
                        'Vidyalankar Campus, Vidyalankar College Road, Wadala (East), Mumbai 400037',
                        'https://vit.edu.in', 'principal@vit.edu.in', ARRAY['vit.edu.in'], 'VERIFIED', NOW(), NOW(), NOW())
                """
            ),
            {"id": vit_id, "univ_id": mu_id},
        )
    else:
        vit_id = existing_vit[0]

    # Departments for VIT
    depts = [
        ("Information Technology", "IT"),
        ("Computer Engineering", "CS"),
        ("Electronics and Telecommunication Engineering", "EXTC"),
        ("Mechanical Engineering", "MECH"),
    ]

    for d_name, d_code in depts:
        existing_dept = bind.execute(
            sa.text(
                "SELECT id FROM departments WHERE institution_id = :inst_id AND name = :name"
            ),
            {"inst_id": vit_id, "name": d_name},
        ).fetchone()

        if not existing_dept:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO departments (id, institution_id, name, code, created_at, updated_at)
                    VALUES (:id, :inst_id, :name, :code, NOW(), NOW())
                    """
                ),
                {"id": uuid.uuid4(), "inst_id": vit_id, "name": d_name, "code": d_code},
            )


def downgrade() -> None:
    op.drop_table('institution_members')
    op.drop_table('departments')
    op.drop_table('institutions')
    op.drop_table('universities')

