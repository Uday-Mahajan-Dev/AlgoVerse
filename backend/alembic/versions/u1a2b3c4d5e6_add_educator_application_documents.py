"""add_educator_application_documents

Revision ID: u1a2b3c4d5e6
Revises: t1a2b3c4d5e6
Create Date: 2026-10-24 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'u1a2b3c4d5e6'
down_revision: Union[str, None] = 't1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add consent_at and documents_purge_at to educator_applications
    op.add_column(
        'educator_applications',
        sa.Column('consent_at', sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        'educator_applications',
        sa.Column('documents_purge_at', sa.DateTime(timezone=True), nullable=True)
    )

    # 2. Create educator_application_documents table
    # Strictly NO column for ID number.
    op.create_table(
        'educator_application_documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('application_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('document_type', sa.String(length=50), nullable=False),
        sa.Column('storage_path', sa.String(length=500), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('sha256', sa.String(length=64), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['educator_applications.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_index(
        op.f('ix_educator_application_documents_application_id'),
        'educator_application_documents',
        ['application_id'],
        unique=False
    )
    op.create_index(
        op.f('ix_educator_application_documents_deleted_at'),
        'educator_application_documents',
        ['deleted_at'],
        unique=False
    )
    op.create_index(
        op.f('ix_educator_application_documents_document_type'),
        'educator_application_documents',
        ['document_type'],
        unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_educator_application_documents_document_type'), table_name='educator_application_documents')
    op.drop_index(op.f('ix_educator_application_documents_deleted_at'), table_name='educator_application_documents')
    op.drop_index(op.f('ix_educator_application_documents_application_id'), table_name='educator_application_documents')
    op.drop_table('educator_application_documents')
    op.drop_column('educator_applications', 'documents_purge_at')
    op.drop_column('educator_applications', 'consent_at')
