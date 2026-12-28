from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_db
from app.models.user import User
from app.schemas.institution import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    InstitutionActionRequest,
    InstitutionAdminResponse,
    InstitutionMemberResponse,
    InstitutionPublicResponse,
    InstitutionUpdateRequest,
    MemberVerificationUpdateRequest,
    UniversityCreate,
    UniversityResponse,
    UniversityUpdate,
)
from app.services.institution_service import InstitutionService

router = APIRouter()


# ==============================================================================
# 1. UNIVERSITIES (Admin)
# ==============================================================================

@router.get("/universities", response_model=List[UniversityResponse], summary="List all universities (Admin only)")
def admin_list_universities(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_list_universities(db=db)


@router.post(
    "/universities",
    response_model=UniversityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new university (Admin only)",
)
def admin_create_university(
    data: UniversityCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_create_university(
        db=db,
        admin_user=current_admin,
        data=data,
    )


@router.patch("/universities/{id}", response_model=UniversityResponse, summary="Update university details (Admin only)")
def admin_update_university(
    id: UUID,
    data: UniversityUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_update_university(
        db=db,
        admin_user=current_admin,
        university_id=id,
        data=data,
    )


# ==============================================================================
# 2. INSTITUTIONS (Admin)
# ==============================================================================

@router.get("/institutions", response_model=List[InstitutionAdminResponse], summary="List institutions with status filter & search (Admin only)")
def admin_list_institutions(
    status: Optional[str] = Query(None, description="Filter by status: PENDING, VERIFIED, SUSPENDED, ALL"),
    q: Optional[str] = Query(None, description="Search query matching institution name, city, or state"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_list_institutions(
        db=db,
        status_filter=status,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.post("/institutions/{id}/approve", response_model=InstitutionPublicResponse, summary="Approve pending institution request (Admin only)")
def admin_approve_institution(
    id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_approve_institution(
        db=db,
        admin_user=current_admin,
        institution_id=id,
    )


@router.post("/institutions/{id}/reject", summary="Reject pending institution request (Admin only)")
def admin_reject_institution(
    id: UUID,
    data: Optional[InstitutionActionRequest] = None,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    reason = data.reason if data else None
    return InstitutionService.admin_reject_institution(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        reason=reason,
    )


@router.post("/institutions/{id}/suspend", summary="Suspend institution (Admin only)")
def admin_suspend_institution(
    id: UUID,
    data: Optional[InstitutionActionRequest] = None,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    reason = data.reason if data else None
    return InstitutionService.admin_suspend_institution(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        reason=reason,
    )


@router.post("/institutions/{id}/reactivate", summary="Reactivate suspended institution (Admin only)")
def admin_reactivate_institution(
    id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_reactivate_institution(
        db=db,
        admin_user=current_admin,
        institution_id=id,
    )


@router.patch("/institutions/{id}", response_model=InstitutionPublicResponse, summary="Correct/update institution details (Admin only)")
def admin_update_institution(
    id: UUID,
    data: InstitutionUpdateRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_update_institution(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        data=data,
    )


# ==============================================================================
# 3. DEPARTMENTS (Admin)
# ==============================================================================

@router.post(
    "/institutions/{id}/departments",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add department to institution (Admin only)",
)
def admin_create_department(
    id: UUID,
    data: DepartmentCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_create_department(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        data=data,
    )


@router.patch(
    "/institutions/{id}/departments/{dept_id}",
    response_model=DepartmentResponse,
    summary="Update department in institution (Admin only)",
)
def admin_update_department(
    id: UUID,
    dept_id: UUID,
    data: DepartmentUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_update_department(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        dept_id=dept_id,
        data=data,
    )


@router.delete(
    "/institutions/{id}/departments/{dept_id}",
    summary="Delete department from institution (Admin only)",
)
def admin_delete_department(
    id: UUID,
    dept_id: UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_delete_department(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        dept_id=dept_id,
    )


# ==============================================================================
# 4. MEMBERS (Admin)
# ==============================================================================

@router.get(
    "/institutions/{id}/members",
    response_model=List[InstitutionMemberResponse],
    summary="List members of an institution (Admin only)",
)
def admin_list_members(
    id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_list_members(
        db=db,
        institution_id=id,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/institutions/{id}/members/{user_id}",
    response_model=InstitutionMemberResponse,
    summary="Update member verification status (Admin only)",
)
def admin_update_member_verification(
    id: UUID,
    user_id: UUID,
    data: MemberVerificationUpdateRequest,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return InstitutionService.admin_update_member_verification(
        db=db,
        admin_user=current_admin,
        institution_id=id,
        user_id=user_id,
        data=data,
    )

