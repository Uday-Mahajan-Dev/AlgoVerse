import math
from datetime import date, datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class AdminOverviewResponse(BaseModel):
    total_users: int
    students: int
    verified_educators: int
    pending_applications: int
    revoked_removed_educators: int
    active_users_this_week: int
    submissions_today: int
    quizzes_taken_this_week: int
    new_signups_this_week: int


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminEducatorListItem(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    email: str
    role: str
    institution: str
    designation: str
    status: str
    is_verified: bool
    class_code: str
    mentee_count: int
    created_at: datetime
    approved_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class FacultyDetailDocumentItem(BaseModel):
    id: UUID
    application_id: UUID
    document_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime
    is_purged: bool

    model_config = ConfigDict(from_attributes=True)


class FacultyDetailApplicationItem(BaseModel):
    id: UUID
    requested_role: str
    institution_name: str
    designation: str
    status: str
    created_at: datetime
    reviewed_at: datetime | None = None
    reviewed_by: UUID | None = None
    admin_note: str | None = None

    model_config = ConfigDict(from_attributes=True)


class FacultyDetailResponse(BaseModel):
    teacher_id: UUID
    profile_id: UUID
    name: str
    email: str
    role: str
    institution: str
    designation: str
    subject_expertise: str
    bio: str | None = None
    date_of_birth: date | None = None
    age: int | None = None
    status: str
    is_verified: bool
    verified_at: datetime | None = None
    approving_admin_id: UUID | None = None
    approving_admin_name: str | None = None
    class_code: str
    is_class_active: bool
    capacity: int
    approved_mentees_count: int
    published_problems_count: int
    published_quizzes_count: int
    average_rating: float
    rating_count: int
    applications: list[FacultyDetailApplicationItem]
    documents: list[FacultyDetailDocumentItem]


class FacultyRemoveRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=300, description="Reason for removing the educator (5-300 characters)")


class FacultyRemoveResponse(BaseModel):
    teacher_id: UUID
    message: str
    status: str = "REMOVED"


class AdminAuditLogItem(BaseModel):
    id: UUID
    admin_id: UUID | None = None
    admin_name: str | None = None
    admin_email: str | None = None
    action: str
    target_type: str
    target_id: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminProfileResponse(BaseModel):
    name: str
    email: str
    role: str
    joined_date: datetime
    actions_this_month: int


class AdminUserListItem(BaseModel):
    id: UUID
    username: str
    email: str
    name: str
    role: str
    status: str = "ACTIVE"
    institution_name: str | None = None
    is_active: bool
    email_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminUserDetailResponse(BaseModel):
    id: UUID
    username: str
    email: str
    first_name: str | None = None
    last_name: str | None = None
    role: str
    status: str
    suspended_until: datetime | None = None
    suspension_reason: str | None = None
    ban_reason: str | None = None
    institution_id: UUID | None = None
    institution_name: str | None = None
    verification: str | None = None
    is_active: bool
    email_verified: bool
    created_at: datetime
    reports_against_count: int = 0
    recent_actions: list[AdminAuditLogItem] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class AdminUserSuspendRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    suspended_until: datetime | None = None


class AdminUserBanRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class AdminDashboardStatsResponse(BaseModel):
    total_students: int
    verified_educators: int
    institutions_verified: int
    institutions_pending: int
    published_public_problems: int
    published_public_quizzes: int
    public_teams: int
    private_teams: int
    classrooms: int
    active_students_this_week: int
    submissions_this_week: int
    problems_solved: int
    open_reports: int
    pending_applications: int
    pending_institution_requests: int

