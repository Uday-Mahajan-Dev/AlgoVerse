from datetime import date, datetime, timezone
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


VALID_DOCUMENT_TYPES = {
    "FACULTY_ID_CARD",
    "INSTITUTION_LETTER",
    "MASKED_AADHAAR",
    "OTHER_GOVT_ID",
    "AADHAAR_MASKED",
    "AADHAAR",
    "PAN",
    "PASSPORT",
    "DRIVING_LICENCE",
    "VOTER_ID",
}


class EducatorApplicationDocumentResponse(BaseModel):
    id: UUID
    application_id: UUID
    document_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime
    deleted_at: datetime | None = None
    is_deleted: bool = False

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_model(cls, doc) -> "EducatorApplicationDocumentResponse":
        return cls(
            id=doc.id,
            application_id=doc.application_id,
            document_type=doc.document_type,
            original_filename=doc.original_filename,
            mime_type=doc.mime_type,
            size_bytes=doc.size_bytes,
            uploaded_at=getattr(doc, "uploaded_at", None) or datetime.now(timezone.utc),
            deleted_at=doc.deleted_at,
            is_deleted=doc.deleted_at is not None,
        )


class DocumentSignedUrlResponse(BaseModel):
    document_id: UUID
    signed_url: str
    expires_in: int = 300


class EducatorApplicationCreate(BaseModel):
    requested_role: str = Field(..., description="PROFESSOR or ASSISTANT")
    date_of_birth: date
    institution_name: str = Field(..., min_length=2, max_length=200)
    institution_id: UUID | None = None
    department_id: UUID | None = None
    designation: str = Field(..., min_length=2, max_length=100)
    subject_expertise: str = Field(..., min_length=2, max_length=200)
    bio: str | None = Field(None, max_length=2000)
    supervisor_email: str | None = Field(None, max_length=255)
    consent: bool = Field(False, description="Consent for admins to view document")
    document_type: str | None = Field("FACULTY_ID_CARD", description="Document type if uploading document with creation")


class EducatorApplicationRejectRequest(BaseModel):
    admin_note: str | None = None


class EducatorApplicationRequestInfo(BaseModel):
    message: str = Field(..., min_length=2, max_length=1000)


class EducatorApplicationProvideInfo(BaseModel):
    message: str | None = Field(None, max_length=1000)


class MaintenancePurgeResponse(BaseModel):
    purged_count: int
    message: str


class EducatorApplicationResponse(BaseModel):
    id: UUID
    user_id: UUID
    applicant_name: str | None = None
    applicant_email: str | None = None
    requested_role: str
    date_of_birth_at_application: date
    age_at_application: int
    institution_name: str
    institution_id: UUID | None = None
    department_id: UUID | None = None
    department_name: str | None = None
    university_name: str | None = None
    designation: str
    subject_expertise: str
    bio: str | None = None
    supervisor_email: str | None = None
    status: str
    admin_note: str | None = None
    admin_feedback: str | None = None
    has_verified_email: bool = False
    evidence_summary: str | None = None
    consent_at: datetime | None = None
    documents_purge_at: datetime | None = None
    created_at: datetime
    reviewed_at: datetime | None = None
    reviewed_by: UUID | None = None
    documents: list[EducatorApplicationDocumentResponse] = []

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_model(cls, app_model) -> "EducatorApplicationResponse":
        u = getattr(app_model, "user", None)
        full_name = None
        email = None
        if u:
            full_name = f"{u.first_name or ''} {u.last_name or ''}".strip()
            if not full_name:
                full_name = u.username
            email = u.email

        docs_models = getattr(app_model, "documents", []) or []
        doc_responses = [
            EducatorApplicationDocumentResponse.from_model(d)
            for d in docs_models
        ]

        inst = getattr(app_model, "institution", None)
        inst_name = inst.name if inst else app_model.institution_name
        dept = getattr(app_model, "department", None)
        dept_name = dept.name if dept else None
        uni_name = inst.university.name if (inst and getattr(inst, "university", None)) else None

        has_verified_email = False
        if inst and u:
            # Check if user has verified email in this institution
            members = getattr(inst, "members", []) or []
            for m in members:
                if m.user_id == u.id and m.verification in ("EMAIL_VERIFIED", "ADMIN_VERIFIED"):
                    has_verified_email = True
                    break

        evidence_parts = []
        if has_verified_email:
            evidence_parts.append("Institution email verified")
        if doc_responses:
            types = ", ".join([d.document_type for d in doc_responses if not d.is_deleted])
            if types:
                evidence_parts.append(f"Documents: {types}")
        evidence_summary = " · ".join(evidence_parts) if evidence_parts else "No evidence provided"

        return cls(
            id=app_model.id,
            user_id=app_model.user_id,
            applicant_name=full_name,
            applicant_email=email,
            requested_role=app_model.requested_role,
            date_of_birth_at_application=app_model.date_of_birth_at_application,
            age_at_application=app_model.age_at_application,
            institution_name=inst_name,
            institution_id=app_model.institution_id,
            department_id=app_model.department_id,
            department_name=dept_name,
            university_name=uni_name,
            designation=app_model.designation,
            subject_expertise=app_model.subject_expertise,
            bio=app_model.bio,
            supervisor_email=app_model.supervisor_email,
            status=app_model.status,
            admin_note=app_model.admin_note,
            admin_feedback=app_model.admin_feedback,
            has_verified_email=has_verified_email,
            evidence_summary=evidence_summary,
            consent_at=getattr(app_model, "consent_at", None),
            documents_purge_at=getattr(app_model, "documents_purge_at", None),
            created_at=getattr(app_model, "created_at", None) or datetime.now(timezone.utc),
            reviewed_at=app_model.reviewed_at,
            reviewed_by=app_model.reviewed_by,
            documents=doc_responses,
        )
