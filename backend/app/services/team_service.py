import logging
import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.mentorship_request import MentorshipRequest
from app.models.notification import Notification
from app.models.student_teacher import StudentTeacher
from app.models.teacher_profile import TeacherProfile
from app.models.team import Team
from app.models.team_announcement import TeamAnnouncement
from app.models.team_join_request import TeamJoinRequest
from app.models.team_member import TeamMember
from app.models.user import User
from app.schemas.team import (
    TeamAnnouncementCreate,
    TeamAnnouncementResponse,
    TeamCreateRequest,
    TeamDetailResponse,
    TeamDiscoverItemResponse,
    TeamJoinedItemResponse,
    TeamListItemResponse,
    TeamMemberResponse,
    TeamPendingRequestResponse,
    TeamUpdateRequest,
)
from app.services.badge_service import BadgeService
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

# 30 non-ambiguous uppercase characters (omits 0, 1, I, O, L)
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class TeamService:

    @classmethod
    def generate_unique_code(cls, db: Session) -> str:
        for _ in range(30):
            candidate = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
            team_exists = db.scalar(
                select(Team.id).where(func.upper(Team.class_code) == candidate)
            )
            profile_exists = db.scalar(
                select(TeacherProfile.id).where(
                    func.upper(TeacherProfile.class_code) == candidate
                )
            )
            if not team_exists and not profile_exists:
                return candidate
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate a unique team class code. Please try again.",
        )

    @classmethod
    def _verify_active_faculty(cls, db: Session, teacher_id: uuid.UUID) -> TeacherProfile:
        profile = db.scalar(
            select(TeacherProfile).where(TeacherProfile.user_id == teacher_id)
        )
        if (
            not profile
            or not profile.is_verified
            or getattr(profile, "status", None) in ("REMOVED", "REVOKED")
            or not getattr(profile, "is_class_active", True)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only verified, active faculty can perform this action.",
            )
        return profile

    @classmethod
    def _get_teacher_display_name(cls, teacher_user: Optional[User]) -> str:
        if not teacher_user:
            return "Educator"
        parts = [p for p in [teacher_user.first_name, teacher_user.last_name] if p]
        return " ".join(parts) if parts else teacher_user.username

    @classmethod
    def _build_detail_response(cls, db: Session, team: Team) -> TeamDetailResponse:
        teacher_user = db.scalar(select(User).where(User.id == team.teacher_id))
        teacher_name = cls._get_teacher_display_name(teacher_user)

        # Active members
        member_rows = db.execute(
            select(TeamMember, User)
            .join(User, TeamMember.student_id == User.id)
            .where(TeamMember.team_id == team.id, TeamMember.status == "ACTIVE")
            .order_by(TeamMember.joined_at.desc())
        ).all()

        members = [
            TeamMemberResponse(
                id=m.id,
                student_id=m.student_id,
                student_name=cls._get_teacher_display_name(u),
                student_email=u.email,
                joined_at=m.joined_at,
                status=m.status,
            )
            for m, u in member_rows
        ]

        # Pending requests (for private teams)
        pending_requests: List[TeamPendingRequestResponse] = []
        if team.visibility == "PRIVATE":
            req_rows = db.execute(
                select(TeamJoinRequest, User)
                .join(User, TeamJoinRequest.user_id == User.id)
                .where(
                    TeamJoinRequest.team_id == team.id,
                    TeamJoinRequest.status == "PENDING",
                )
                .order_by(TeamJoinRequest.created_at.desc())
            ).all()

            pending_requests = [
                TeamPendingRequestResponse(
                    request_id=r.id,
                    student_id=r.user_id,
                    student_name=cls._get_teacher_display_name(u),
                    student_email=u.email,
                    message=r.note,
                    created_at=r.created_at,
                )
                for r, u in req_rows
            ]

        # Announcements
        ann_rows = db.execute(
            select(TeamAnnouncement, User)
            .join(User, TeamAnnouncement.teacher_id == User.id)
            .where(TeamAnnouncement.team_id == team.id)
            .order_by(TeamAnnouncement.created_at.desc())
        ).all()

        announcements = [
            TeamAnnouncementResponse(
                id=a.id,
                team_id=a.team_id,
                teacher_id=a.teacher_id,
                teacher_name=cls._get_teacher_display_name(u),
                title=a.title,
                message=a.message,
                created_at=a.created_at,
            )
            for a, u in ann_rows
        ]

        inst_name = None
        if team.institution_id:
            inst = db.scalar(select(Institution).where(Institution.id == team.institution_id))
            if inst:
                inst_name = inst.name

        return TeamDetailResponse(
            id=team.id,
            teacher_id=team.teacher_id,
            teacher_name=teacher_name,
            name=team.name,
            description=team.description,
            subject=team.subject,
            visibility=team.visibility,
            class_code=team.class_code or team.team_code,
            team_code=team.team_code or team.class_code,
            institution_id=team.institution_id,
            institution_name=inst_name,
            capacity=team.capacity,
            accepting_requests=team.accepting_requests,
            is_active=team.is_active,
            member_count=len(members),
            members=members,
            pending_requests=pending_requests,
            announcements=announcements,
            created_at=team.created_at,
            updated_at=team.updated_at,
        )

    @classmethod
    def create_team(
        cls, db: Session, teacher_id: uuid.UUID, req: TeamCreateRequest
    ) -> TeamDetailResponse:
        cls._verify_active_faculty(db, teacher_id)

        active_count = (
            db.scalar(
                select(func.count(Team.id)).where(
                    Team.teacher_id == teacher_id, Team.is_active.is_(True)
                )
            )
            or 0
        )
        if active_count >= 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum limit of 10 active teams per faculty reached.",
            )

        class_code: Optional[str] = None
        capacity: Optional[int] = None
        if req.visibility == "PRIVATE":
            class_code = cls.generate_unique_code(db)
            capacity = req.capacity or 100
        else:
            class_code = None
            capacity = None

        institution_id = req.institution_id
        if not institution_id:
            fac_member = db.scalar(
                select(InstitutionMember).where(
                    InstitutionMember.user_id == teacher_id,
                    InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                )
            )
            if fac_member:
                institution_id = fac_member.institution_id

        team = Team(
            teacher_id=teacher_id,
            name=req.name,
            description=req.description,
            subject=req.subject,
            visibility=req.visibility,
            class_code=class_code,
            team_code=class_code,
            institution_id=institution_id,
            capacity=capacity,
            accepting_requests=True,
            is_active=True,
        )
        db.add(team)
        db.commit()
        db.refresh(team)

        return cls._build_detail_response(db, team)

    @classmethod
    def get_my_teams(
        cls, db: Session, teacher_id: uuid.UUID
    ) -> List[TeamListItemResponse]:
        teams = db.scalars(
            select(Team)
            .where(Team.teacher_id == teacher_id)
            .order_by(Team.created_at.desc())
        ).all()

        results: List[TeamListItemResponse] = []
        for team in teams:
            member_count = (
                db.scalar(
                    select(func.count(TeamMember.id)).where(
                        TeamMember.team_id == team.id,
                        TeamMember.status == "ACTIVE",
                    )
                )
                or 0
            )
            pending_count = (
                db.scalar(
                    select(func.count(MentorshipRequest.id)).where(
                        MentorshipRequest.team_id == team.id,
                        MentorshipRequest.status == "PENDING",
                    )
                )
                or 0
            )
            results.append(
                TeamListItemResponse(
                    id=team.id,
                    name=team.name,
                    description=team.description,
                    subject=team.subject,
                    visibility=team.visibility,
                    class_code=team.class_code,
                    capacity=team.capacity,
                    accepting_requests=team.accepting_requests,
                    is_active=team.is_active,
                    member_count=member_count,
                    pending_requests_count=pending_count,
                    created_at=team.created_at,
                )
            )
        return results

    @classmethod
    def get_team_detail(
        cls, db: Session, team_id: uuid.UUID, user_id: uuid.UUID
    ) -> TeamDetailResponse:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )
        return cls._build_detail_response(db, team)

    @classmethod
    def update_team(
        cls,
        db: Session,
        team_id: uuid.UUID,
        user_id: uuid.UUID,
        req: TeamUpdateRequest,
    ) -> TeamDetailResponse:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )

        if req.name is not None:
            team.name = req.name
        if req.description is not None:
            team.description = req.description
        if req.subject is not None:
            team.subject = req.subject
        if req.capacity is not None:
            if team.visibility != "PRIVATE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Capacity can only be configured for private teams.",
                )
            team.capacity = req.capacity
        if req.accepting_requests is not None:
            team.accepting_requests = req.accepting_requests

        db.commit()
        db.refresh(team)
        return cls._build_detail_response(db, team)

    @classmethod
    def regenerate_class_code(
        cls, db: Session, team_id: uuid.UUID, user_id: uuid.UUID
    ) -> TeamDetailResponse:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )
        if team.visibility != "PRIVATE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only private teams have a class code.",
            )

        new_code = cls.generate_unique_code(db)
        team.class_code = new_code
        team.team_code = new_code
        db.commit()
        db.refresh(team)
        return cls._build_detail_response(db, team)

    @classmethod
    def archive_team(
        cls, db: Session, team_id: uuid.UUID, user_id: uuid.UUID
    ) -> TeamDetailResponse:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )

        team.is_active = False

        # Notify active members of archiving
        active_student_ids = db.scalars(
            select(TeamMember.student_id).where(
                TeamMember.team_id == team_id,
                TeamMember.status == "ACTIVE",
            )
        ).all()
        if active_student_ids:
            NotificationService.create_notifications_bulk(
                db=db,
                user_ids=list(active_student_ids),
                title=f"Team Archived: {team.name}",
                message=f"Team '{team.name}' has been archived by the faculty.",
                type="SYSTEM",
            )

        db.commit()
        db.refresh(team)
        return cls._build_detail_response(db, team)

    @classmethod
    def approve_join_request(
        cls,
        db: Session,
        team_id: uuid.UUID,
        request_id: uuid.UUID,
        teacher_id: uuid.UUID,
    ) -> Dict[str, Any]:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != teacher_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )

        # Look up in TeamJoinRequest (notification group request)
        req = db.scalar(
            select(TeamJoinRequest).where(
                TeamJoinRequest.id == request_id,
                TeamJoinRequest.team_id == team_id,
            )
        )
        if not req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Join request not found for this team.",
            )
        if req.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot approve request: Status is already {req.status}.",
            )

        # Check capacity
        current_members = (
            db.scalar(
                select(func.count(TeamMember.id)).where(
                    TeamMember.team_id == team_id,
                    TeamMember.status == "ACTIVE",
                )
            )
            or 0
        )
        if team.capacity and current_members >= team.capacity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot approve request: Team has reached maximum capacity ({current_members}/{team.capacity}).",
            )

        now = datetime.now(timezone.utc)
        req.status = "APPROVED"
        req.decided_at = now
        req.decided_by = teacher_id

        # Insert or reactivate TeamMember
        member = db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == req.user_id,
            )
        )
        if member:
            member.status = "ACTIVE"
            member.joined_at = now
        else:
            db.add(
                TeamMember(
                    team_id=team_id,
                    student_id=req.user_id,
                    status="ACTIVE",
                    joined_at=now,
                )
            )

        # CRITICAL: Team membership NEVER creates a mentee link (StudentTeacher row is NOT added).
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error("Failed to approve join request: %s", e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to approve request.",
            )

        NotificationService.create_notification(
            db=db,
            user_id=req.user_id,
            title=f"Joined {team.name}",
            message=f"Your request to join {team.name} has been approved.",
            type="SYSTEM",
        )

        return {
            "message": "Request approved successfully.",
            "request_id": str(req.id),
            "team_id": str(team.id),
            "student_id": str(req.user_id),
        }

    @classmethod
    def reject_join_request(
        cls,
        db: Session,
        team_id: uuid.UUID,
        request_id: uuid.UUID,
        teacher_id: uuid.UUID,
    ) -> Dict[str, Any]:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != teacher_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )

        req = db.scalar(
            select(TeamJoinRequest).where(
                TeamJoinRequest.id == request_id,
                TeamJoinRequest.team_id == team_id,
            )
        )
        if not req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Join request not found for this team.",
            )
        if req.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reject request: Status is already {req.status}.",
            )

        now = datetime.now(timezone.utc)
        req.status = "REJECTED"
        req.decided_at = now
        req.decided_by = teacher_id
        db.commit()

        NotificationService.create_notification(
            db=db,
            user_id=req.user_id,
            title=f"Request to join {team.name}",
            message=f"Your request to join {team.name} was not approved.",
            type="SYSTEM",
        )

        return {
            "message": "Request rejected.",
            "request_id": str(req.id),
        }

    @classmethod
    def remove_member(
        cls,
        db: Session,
        team_id: uuid.UUID,
        student_id: uuid.UUID,
        teacher_id: uuid.UUID,
    ) -> Dict[str, Any]:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != teacher_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )

        member = db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == student_id,
                TeamMember.status == "ACTIVE",
            )
        )
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active member not found in this team.",
            )

        member.status = "REMOVED"
        db.commit()

        NotificationService.create_notification(
            db=db,
            user_id=student_id,
            title=f"Removed from {team.name}",
            message=f"You have been removed from {team.name}.",
            type="SYSTEM",
        )

        return {"message": "Member removed successfully."}

    @classmethod
    def post_announcement(
        cls,
        db: Session,
        team_id: uuid.UUID,
        user_id: uuid.UUID,
        req: TeamAnnouncementCreate,
    ) -> TeamAnnouncementResponse:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if team.teacher_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You are not the owner of this team.",
            )
        if not team.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot post announcements to an archived team.",
            )

        day_ago = datetime.now(timezone.utc) - timedelta(hours=24)
        daily_count = (
            db.scalar(
                select(func.count(TeamAnnouncement.id)).where(
                    TeamAnnouncement.team_id == team_id,
                    TeamAnnouncement.created_at >= day_ago,
                )
            )
            or 0
        )
        if daily_count >= 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Rate limit exceeded: Maximum 20 announcements per team per 24 hours.",
            )

        announcement = TeamAnnouncement(
            team_id=team_id,
            teacher_id=user_id,
            title=req.title,
            message=req.message,
        )
        db.add(announcement)
        db.commit()
        db.refresh(announcement)

        # Notify active members
        active_student_ids = db.scalars(
            select(TeamMember.student_id).where(
                TeamMember.team_id == team_id,
                TeamMember.status == "ACTIVE",
            )
        ).all()
        if active_student_ids:
            NotificationService.create_notifications_bulk(
                db=db,
                user_ids=list(active_student_ids),
                title=f"[{team.name}] {announcement.title}",
                message=announcement.message,
                type="ANNOUNCEMENT",
            )

        teacher_user = db.scalar(select(User).where(User.id == user_id))
        teacher_name = cls._get_teacher_display_name(teacher_user)

        return TeamAnnouncementResponse(
            id=announcement.id,
            team_id=announcement.team_id,
            teacher_id=announcement.teacher_id,
            teacher_name=teacher_name,
            title=announcement.title,
            message=announcement.message,
            created_at=announcement.created_at,
        )

    @classmethod
    def list_announcements(
        cls, db: Session, team_id: uuid.UUID, user_id: uuid.UUID
    ) -> List[TeamAnnouncementResponse]:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )

        # Must be owner OR active member
        is_owner = team.teacher_id == user_id
        is_active_member = bool(
            db.scalar(
                select(TeamMember.id).where(
                    TeamMember.team_id == team_id,
                    TeamMember.student_id == user_id,
                    TeamMember.status == "ACTIVE",
                )
            )
        )
        if not is_owner and not is_active_member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You must be the team owner or an active member.",
            )

        ann_rows = db.execute(
            select(TeamAnnouncement, User)
            .join(User, TeamAnnouncement.teacher_id == User.id)
            .where(TeamAnnouncement.team_id == team_id)
            .order_by(TeamAnnouncement.created_at.desc())
        ).all()

        return [
            TeamAnnouncementResponse(
                id=a.id,
                team_id=a.team_id,
                teacher_id=a.teacher_id,
                teacher_name=cls._get_teacher_display_name(u),
                title=a.title,
                message=a.message,
                created_at=a.created_at,
            )
            for a, u in ann_rows
        ]

    @classmethod
    def discover_public_teams(
        cls,
        db: Session,
        student_id: uuid.UUID,
        q: Optional[str] = None,
        subject: Optional[str] = None,
        institution_id: Optional[uuid.UUID] = None,
    ) -> List[TeamDiscoverItemResponse]:
        query = (
            select(Team, User, TeacherProfile, Institution)
            .join(User, Team.teacher_id == User.id)
            .outerjoin(TeacherProfile, TeacherProfile.user_id == User.id)
            .outerjoin(Institution, Team.institution_id == Institution.id)
            .where(Team.visibility == "PUBLIC", Team.is_active.is_(True))
        )

        if institution_id:
            query = query.where(Team.institution_id == institution_id)

        if q:
            clean_q = f"%{q.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(Team.name).like(clean_q),
                    func.lower(Team.description).like(clean_q),
                    func.lower(User.first_name).like(clean_q),
                    func.lower(User.last_name).like(clean_q),
                    func.lower(User.username).like(clean_q),
                    func.lower(Institution.name).like(clean_q),
                )
            )

        if subject:
            query = query.where(
                func.lower(Team.subject).like(f"%{subject.strip().lower()}%")
            )

        query = query.order_by(Team.created_at.desc())
        rows = db.execute(query).all()

        results: List[TeamDiscoverItemResponse] = []
        for team, teacher_user, teacher_prof, inst in rows:
            member_count = (
                db.scalar(
                    select(func.count(TeamMember.id)).where(
                        TeamMember.team_id == team.id,
                        TeamMember.status == "ACTIVE",
                    )
                )
                or 0
            )
            is_member = bool(
                db.scalar(
                    select(TeamMember.id).where(
                        TeamMember.team_id == team.id,
                        TeamMember.student_id == student_id,
                        TeamMember.status == "ACTIVE",
                    )
                )
            )
            inst_name = inst.name if inst else (teacher_prof.institution_name if teacher_prof else None)
            results.append(
                TeamDiscoverItemResponse(
                    id=team.id,
                    name=team.name,
                    description=team.description,
                    subject=team.subject,
                    teacher_id=team.teacher_id,
                    teacher_name=cls._get_teacher_display_name(teacher_user),
                    teacher_designation=teacher_prof.designation if teacher_prof else None,
                    institution_id=team.institution_id,
                    institution_name=inst_name,
                    member_count=member_count,
                    is_member=is_member,
                    created_at=team.created_at,
                )
            )
        return results

    @classmethod
    def join_public_team(
        cls, db: Session, team_id: uuid.UUID, student_id: uuid.UUID
    ) -> Dict[str, Any]:
        team = db.scalar(select(Team).where(Team.id == team_id))
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Team not found."
            )
        if not team.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This team is inactive or archived.",
            )
        if team.visibility != "PUBLIC":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot directly join a private team. Enter a class code instead.",
            )
        if team.teacher_id == student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot join your own team as a student.",
            )

        existing = db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == student_id,
            )
        )
        if existing and existing.status == "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You are already an active member of this team.",
            )

        now = datetime.now(timezone.utc)
        if existing:
            existing.status = "ACTIVE"
            existing.joined_at = now
        else:
            db.add(
                TeamMember(
                    team_id=team_id,
                    student_id=student_id,
                    status="ACTIVE",
                    joined_at=now,
                )
            )

        db.commit()
        return {
            "message": f"Successfully joined {team.name}.",
            "team_id": str(team.id),
        }

    @classmethod
    def join_by_code(
        cls,
        db: Session,
        student_id: uuid.UUID,
        code: str,
        message: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_code = code.strip().upper()

        # Find team by team_code or class_code
        team = db.scalar(
            select(Team).where(
                or_(
                    func.upper(Team.team_code) == clean_code,
                    func.upper(Team.class_code) == clean_code,
                )
            )
        )
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Team with code '{clean_code}' not found.",
            )

        if not team.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This team is no longer active.",
            )

        if not team.accepting_requests:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Team is currently not accepting new join requests.",
            )

        if team.teacher_id == student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot join your own team as a member.",
            )

        teacher_user = db.scalar(
            select(User).where(User.id == team.teacher_id, User.is_active.is_(True))
        )
        if not teacher_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Faculty account is inactive or not found.",
            )

        # Check capacity
        current_members = (
            db.scalar(
                select(func.count(TeamMember.id)).where(
                    TeamMember.team_id == team.id,
                    TeamMember.status == "ACTIVE",
                )
            )
            or 0
        )
        cap = team.capacity or 100
        if current_members >= cap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Team has reached maximum capacity ({current_members}/{cap} members). New requests are blocked.",
            )

        # Check if already active member
        is_active = db.scalar(
            select(TeamMember.id).where(
                TeamMember.team_id == team.id,
                TeamMember.student_id == student_id,
                TeamMember.status == "ACTIVE",
            )
        )
        if is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You are already an active member of this team.",
            )

        # Check pending request in TeamJoinRequest
        pending_request = db.scalar(
            select(TeamJoinRequest.id).where(
                TeamJoinRequest.team_id == team.id,
                TeamJoinRequest.user_id == student_id,
                TeamJoinRequest.status == "PENDING",
            )
        )
        if pending_request:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You already have a pending join request for this team.",
            )

        clean_message = message.strip() if message else None
        now = datetime.now(timezone.utc)
        new_request = TeamJoinRequest(
            team_id=team.id,
            user_id=student_id,
            note=clean_message,
            status="PENDING",
            created_at=now,
            updated_at=now,
        )
        db.add(new_request)
        db.commit()
        db.refresh(new_request)

        # Notify teacher owner
        student_user = db.scalar(select(User).where(User.id == student_id))
        s_name = cls._get_teacher_display_name(student_user)
        NotificationService.create_notification(
            db=db,
            user_id=team.teacher_id,
            title="New Team Join Request",
            message=f"{s_name} requested to join your team '{team.name}'.",
            type="SYSTEM",
        )

        teacher_name = cls._get_teacher_display_name(teacher_user)
        inst_name = None
        if team.institution_id:
            inst = db.scalar(select(Institution).where(Institution.id == team.institution_id))
            if inst:
                inst_name = inst.name

        return {
            "message": f"Join request submitted to {teacher_name}. Awaiting faculty approval.",
            "request_id": str(new_request.id),
            "team_id": str(team.id),
            "teacher_id": str(team.teacher_id),
            "teacher_name": teacher_name,
            "team_name": team.name,
            "institution_name": inst_name or "",
            "status": "PENDING",
        }

    @classmethod
    def leave_team(
        cls, db: Session, team_id: uuid.UUID, student_id: uuid.UUID
    ) -> Dict[str, Any]:
        member = db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == student_id,
                TeamMember.status == "ACTIVE",
            )
        )
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="You are not an active member of this team.",
            )

        member.status = "LEFT"
        db.commit()
        return {"message": "Successfully left the team."}

    @classmethod
    def get_my_joined_teams(
        cls, db: Session, student_id: uuid.UUID
    ) -> List[TeamJoinedItemResponse]:
        rows = db.execute(
            select(TeamMember, Team, User, TeacherProfile, Institution)
            .join(Team, TeamMember.team_id == Team.id)
            .join(User, Team.teacher_id == User.id)
            .outerjoin(TeacherProfile, TeacherProfile.user_id == User.id)
            .outerjoin(Institution, Team.institution_id == Institution.id)
            .where(
                TeamMember.student_id == student_id,
                TeamMember.status == "ACTIVE",
                Team.is_active.is_(True),
            )
            .order_by(TeamMember.joined_at.desc())
        ).all()

        results: List[TeamJoinedItemResponse] = []
        for member, team, teacher_user, teacher_prof, inst in rows:
            member_count = (
                db.scalar(
                    select(func.count(TeamMember.id)).where(
                        TeamMember.team_id == team.id,
                        TeamMember.status == "ACTIVE",
                    )
                )
                or 0
            )

            # Latest announcement
            last_ann = db.scalar(
                select(TeamAnnouncement)
                .where(TeamAnnouncement.team_id == team.id)
                .order_by(TeamAnnouncement.created_at.desc())
                .limit(1)
            )
            last_ann_resp: Optional[TeamAnnouncementResponse] = None
            if last_ann:
                last_ann_resp = TeamAnnouncementResponse(
                    id=last_ann.id,
                    team_id=last_ann.team_id,
                    teacher_id=last_ann.teacher_id,
                    teacher_name=cls._get_teacher_display_name(teacher_user),
                    title=last_ann.title,
                    message=last_ann.message,
                    created_at=last_ann.created_at,
                )

            inst_name = inst.name if inst else (teacher_prof.institution_name if teacher_prof else None)

            results.append(
                TeamJoinedItemResponse(
                    id=team.id,
                    name=team.name,
                    description=team.description,
                    subject=team.subject,
                    visibility=team.visibility,
                    teacher_id=team.teacher_id,
                    teacher_name=cls._get_teacher_display_name(teacher_user),
                    teacher_designation=teacher_prof.designation if teacher_prof else None,
                    institution_id=team.institution_id,
                    institution_name=inst_name,
                    member_count=member_count,
                    joined_at=member.joined_at,
                    status=member.status,
                    last_announcement=last_ann_resp,
                )
            )
        return results

