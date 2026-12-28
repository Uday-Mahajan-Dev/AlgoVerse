from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.institution import (
    InstitutionCreateRequest,
    InstitutionPublicResponse,
)
from app.services.institution_service import InstitutionService

router = APIRouter()


@router.get("", response_model=List[InstitutionPublicResponse])
def list_institutions(
    q: Optional[str] = Query(None, description="Search query for institution name, city, or state"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List verified institutions matching query (for college pickers)."""
    return InstitutionService.get_institutions(
        db=db,
        query=q,
        page=page,
        page_size=page_size,
    )


@router.get("/{id}", response_model=InstitutionPublicResponse)
def get_institution_public_profile(
    id: UUID,
    db: Session = Depends(get_db),
):
    """Get public profile of an institution."""
    return InstitutionService.get_institution_by_id(db=db, institution_id=id)


@router.post(
    "/requests",
    response_model=InstitutionPublicResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_new_institution(
    data: InstitutionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit a request for a new institution (pending admin approval)."""
    return InstitutionService.submit_institution_request(
        db=db,
        user=current_user,
        data=data,
    )

