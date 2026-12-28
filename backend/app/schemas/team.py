import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class TeamCreateRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=60)
    description: Optional[str] = Field(None, max_length=300)
    subject: Optional[str] = Field(None, max_length=100)
    visibility: str = Field("PRIVATE", pattern="^(PUBLIC|PRIVATE)$")
    capacity: Optional[int] = Field(None, ge=10, le=500)
    institution_id: Optional[uuid.UUID] = None

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
            if len(v) < 3 or len(v) > 60:
                raise ValueError("Team name must be between 3 and 60 characters.")
        return v


class TeamUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=60)
    description: Optional[str] = Field(None, max_length=300)
    subject: Optional[str] = Field(None, max_length=100)
    capacity: Optional[int] = Field(None, ge=10, le=500)
    accepting_requests: Optional[bool] = None

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            v = v.strip()
            if len(v) < 3 or len(v) > 60:
                raise ValueError("Team name must be between 3 and 60 characters.")
        return v


class TeamMemberResponse(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    student_email: str
    joined_at: datetime
    status: str

    class Config:
        from_attributes = True


class TeamAnnouncementCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
    message: str = Field(..., min_length=1, max_length=1000)

    @field_validator("title", "message", mode="before")
    @classmethod
    def strip_text(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip()
        return v


class TeamAnnouncementResponse(BaseModel):
    id: uuid.UUID
    team_id: uuid.UUID
    teacher_id: uuid.UUID
    teacher_name: str
    title: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class TeamPendingRequestResponse(BaseModel):
    request_id: uuid.UUID
    student_id: uuid.UUID
    student_name: str
    student_email: str
    message: Optional[str] = None
    created_at: datetime


class TeamListItemResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    subject: Optional[str] = None
    visibility: str
    class_code: Optional[str] = None
    team_code: Optional[str] = None
    institution_id: Optional[uuid.UUID] = None
    institution_name: Optional[str] = None
    capacity: Optional[int] = None
    accepting_requests: bool
    is_active: bool
    member_count: int
    pending_requests_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class TeamDetailResponse(BaseModel):
    id: uuid.UUID
    teacher_id: uuid.UUID
    teacher_name: str
    name: str
    description: Optional[str] = None
    subject: Optional[str] = None
    visibility: str
    class_code: Optional[str] = None
    team_code: Optional[str] = None
    institution_id: Optional[uuid.UUID] = None
    institution_name: Optional[str] = None
    capacity: Optional[int] = None
    accepting_requests: bool
    is_active: bool
    member_count: int
    members: List[TeamMemberResponse] = []
    pending_requests: List[TeamPendingRequestResponse] = []
    announcements: List[TeamAnnouncementResponse] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TeamDiscoverItemResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    subject: Optional[str] = None
    teacher_id: uuid.UUID
    teacher_name: str
    teacher_designation: Optional[str] = None
    institution_id: Optional[uuid.UUID] = None
    institution_name: Optional[str] = None
    member_count: int
    is_member: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TeamJoinByCodeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    message: Optional[str] = Field(None, max_length=500)

    @field_validator("code", mode="before")
    @classmethod
    def clean_code(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().upper()
        return v


class TeamJoinedItemResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    subject: Optional[str] = None
    visibility: str
    teacher_id: uuid.UUID
    teacher_name: str
    teacher_designation: Optional[str] = None
    institution_id: Optional[uuid.UUID] = None
    institution_name: Optional[str] = None
    member_count: int
    joined_at: datetime
    status: str
    last_announcement: Optional[TeamAnnouncementResponse] = None

    class Config:
        from_attributes = True

