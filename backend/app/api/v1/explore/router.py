import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.explore import ExplorePublicContentResponse
from app.services.explore_service import ExploreService

router = APIRouter()


@router.get(
    "/public-content",
    response_model=ExplorePublicContentResponse,
    summary="Explore public problems and quizzes",
)
def get_public_content(
    q: Optional[str] = Query(None, description="Search keyword"),
    institution_id: Optional[uuid.UUID] = Query(None, description="Filter by institution"),
    content_type: Optional[str] = Query("all", description="'all', 'problems', or 'quizzes'"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExploreService.get_public_content(
        db=db,
        q=q,
        institution_id=institution_id,
        content_type=content_type,
    )

