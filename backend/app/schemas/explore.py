from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class ExploreProblemItem(BaseModel):
    id: UUID
    title: str
    description: str
    teacher_id: UUID
    teacher_name: str
    institution_id: UUID | None = None
    institution_name: str | None = None
    created_at: datetime
    type: str = "problem"

    model_config = ConfigDict(from_attributes=True)


class ExploreQuizItem(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    teacher_id: UUID
    teacher_name: str
    institution_id: UUID | None = None
    institution_name: str | None = None
    question_count: int
    time_per_question_seconds: int
    created_at: datetime
    type: str = "quiz"

    model_config = ConfigDict(from_attributes=True)


class ExplorePublicContentResponse(BaseModel):
    problems: list[ExploreProblemItem] = Field(default_factory=list)
    quizzes: list[ExploreQuizItem] = Field(default_factory=list)

