import uuid
from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field, EmailStr


# ==============================================================================
# University Schemas
# ==============================================================================

class UniversityBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    short_name: Optional[str] = Field(None, max_length=50)
    state: str = Field(..., min_length=2, max_length=100)
    city: str = Field(..., min_length=2, max_length=100)
    website: Optional[str] = Field(None, max_length=255)
    status: str = Field("PENDING", max_length=20)


class UniversityCreate(UniversityBase):
    pass


class UniversityUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    short_name: Optional[str] = Field(None, max_length=50)
    state: Optional[str] = Field(None, min_length=2, max_length=100)
    city: Optional[str] = Field(None, min_length=2, max_length=100)
    website: Optional[str] = Field(None, max_length=255)
    status: Optional[str] = Field(None, max_length=20)


class UniversityResponse(UniversityBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ==============================================================================
# Department Schemas
# ==============================================================================

class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    code: str = Field(..., min_length=1, max_length=20)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    code: Optional[str] = Field(None, min_length=1, max_length=20)


class DepartmentResponse(DepartmentBase):
    id: uuid.UUID
    institution_id: uuid.UUID
    created_at: datetime

    class Config:
        from_attributes = True


# ==============================================================================
# Institution Schemas
# ==============================================================================

class InstitutionCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    university_id: Optional[uuid.UUID] = None
    university_name: Optional[str] = None  # e.g. "University of Mumbai" or "Autonomous"
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    address: Optional[str] = None
    website: Optional[str] = None
    official_email: Optional[str] = None
    email_domains: List[str] = Field(default_factory=list)


class InstitutionUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    university_id: Optional[uuid.UUID] = None
    city: Optional[str] = Field(None, min_length=2, max_length=100)
    state: Optional[str] = Field(None, min_length=2, max_length=100)
    address: Optional[str] = None
    website: Optional[str] = None
    official_email: Optional[str] = None
    email_domains: Optional[List[str]] = None


class InstitutionPublicResponse(BaseModel):
    id: uuid.UUID
    name: str
    university_id: Optional[uuid.UUID] = None
    university_name: Optional[str] = None
    university_short_name: Optional[str] = None
    city: str
    state: str
    address: Optional[str] = None
    website: Optional[str] = None
    official_email: Optional[str] = None
    email_domains: List[str] = Field(default_factory=list)
    status: str
    departments: List[DepartmentResponse] = Field(default_factory=list)
    verified_faculty_count: int = 0
    public_teams_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class InstitutionAdminResponse(InstitutionPublicResponse):
    submitted_by: Optional[uuid.UUID] = None
    submitter_name: Optional[str] = None
    submitter_email: Optional[str] = None
    verified_by: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    members_count: int = 0


# ==============================================================================
# Institution Member Schemas
# ==============================================================================

class SetUserInstitutionRequest(BaseModel):
    institution_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None


class VerifyCollegeEmailRequest(BaseModel):
    email: EmailStr


class ConfirmCollegeEmailOTPRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)


class MemberVerificationUpdateRequest(BaseModel):
    verification: str = Field(..., pattern="^(UNVERIFIED|EMAIL_VERIFIED|ADMIN_VERIFIED)$")


class InstitutionActionRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)


class InstitutionMemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    institution_id: uuid.UUID
    institution_name: Optional[str] = None
    department_id: Optional[uuid.UUID] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    role_in_institution: str  # STUDENT, FACULTY
    verification: str        # UNVERIFIED, EMAIL_VERIFIED, ADMIN_VERIFIED
    college_email: Optional[str] = None
    is_active: bool
    joined_at: datetime

    class Config:
        from_attributes = True

