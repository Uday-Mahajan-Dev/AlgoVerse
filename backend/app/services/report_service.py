import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.admin_audit_log import AdminAuditLog
from app.models.custom_problem import CustomProblem
from app.models.notification import Notification
from app.models.quiz import Quiz
from app.models.refresh_token import RefreshToken
from app.models.report import Report
from app.models.team import Team
from app.models.team_announcement import TeamAnnouncement
from app.models.user import User
from app.schemas.report import (
    ReportCreate,
    ReportRejectRequest,
    ReportResolveRequest,
    ReportResponse,
)
from app.services.notification_service import NotificationService


class ReportService:

    @classmethod
    def create_report(
        cls, db: Session, reporter_id: uuid.UUID, data: ReportCreate
    ) -> ReportResponse:
        now = datetime.now(timezone.utc)
        one_day_ago = now - timedelta(days=1)

        # 1. Rate limit: 10 reports per user per 24 hours
        daily_count = (
            db.scalar(
                select(func.count(Report.id)).where(
                    Report.reporter_id == reporter_id,
                    Report.created_at >= one_day_ago,
                )
            )
            or 0
        )
        if daily_count >= 10:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded: Maximum 10 reports per 24 hours.",
            )

        # 2. One open report per reporter per target
        existing_open = db.scalar(
            select(Report).where(
                Report.reporter_id == reporter_id,
                Report.target_type == data.target_type.upper(),
                Report.target_id == data.target_id,
                Report.status.in_(["PENDING", "UNDER_REVIEW"]),
            )
        )
        if existing_open:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You already have an open report for this item.",
            )

        report = Report(
            reporter_id=reporter_id,
            target_type=data.target_type.upper(),
            target_id=data.target_id,
            category=data.category.upper(),
            description=data.description.strip(),
            status="PENDING",
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        return cls._build_response(db, report)

    @classmethod
    def list_reports(
        cls,
        db: Session,
        status_filter: Optional[str] = None,
        category: Optional[str] = None,
        target_type: Optional[str] = None,
    ) -> List[ReportResponse]:
        query = select(Report)
        if status_filter:
            query = query.where(Report.status == status_filter.upper())
        if category:
            query = query.where(Report.category == category.upper())
        if target_type:
            query = query.where(Report.target_type == target_type.upper())

        reports = db.scalars(query.order_by(Report.created_at.desc())).all()
        return [cls._build_response(db, r) for r in reports]

    @classmethod
    def review_report(
        cls, db: Session, report_id: uuid.UUID, admin_id: uuid.UUID
    ) -> ReportResponse:
        report = db.scalar(select(Report).where(Report.id == report_id))
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found."
            )
        report.status = "UNDER_REVIEW"
        db.commit()
        db.refresh(report)
        return cls._build_response(db, report)

    @classmethod
    def resolve_report(
        cls,
        db: Session,
        report_id: uuid.UUID,
        admin_id: uuid.UUID,
        data: ReportResolveRequest,
    ) -> ReportResponse:
        report = db.scalar(select(Report).where(Report.id == report_id))
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found."
            )

        now = datetime.now(timezone.utc)
        action = data.action.upper()
        report.status = "RESOLVED"
        report.admin_action = action
        report.admin_notes = data.admin_notes
        report.resolved_by = admin_id
        report.resolved_at = now

        target_user_id: Optional[uuid.UUID] = None

        # Execute moderation action on target
        if report.target_type == "PROBLEM":
            prob = db.scalar(select(CustomProblem).where(CustomProblem.id == report.target_id))
            if prob:
                target_user_id = prob.teacher_id
                if action == "HIDE":
                    prob.is_hidden = True
                elif action == "RESTORE":
                    prob.is_hidden = False
                elif action == "REMOVE":
                    prob.is_published = False

        elif report.target_type == "QUIZ":
            qz = db.scalar(select(Quiz).where(Quiz.id == report.target_id))
            if qz:
                target_user_id = qz.teacher_id
                if action == "HIDE":
                    qz.is_hidden = True
                elif action == "RESTORE":
                    qz.is_hidden = False
                elif action == "REMOVE":
                    qz.is_published = False

        elif report.target_type == "TEAM":
            tm = db.scalar(select(Team).where(Team.id == report.target_id))
            if tm:
                target_user_id = tm.teacher_id
                if action == "HIDE":
                    tm.is_hidden = True
                elif action == "RESTORE":
                    tm.is_hidden = False
                elif action == "REMOVE":
                    tm.is_active = False

        elif report.target_type == "ANNOUNCEMENT":
            ann = db.scalar(select(TeamAnnouncement).where(TeamAnnouncement.id == report.target_id))
            if ann:
                target_user_id = ann.teacher_id

        elif report.target_type in ("USER", "FACULTY"):
            target_user_id = report.target_id

        # Actions on user (WARN or SUSPEND)
        if target_user_id:
            target_user = db.scalar(select(User).where(User.id == target_user_id))
            if target_user:
                if action == "WARN":
                    NotificationService.create_notification(
                        db=db,
                        user_id=target_user_id,
                        title="Moderation Notice",
                        message=f"Notice regarding your content: {data.admin_notes or 'Please adhere to platform community guidelines.'}",
                        type="SYSTEM",
                    )
                elif action == "SUSPEND":
                    role_name = getattr(target_user.role, "name", None) or getattr(target_user, "role", None)
                    if role_name == "ADMIN":
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Administrators cannot be suspended.",
                        )
                    days = data.suspension_days or 7
                    target_user.status = "SUSPENDED"
                    target_user.suspended_until = now + timedelta(days=days)
                    target_user.suspension_reason = data.admin_notes or "Account suspended by moderation team."
                    # Revoke refresh tokens
                    db.query(RefreshToken).filter(RefreshToken.user_id == target_user_id).delete()

        # Notify reporter
        NotificationService.create_notification(
            db=db,
            user_id=report.reporter_id,
            title="Report Resolved",
            message="Thank you for helping keep AlgoVerse safe. Your report has been reviewed and resolved by our moderation team.",
            type="SYSTEM",
        )

        # Audit log
        db.add(
            AdminAuditLog(
                admin_id=admin_id,
                action="RESOLVE_REPORT",
                target_type="report",
                target_id=str(report.id),
                details={"reason": f"Action: {action}. Notes: {data.admin_notes or ''}"},
            )
        )
        db.commit()
        db.refresh(report)

        return cls._build_response(db, report)

    @classmethod
    def reject_report(
        cls,
        db: Session,
        report_id: uuid.UUID,
        admin_id: uuid.UUID,
        data: ReportRejectRequest,
    ) -> ReportResponse:
        report = db.scalar(select(Report).where(Report.id == report_id))
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Report not found."
            )

        now = datetime.now(timezone.utc)
        report.status = "REJECTED"
        report.admin_notes = data.admin_notes
        report.resolved_by = admin_id
        report.resolved_at = now

        NotificationService.create_notification(
            db=db,
            user_id=report.reporter_id,
            title="Report Update",
            message=f"Your report was reviewed: {data.admin_notes or 'No violation was found at this time.'}",
            type="SYSTEM",
        )

        db.add(
            AdminAuditLog(
                admin_id=admin_id,
                action="REJECT_REPORT",
                target_type="report",
                target_id=str(report.id),
                details={"reason": f"Rejected: {data.admin_notes or 'No action needed'}"},
            )
        )
        db.commit()
        db.refresh(report)

        return cls._build_response(db, report)

    @classmethod
    def _build_response(cls, db: Session, r: Report) -> ReportResponse:
        rep_user = db.scalar(select(User).where(User.id == r.reporter_id))
        rep_name = f"{rep_user.first_name or ''} {rep_user.last_name or ''}".strip() or rep_user.username if rep_user else "Reporter"

        title = None
        if r.target_type == "PROBLEM":
            p = db.scalar(select(CustomProblem.title).where(CustomProblem.id == r.target_id))
            title = p
        elif r.target_type == "QUIZ":
            q = db.scalar(select(Quiz.title).where(Quiz.id == r.target_id))
            title = q
        elif r.target_type == "TEAM":
            t = db.scalar(select(Team.name).where(Team.id == r.target_id))
            title = t
        elif r.target_type == "ANNOUNCEMENT":
            a = db.scalar(select(TeamAnnouncement.title).where(TeamAnnouncement.id == r.target_id))
            title = a
        elif r.target_type in ("USER", "FACULTY"):
            u = db.scalar(select(User).where(User.id == r.target_id))
            if u:
                title = f"{u.first_name or ''} {u.last_name or ''}".strip() or u.username

        return ReportResponse(
            id=r.id,
            reporter_id=r.reporter_id,
            reporter_name=rep_name,
            target_type=r.target_type,
            target_id=r.target_id,
            target_title=title,
            category=r.category,
            description=r.description,
            status=r.status,
            admin_action=r.admin_action,
            admin_notes=r.admin_notes,
            resolved_by=r.resolved_by,
            resolved_at=r.resolved_at,
            created_at=r.created_at,
        )
