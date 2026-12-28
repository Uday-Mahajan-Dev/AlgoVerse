from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_db
from app.models.user import User
from app.schemas.admin_dashboard import (
    AdminAuditLogItem,
    AdminDashboardStatsResponse,
    AdminEducatorListItem,
    AdminOverviewResponse,
    AdminProfileResponse,
    AdminUserDetailResponse,
    AdminUserListItem,
    AdminUserSuspendRequest,
    AdminUserBanRequest,
    FacultyDetailResponse,
    FacultyRemoveRequest,
    FacultyRemoveResponse,
    PaginatedResponse,
)
from app.schemas.admin_educator import (
    EducatorVerificationActionResponse,
    PendingEducatorResponse,
)
from app.schemas.educator_application import (
    DocumentSignedUrlResponse,
    EducatorApplicationRejectRequest,
    EducatorApplicationRequestInfo,
    EducatorApplicationResponse,
    MaintenancePurgeResponse,
)
from app.schemas.report import (
    ReportRejectRequest,
    ReportResolveRequest,
    ReportResponse,
)
from app.services.admin_dashboard_service import AdminDashboardService
from app.services.admin_educator_service import AdminEducatorService
from app.services.educator_application_service import EducatorApplicationService
from app.services.report_service import ReportService
from app.api.v1.admin.teacher_invitations import router as teacher_invitations_router
from app.api.v1.admin.institutions_router import router as admin_institutions_router

router = APIRouter(
    tags=["Admin"],
)

router.include_router(teacher_invitations_router)
router.include_router(admin_institutions_router)


# ============================================================
# 1. OVERVIEW & ADMIN PROFILE
# ============================================================


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    summary="Get aggregated dashboard KPI metrics (Admin only)",
)
def get_admin_overview(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_overview(db=db)


@router.get(
    "/dashboard/stats",
    response_model=AdminDashboardStatsResponse,
    summary="Get extended dashboard KPI stats (Admin only)",
)
def get_dashboard_stats(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_dashboard_stats(db=db)


@router.get(
    "/me",
    response_model=AdminProfileResponse,
    summary="Get admin profile with current month action metrics (Admin only)",
)
def get_admin_profile(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_admin_profile(db=db, admin_user=current_admin)


# ============================================================
# 2. EDUCATOR APPLICATIONS
# ============================================================


@router.get(
    "/educator-applications",
    response_model=PaginatedResponse[EducatorApplicationResponse],
    summary="List educator applications with search, status filtering, and pagination (Admin only)",
)
def list_educator_applications(
    status: str | None = Query(default="PENDING", description="Filter by status: PENDING, APPROVED, REJECTED, or ALL"),
    q: str | None = Query(default=None, description="Search query matching name, email, institution (min 2 chars)"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.list_educator_applications(
        db=db,
        status_filter=status,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/educator-applications/{application_id}/approve",
    response_model=EducatorApplicationResponse,
    summary="Approve an educator application (Admin only)",
)
def approve_educator_application(
    application_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.approve_application(
        db=db,
        application_id=application_id,
        admin_user=current_admin,
    )


@router.post(
    "/educator-applications/{application_id}/reject",
    response_model=EducatorApplicationResponse,
    summary="Reject an educator application (Admin only)",
)
def reject_educator_application(
    application_id: UUID,
    request: EducatorApplicationRejectRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.reject_application(
        db=db,
        application_id=application_id,
        admin_user=current_admin,
        admin_note=request.admin_note,
    )


@router.post(
    "/educator-applications/{application_id}/request-info",
    response_model=EducatorApplicationResponse,
    summary="Request more information from applicant (Admin only)",
)
def request_info_on_educator_application(
    application_id: UUID,
    request: EducatorApplicationRequestInfo,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.request_more_info(
        db=db,
        application_id=application_id,
        admin_user=current_admin,
        message=request.message,
    )


@router.get(
    "/educator-applications/{application_id}/documents/{document_id}/url",
    response_model=DocumentSignedUrlResponse,
    summary="Get 5-minute signed URL to view educator application document (Admin only)",
)
def get_educator_document_signed_url(
    application_id: UUID,
    document_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.get_document_signed_url(
        db=db,
        application_id=application_id,
        document_id=document_id,
        admin_user=current_admin,
    )


@router.post(
    "/maintenance/purge-documents",
    response_model=MaintenancePurgeResponse,
    summary="Purge documents for applications reviewed > 30 days ago (Admin only)",
)
def purge_expired_documents(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    purged = EducatorApplicationService.purge_expired_documents(db=db)
    return MaintenancePurgeResponse(
        purged_count=purged,
        message=f"Successfully purged {purged} expired educator document(s).",
    )


# ============================================================
# 3. FACULTY / EDUCATORS MANAGEMENT
# ============================================================


@router.get(
    "/educators",
    response_model=PaginatedResponse[AdminEducatorListItem],
    summary="List educators with status filtering, search, sorting, and pagination (Admin only)",
)
def list_educators(
    status: str | None = Query(default="all", description="Filter by status: verified, pending, revoked, removed, all"),
    q: str | None = Query(default=None, description="Search query matching name, email, institution (min 2 chars)"),
    sort: str | None = Query(default="newest", description="Sort by: newest, name, mentees"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.list_educators(
        db=db,
        status_filter=status,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/educators/pending",
    response_model=list[PendingEducatorResponse],
    summary="List all pending educators awaiting verification (Admin only - legacy support)",
)
def get_pending_educators(
    include_all: bool = Query(default=False, description="Include all educators, not just pending"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminEducatorService.get_pending_educators(
        db=db,
        include_all=include_all,
    )


@router.post(
    "/educators/{educator_id}/verify",
    response_model=EducatorVerificationActionResponse,
    summary="Verify an educator account (Admin only)",
)
def verify_educator(
    educator_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminEducatorService.set_educator_verification(
        db=db,
        educator_id=educator_id,
        is_verified=True,
        admin_user=current_admin,
    )


@router.post(
    "/educators/{educator_id}/revoke",
    response_model=EducatorVerificationActionResponse,
    summary="Revoke an educator verification (Admin only)",
)
def revoke_educator(
    educator_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminEducatorService.set_educator_verification(
        db=db,
        educator_id=educator_id,
        is_verified=False,
        admin_user=current_admin,
    )


@router.get(
    "/educators/{teacher_id}",
    response_model=FacultyDetailResponse,
    summary="Get full faculty profile and review history (Admin only)",
)
def get_faculty_detail(
    teacher_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_faculty_detail(
        db=db,
        teacher_id=teacher_id,
    )


@router.get(
    "/educators/{teacher_id}/documents/{doc_id}/url",
    response_model=DocumentSignedUrlResponse,
    summary="Get 5-minute signed URL for faculty verification document (Admin only)",
)
def get_faculty_document_url(
    teacher_id: UUID,
    doc_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_faculty_document_url(
        db=db,
        teacher_id=teacher_id,
        doc_id=doc_id,
        admin_user=current_admin,
    )


@router.post(
    "/educators/{teacher_id}/remove",
    response_model=FacultyRemoveResponse,
    summary="Remove faculty member and revert role to student (Admin only)",
)
def remove_faculty(
    teacher_id: UUID,
    request: FacultyRemoveRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.remove_faculty(
        db=db,
        teacher_id=teacher_id,
        reason=request.reason,
        admin_user=current_admin,
    )


@router.delete(
    "/educators/{teacher_id}",
    response_model=FacultyRemoveResponse,
    summary="Remove faculty member and revert role to student (DELETE alias)",
    include_in_schema=False,
)
def delete_faculty(
    teacher_id: UUID,
    reason: str | None = Query(default=None),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.remove_faculty(
        db=db,
        teacher_id=teacher_id,
        reason=reason or "Removed by admin",
        admin_user=current_admin,
    )


# ============================================================
# ============================================================
# 4. USERS DIRECTORY & MODERATION
# ============================================================


@router.get(
    "/users",
    response_model=PaginatedResponse[AdminUserListItem],
    summary="List platform users with role filter, search, and pagination (Admin only)",
)
def list_users(
    role: str | None = Query(default=None, description="Filter by role name (STUDENT, TEACHER, ADMIN)"),
    status: str | None = Query(default=None, description="Filter by status (ACTIVE, SUSPENDED, BANNED)"),
    institution_id: UUID | None = Query(default=None, description="Filter by institution"),
    q: str | None = Query(default=None, description="Search query matching name, email, username (min 2 chars)"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.list_users(
        db=db,
        role_filter=role,
        status_filter=status,
        institution_id=institution_id,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminUserDetailResponse,
    summary="Get user details with audit history and report count (Admin only)",
)
def get_user_detail(
    user_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_user_detail(db=db, user_id=user_id)


@router.post(
    "/users/{user_id}/suspend",
    response_model=AdminUserDetailResponse,
    summary="Suspend a user account (Admin only)",
)
def suspend_user(
    user_id: UUID,
    request: AdminUserSuspendRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.suspend_user(
        db=db,
        user_id=user_id,
        admin_id=current_admin.id,
        reason=request.reason,
        suspended_until=request.suspended_until,
    )


@router.post(
    "/users/{user_id}/reactivate",
    response_model=AdminUserDetailResponse,
    summary="Reactivate a suspended or banned user account (Admin only)",
)
def reactivate_user(
    user_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.reactivate_user(
        db=db,
        user_id=user_id,
        admin_id=current_admin.id,
    )


@router.post(
    "/users/{user_id}/ban",
    response_model=AdminUserDetailResponse,
    summary="Permanently ban a user account (Admin only)",
)
def ban_user(
    user_id: UUID,
    request: AdminUserBanRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.ban_user(
        db=db,
        user_id=user_id,
        admin_id=current_admin.id,
        reason=request.reason,
    )


# ============================================================
# 5. MODERATION REPORTS
# ============================================================


@router.get(
    "/reports",
    response_model=list[ReportResponse],
    summary="List moderation reports with filters (Admin only)",
)
def list_reports(
    status: str | None = Query(default=None, description="Filter by status (PENDING, UNDER_REVIEW, RESOLVED, REJECTED)"),
    category: str | None = Query(default=None, description="Filter by category"),
    target_type: str | None = Query(default=None, description="Filter by target type"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return ReportService.list_reports(
        db=db,
        status_filter=status,
        category=category,
        target_type=target_type,
    )


@router.post(
    "/reports/{report_id}/review",
    response_model=ReportResponse,
    summary="Mark report as UNDER_REVIEW (Admin only)",
)
def review_report(
    report_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return ReportService.review_report(
        db=db,
        report_id=report_id,
        admin_id=current_admin.id,
    )


@router.post(
    "/reports/{report_id}/resolve",
    response_model=ReportResponse,
    summary="Resolve report with moderation action (Admin only)",
)
def resolve_report(
    report_id: UUID,
    request: ReportResolveRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return ReportService.resolve_report(
        db=db,
        report_id=report_id,
        admin_id=current_admin.id,
        data=request,
    )


@router.post(
    "/reports/{report_id}/reject",
    response_model=ReportResponse,
    summary="Reject report as no violation (Admin only)",
)
def reject_report(
    report_id: UUID,
    request: ReportRejectRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return ReportService.reject_report(
        db=db,
        report_id=report_id,
        admin_id=current_admin.id,
        data=request,
    )


# ============================================================
# 6. AUDIT LOG
# ============================================================


@router.get(
    "/audit-log",
    response_model=PaginatedResponse[AdminAuditLogItem],
    summary="List admin audit trail entries (newest first, paginated) (Admin only)",
)
def get_audit_log(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return AdminDashboardService.get_audit_log(
        db=db,
        page=page,
        page_size=page_size,
    )
