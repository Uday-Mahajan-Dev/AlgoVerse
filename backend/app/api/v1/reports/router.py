from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.report import ReportCreate, ReportResponse
from app.services.report_service import ReportService

router = APIRouter(tags=["Reports"])


@router.post("", response_model=ReportResponse, summary="Submit a moderation report")
def submit_report(
    data: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ReportService.create_report(
        db=db,
        reporter_id=current_user.id,
        data=data,
    )

