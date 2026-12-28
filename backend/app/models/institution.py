import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import BaseModel


class Institution(BaseModel):
    __tablename__ = "institutions"

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )

    university_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("universities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    state: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    website: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    official_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    email_domains: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        default=list,
        server_default="{}",
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        server_default="PENDING",
        nullable=False,
        index=True,
    )  # PENDING, VERIFIED, SUSPENDED

    submitted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    university = relationship(
        "University",
        back_populates="colleges",
    )

    departments = relationship(
        "Department",
        back_populates="institution",
        cascade="all, delete-orphan",
        order_by="Department.name",
    )

    members = relationship(
        "InstitutionMember",
        back_populates="institution",
        cascade="all, delete-orphan",
    )

    submitter = relationship(
        "User",
        foreign_keys=[submitted_by],
    )

    verifier = relationship(
        "User",
        foreign_keys=[verified_by],
    )

