import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_model import BaseModel


class Quiz(BaseModel):
    __tablename__ = "quizzes"

    teacher_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    visibility: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="CLASSROOM",
        index=True,
    )  # "CLASSROOM", "INSTITUTION", or "PUBLIC"

    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    is_hidden: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    is_published: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    time_per_question_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
    )

    scoring_mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="FLAT",
    )  # "FLAT" | "TIME_MULTIPLIER"

    time_limit_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    min_multiplier: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.5,
    )

    decay: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.5,
    )

    teacher = relationship(
        "User",
        foreign_keys=[teacher_id],
    )

    questions = relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.order_index",
    )

    attempts = relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
    )
