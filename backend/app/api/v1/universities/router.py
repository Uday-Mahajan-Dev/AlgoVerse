from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.institution import UniversityResponse
from app.services.institution_service import InstitutionService

router = APIRouter()


@router.get("", response_model=List[UniversityResponse])
def list_universities(
    q: Optional[str] = Query(None, description="Search query for university name or city"),
    db: Session = Depends(get_db),
):
    """List verified universities."""
    return InstitutionService.get_universities(db=db, query=q)

