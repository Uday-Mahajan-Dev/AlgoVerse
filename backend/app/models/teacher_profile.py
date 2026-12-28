import uuid
from datetime import datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import BaseModel


class TeacherProfile(BaseModel):
    __tablename__ = "teacher_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    institution_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        default="",
    )

    designation: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="Professor",
    )

    subject_expertise: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        default="Data Structures & Algorithms",
    )

    bio: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    date_of_birth: Mapped[Date | None] = mapped_column(
        Date,
        nullable=True,
    )

    class_code: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        index=True,
    )

    supervisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    max_students: Mapped[int] = mapped_column(
        Integer,
        default=100,
        nullable=False,
    )

    is_accepting_requests: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
    )

    is_class_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    user = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="teacher_profile",
    )

    supervisor = relationship(
        "User",
        foreign_keys=[supervisor_id],
    )

    approver = relationship(
        "User",
        foreign_keys=[approved_by],
    )
