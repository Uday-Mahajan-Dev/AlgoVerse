from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class ReportCreate(BaseModel):
    target_type: str = Field(..., description="PROBLEM, QUIZ, TEAM, ANNOUNCEMENT, USER, FACULTY")
    target_id: UUID
    category: str = Field(..., description="INCORRECT_CONTENT, INAPPROPRIATE, HARASSMENT, FAKE_FACULTY, SPAM, COPYRIGHT, OTHER")
    description: str = Field(..., min_length=5, max_length=500)


class ReportResolveRequest(BaseModel):
    action: str = Field(..., description="HIDE, RESTORE, REMOVE, WARN, SUSPEND")
    admin_notes: str | None = None
    suspension_days: int | None = Field(default=7, ge=1, le=365)


class ReportRejectRequest(BaseModel):
    admin_notes: str | None = None


class ReportResponse(BaseModel):
    id: UUID
    reporter_id: UUID
    reporter_name: str | None = None
    target_type: str
    target_id: UUID
    target_title: str | None = None
    category: str
    description: str
    status: str  # PENDING, UNDER_REVIEW, RESOLVED, REJECTED
    admin_action: str | None = None
    admin_notes: str | None = None
    resolved_by: UUID | None = None
    resolved_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

