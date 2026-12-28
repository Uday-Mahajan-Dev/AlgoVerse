import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import BaseModel


class InstitutionMember(BaseModel):
    __tablename__ = "institution_members"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    role_in_institution: Mapped[str] = mapped_column(
        String(20),
        default="STUDENT",
        server_default="STUDENT",
        nullable=False,
    )  # STUDENT, FACULTY

    verification: Mapped[str] = mapped_column(
        String(30),
        default="UNVERIFIED",
        server_default="UNVERIFIED",
        nullable=False,
        index=True,
    )  # UNVERIFIED, EMAIL_VERIFIED, ADMIN_VERIFIED

    college_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user = relationship("User")

    institution = relationship(
        "Institution",
        back_populates="members",
    )

    department = relationship("Department")

