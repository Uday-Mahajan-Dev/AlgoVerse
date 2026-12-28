import logging
import math
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, distinct, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.constants import calculate_age
from app.models.admin_audit_log import AdminAuditLog
from app.models.custom_problem import CustomProblem
from app.models.educator_application import EducatorApplication
from app.models.educator_application_document import EducatorApplicationDocument
from app.models.institution import Institution
from app.models.mentorship_request import MentorshipRequest
from app.models.notification import Notification
from app.models.professor_rating import ProfessorRating
from app.models.quiz import Quiz
from app.models.quiz_attempt import QuizAttempt
from app.models.role import Role
from app.models.student_teacher import StudentTeacher
from app.models.submission import Submission
from app.models.teacher_profile import TeacherProfile
from app.models.team import Team
from app.models.team_member import TeamMember
from app.models.user import User
from app.models.institution_member import InstitutionMember
from app.models.lesson_completion import LessonCompletion
from app.models.refresh_token import RefreshToken
from app.models.report import Report
from app.schemas.admin_dashboard import (
    AdminAuditLogItem,
    AdminDashboardStatsResponse,
    AdminEducatorListItem,
    AdminOverviewResponse,
    AdminProfileResponse,
    AdminUserDetailResponse,
    AdminUserListItem,
    FacultyDetailApplicationItem,
    FacultyDetailDocumentItem,
    FacultyDetailResponse,
    FacultyRemoveResponse,
    PaginatedResponse,
)
from app.schemas.educator_application import DocumentSignedUrlResponse, EducatorApplicationResponse
from app.services.supabase_storage_service import SupabaseStorageService

logger = logging.getLogger(__name__)


class AdminDashboardService:
    @staticmethod
    def get_overview(db: Session) -> AdminOverviewResponse:
        now_utc = datetime.now(timezone.utc)
        week_ago = now_utc - timedelta(days=7)
        today_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)

        # 1. Total users
        total_users = db.scalar(select(func.count(User.id))) or 0

        # 2. Students
        students = (
            db.scalar(
                select(func.count(User.id))
                .join(Role, User.role_id == Role.id)
                .where(Role.name == "STUDENT")
            )
            or 0
        )

        # 3. Verified educators
        verified_educators = (
            db.scalar(
                select(func.count(TeacherProfile.id)).where(
                    TeacherProfile.is_verified.is_(True),
                    TeacherProfile.status != "REMOVED",
                )
            )
            or 0
        )

        # 4. Pending applications
        pending_applications = (
            db.scalar(
                select(func.count(EducatorApplication.id)).where(
                    EducatorApplication.status == "PENDING"
                )
            )
            or 0
        )

        # 5. Revoked/removed educators
        revoked_removed_educators = (
            db.scalar(
                select(func.count(TeacherProfile.id)).where(
                    or_(
                        TeacherProfile.status.in_(["REVOKED", "REMOVED"]),
                        and_(TeacherProfile.is_verified.is_(False), TeacherProfile.status != "PENDING"),
                    )
                )
            )
            or 0
        )

        # 6. Active users this week
        active_users_this_week = (
            db.scalar(
                select(func.count(User.id)).where(User.updated_at >= week_ago)
            )
            or 0
        )

        # 7. Submissions today
        submissions_today = (
            db.scalar(
                select(func.count(Submission.id)).where(Submission.created_at >= today_start)
            )
            or 0
        )

        # 8. Quizzes taken this week
        quizzes_taken_this_week = (
            db.scalar(
                select(func.count(QuizAttempt.id)).where(QuizAttempt.created_at >= week_ago)
            )
            or 0
        )

        # 9. New signups this week
        new_signups_this_week = (
            db.scalar(
                select(func.count(User.id)).where(User.created_at >= week_ago)
            )
            or 0
        )

        return AdminOverviewResponse(
            total_users=total_users,
            students=students,
            verified_educators=verified_educators,
            pending_applications=pending_applications,
            revoked_removed_educators=revoked_removed_educators,
            active_users_this_week=active_users_this_week,
            submissions_today=submissions_today,
            quizzes_taken_this_week=quizzes_taken_this_week,
            new_signups_this_week=new_signups_this_week,
        )

    @staticmethod
    def list_educator_applications(
        db: Session,
        status_filter: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[EducatorApplicationResponse]:
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        query = select(EducatorApplication).options(
            selectinload(EducatorApplication.user),
            selectinload(EducatorApplication.documents),
            selectinload(EducatorApplication.institution).selectinload(Institution.university),
            selectinload(EducatorApplication.institution).selectinload(Institution.members),
            selectinload(EducatorApplication.department),
        )

        if status_filter and status_filter.strip().upper() not in ("ALL", ""):
            query = query.where(EducatorApplication.status == status_filter.strip().upper())

        if q and len(q.strip()) >= 2:
            term = f"%{q.strip()}%"
            query = query.join(User, EducatorApplication.user_id == User.id).where(
                or_(
                    User.first_name.ilike(term),
                    User.last_name.ilike(term),
                    User.username.ilike(term),
                    User.email.ilike(term),
                    EducatorApplication.institution_name.ilike(term),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = db.scalar(count_query) or 0
        total_pages = max(1, math.ceil(total / page_size))

        # Order & Paginate
        query = query.order_by(EducatorApplication.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        records = db.scalars(query).all()

        items = [EducatorApplicationResponse.from_model(a) for a in records]
        return PaginatedResponse[EducatorApplicationResponse](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def list_educators(
        db: Session,
        status_filter: str | None = None,
        q: str | None = None,
        sort: str | None = "newest",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AdminEducatorListItem]:
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        # Subquery for mentee count
        mentee_subq = (
            select(
                StudentTeacher.teacher_id,
                func.count(StudentTeacher.id).label("mentee_count"),
            )
            .group_by(StudentTeacher.teacher_id)
            .subquery()
        )

        query = (
            select(
                TeacherProfile,
                User,
                func.coalesce(mentee_subq.c.mentee_count, 0).label("mentee_count"),
            )
            .join(User, TeacherProfile.user_id == User.id)
            .outerjoin(mentee_subq, TeacherProfile.user_id == mentee_subq.c.teacher_id)
        )

        # Filter by status
        if status_filter:
            st = status_filter.strip().lower()
            if st == "verified":
                query = query.where(TeacherProfile.is_verified.is_(True), TeacherProfile.status != "REMOVED")
            elif st == "pending":
                query = query.where(
                    or_(
                        TeacherProfile.status == "PENDING",
                        and_(TeacherProfile.is_verified.is_(False), TeacherProfile.status != "REMOVED", TeacherProfile.status != "REVOKED"),
                    )
                )
            elif st == "revoked":
                query = query.where(TeacherProfile.status == "REVOKED")
            elif st == "removed":
                query = query.where(TeacherProfile.status == "REMOVED")
            elif st not in ("all", ""):
                query = query.where(TeacherProfile.status == st.upper())

        # Filter by search term q
        if q and len(q.strip()) >= 2:
            term = f"%{q.strip()}%"
            query = query.where(
                or_(
                    User.first_name.ilike(term),
                    User.last_name.ilike(term),
                    User.username.ilike(term),
                    User.email.ilike(term),
                    TeacherProfile.institution_name.ilike(term),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = db.scalar(count_query) or 0
        total_pages = max(1, math.ceil(total / page_size))

        # Sorting
        sort_key = (sort or "newest").strip().lower()
        if sort_key in ("name", "name_asc"):
            query = query.order_by(User.first_name.asc(), User.last_name.asc())
        elif sort_key == "mentees":
            query = query.order_by(func.coalesce(mentee_subq.c.mentee_count, 0).desc(), TeacherProfile.created_at.desc())
        else:  # newest
            query = query.order_by(TeacherProfile.created_at.desc())

        query = query.offset((page - 1) * page_size).limit(page_size)
        rows = db.execute(query).all()

        items: list[AdminEducatorListItem] = []
        for profile, user, m_count in rows:
            name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username
            desig = profile.designation or "Professor"
            role_label = "PROFESSOR" if "professor" in desig.lower() else "ASSISTANT"

            curr_status = profile.status
            if curr_status == "PENDING" and profile.is_verified:
                curr_status = "VERIFIED"
            elif curr_status != "REMOVED" and not profile.is_verified and curr_status != "REVOKED":
                curr_status = "PENDING"

            items.append(
                AdminEducatorListItem(
                    id=profile.id,
                    user_id=profile.user_id,
                    name=name,
                    email=user.email,
                    role=role_label,
                    institution=profile.institution_name or "Not Specified",
                    designation=desig,
                    status=curr_status,
                    is_verified=profile.is_verified,
                    class_code=profile.class_code or "",
                    mentee_count=int(m_count or 0),
                    created_at=profile.created_at,
                    approved_at=profile.approved_at,
                )
            )

        return PaginatedResponse[AdminEducatorListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def list_users(
        db: Session,
        role_filter: str | None = None,
        status_filter: str | None = None,
        institution_id: UUID | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AdminUserListItem]:
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        query = select(User, Role).join(Role, User.role_id == Role.id)

        if role_filter and role_filter.strip().upper() not in ("ALL", ""):
            query = query.where(Role.name == role_filter.strip().upper())

        if status_filter and status_filter.strip().upper() not in ("ALL", ""):
            query = query.where(User.status == status_filter.strip().upper())

        if institution_id:
            query = query.join(InstitutionMember, InstitutionMember.user_id == User.id).where(
                InstitutionMember.institution_id == institution_id
            )

        if q and len(q.strip()) >= 2:
            term = f"%{q.strip()}%"
            query = query.where(
                or_(
                    User.first_name.ilike(term),
                    User.last_name.ilike(term),
                    User.username.ilike(term),
                    User.email.ilike(term),
                )
            )

        count_query = select(func.count()).select_from(query.subquery())
        total = db.scalar(count_query) or 0
        total_pages = max(1, math.ceil(total / page_size))

        query = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        rows = db.execute(query).all()

        items = []
        for user, role in rows:
            name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username
            inst_name = db.scalar(
                select(Institution.name)
                .join(InstitutionMember, InstitutionMember.institution_id == Institution.id)
                .where(InstitutionMember.user_id == user.id)
            )
            items.append(
                AdminUserListItem(
                    id=user.id,
                    username=user.username,
                    email=user.email,
                    name=name,
                    role=role.name,
                    status=getattr(user, "status", "ACTIVE") or "ACTIVE",
                    institution_name=inst_name,
                    is_active=user.is_active,
                    email_verified=user.email_verified,
                    created_at=user.created_at,
                )
            )

        return PaginatedResponse[AdminUserListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def get_faculty_detail(db: Session, teacher_id: UUID) -> FacultyDetailResponse:
        profile = db.scalar(
            select(TeacherProfile)
            .options(selectinload(TeacherProfile.user))
            .where(
                or_(
                    TeacherProfile.id == teacher_id,
                    TeacherProfile.user_id == teacher_id,
                )
            )
        )
        if not profile:
            # Check if user exists
            user = db.scalar(select(User).where(User.id == teacher_id))
            if not user or not user.teacher_profile:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Educator not found for id {teacher_id}",
                )
            profile = user.teacher_profile

        user = profile.user
        if not user:
            user = db.scalar(select(User).where(User.id == profile.user_id))

        name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username
        desig = profile.designation or "Professor"
        role_label = "PROFESSOR" if "professor" in desig.lower() else "ASSISTANT"

        dob = profile.date_of_birth or user.date_of_birth
        age = calculate_age(dob) if dob else None

        # Stats
        mentees_count = (
            db.scalar(
                select(func.count(StudentTeacher.id)).where(
                    StudentTeacher.teacher_id == profile.user_id
                )
            )
            or 0
        )
        problems_count = (
            db.scalar(
                select(func.count(CustomProblem.id)).where(
                    CustomProblem.teacher_id == profile.user_id,
                    CustomProblem.is_published.is_(True),
                )
            )
            or 0
        )
        quizzes_count = (
            db.scalar(
                select(func.count(Quiz.id)).where(
                    Quiz.teacher_id == profile.user_id,
                    Quiz.is_published.is_(True),
                )
            )
            or 0
        )
        rating_row = db.execute(
            select(
                func.coalesce(func.avg(ProfessorRating.rating), 0.0),
                func.count(ProfessorRating.id),
            ).where(ProfessorRating.teacher_id == profile.user_id)
        ).one()
        avg_rating = float(round(rating_row[0], 2))
        rating_count = int(rating_row[1])

        # Approving admin details
        approving_admin_name = None
        approving_admin_id = profile.approved_by
        if approving_admin_id:
            approver = db.scalar(select(User).where(User.id == approving_admin_id))
            if approver:
                approving_admin_name = f"{approver.first_name or ''} {approver.last_name or ''}".strip() or approver.username

        # Application history
        applications = db.scalars(
            select(EducatorApplication)
            .where(EducatorApplication.user_id == profile.user_id)
            .order_by(EducatorApplication.created_at.desc())
        ).all()

        app_items: list[FacultyDetailApplicationItem] = []
        app_ids = []
        for a in applications:
            app_ids.append(a.id)
            if not approving_admin_id and a.reviewed_by and a.status == "APPROVED":
                approving_admin_id = a.reviewed_by
                approver = db.scalar(select(User).where(User.id == a.reviewed_by))
                if approver:
                    approving_admin_name = f"{approver.first_name or ''} {approver.last_name or ''}".strip() or approver.username
            app_items.append(
                FacultyDetailApplicationItem(
                    id=a.id,
                    requested_role=a.requested_role,
                    institution_name=a.institution_name,
                    designation=a.designation,
                    status=a.status,
                    created_at=a.created_at,
                    reviewed_at=a.reviewed_at,
                    reviewed_by=a.reviewed_by,
                    admin_note=a.admin_note,
                )
            )

        # Document list
        doc_items: list[FacultyDetailDocumentItem] = []
        if app_ids:
            docs = db.scalars(
                select(EducatorApplicationDocument)
                .where(EducatorApplicationDocument.application_id.in_(app_ids))
                .order_by(EducatorApplicationDocument.uploaded_at.desc())
            ).all()
            for d in docs:
                doc_items.append(
                    FacultyDetailDocumentItem(
                        id=d.id,
                        application_id=d.application_id,
                        document_type=d.document_type,
                        original_filename=d.original_filename,
                        mime_type=d.mime_type,
                        size_bytes=d.size_bytes,
                        uploaded_at=d.uploaded_at,
                        is_purged=d.deleted_at is not None,
                    )
                )

        curr_status = profile.status
        if curr_status == "PENDING" and profile.is_verified:
            curr_status = "VERIFIED"
        elif curr_status != "REMOVED" and not profile.is_verified and curr_status != "REVOKED":
            curr_status = "PENDING"

        return FacultyDetailResponse(
            teacher_id=profile.user_id,
            profile_id=profile.id,
            name=name,
            email=user.email,
            role=role_label,
            institution=profile.institution_name or "Not Specified",
            designation=desig,
            subject_expertise=profile.subject_expertise or "Computer Science",
            bio=profile.bio,
            date_of_birth=dob,
            age=age,
            status=curr_status,
            is_verified=profile.is_verified,
            verified_at=profile.approved_at,
            approving_admin_id=approving_admin_id,
            approving_admin_name=approving_admin_name,
            class_code=profile.class_code or "",
            is_class_active=getattr(profile, "is_class_active", True),
            capacity=profile.max_students or 100,
            approved_mentees_count=mentees_count,
            published_problems_count=problems_count,
            published_quizzes_count=quizzes_count,
            average_rating=avg_rating,
            rating_count=rating_count,
            applications=app_items,
            documents=doc_items,
        )

    @staticmethod
    def get_faculty_document_url(
        db: Session,
        teacher_id: UUID,
        doc_id: UUID,
        admin_user: User,
    ) -> DocumentSignedUrlResponse:
        # Check faculty profile / user
        profile = db.scalar(
            select(TeacherProfile).where(
                or_(
                    TeacherProfile.id == teacher_id,
                    TeacherProfile.user_id == teacher_id,
                )
            )
        )
        user_id = profile.user_id if profile else teacher_id

        doc = db.scalar(
            select(EducatorApplicationDocument)
            .join(EducatorApplication, EducatorApplicationDocument.application_id == EducatorApplication.id)
            .where(
                EducatorApplicationDocument.id == doc_id,
                EducatorApplication.user_id == user_id,
            )
        )
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found for this faculty member.",
            )

        if doc.deleted_at is not None:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Document deleted after review (30-day retention)",
            )

        # Log audit entry
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="VIEW_DOCUMENT",
            target_type="DOCUMENT",
            target_id=str(doc.id),
            details={
                "teacher_id": str(user_id),
                "document_type": doc.document_type,
                "filename": doc.original_filename,
            },
        )
        db.add(audit_entry)
        db.commit()

        signed_url = SupabaseStorageService.create_signed_url(
            storage_path=doc.storage_path,
            expires_in=300,
        )

        return DocumentSignedUrlResponse(
            document_id=doc.id,
            signed_url=signed_url,
            expires_in=300,
        )

    @staticmethod
    def remove_faculty(
        db: Session,
        teacher_id: UUID,
        reason: str,
        admin_user: User,
    ) -> FacultyRemoveResponse:
        # Locate teacher profile and user
        profile = db.scalar(
            select(TeacherProfile)
            .options(selectinload(TeacherProfile.user))
            .where(
                or_(
                    TeacherProfile.id == teacher_id,
                    TeacherProfile.user_id == teacher_id,
                )
            )
        )
        if not profile:
            teacher_user = db.scalar(select(User).where(User.id == teacher_id))
            if not teacher_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Educator not found for id {teacher_id}",
                )
            profile = teacher_user.teacher_profile
        else:
            teacher_user = profile.user

        if not teacher_user:
            teacher_user = db.scalar(select(User).where(User.id == profile.user_id))
            if not teacher_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Educator user account not found.",
                )

        # Guards
        # 1. Admin cannot remove themselves
        if teacher_user.id == admin_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot remove themselves from faculty.",
            )

        # 2. Cannot remove another admin
        if teacher_user.role and teacher_user.role.name == "ADMIN":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove an administrator from faculty.",
            )

        # 3. Removing an already removed teacher -> 409
        if profile and profile.status == "REMOVED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This faculty member has already been removed.",
            )

        # Fetch student role
        student_role = db.scalar(select(Role).where(Role.name == "STUDENT"))
        if not student_role:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="STUDENT role not found in database.",
            )

        now_utc = datetime.now(timezone.utc)
        teacher_name = (
            f"{teacher_user.first_name or ''} {teacher_user.last_name or ''}".strip()
            or teacher_user.username
        )

        try:
            # 1. Update teacher profile: status = REMOVED, is_verified = False, is_class_active = False
            if profile:
                profile.status = "REMOVED"
                profile.is_verified = False
                profile.is_class_active = False

            # 2. Set user role back to STUDENT
            teacher_user.role_id = student_role.id
            teacher_user.role = student_role

            # 3. Find affected students (current active mentees and approved mentorship requests)
            linked_student_ids = db.scalars(
                select(StudentTeacher.student_id).where(StudentTeacher.teacher_id == teacher_user.id)
            ).all()

            approved_req_student_ids = db.scalars(
                select(MentorshipRequest.student_id).where(
                    MentorshipRequest.teacher_id == teacher_user.id,
                    MentorshipRequest.status == "APPROVED",
                )
            ).all()

            all_affected_student_ids = list(set(linked_student_ids) | set(approved_req_student_ids))

            # 4. End approved mentorships (status ENDED, keep history)
            db.execute(
                update(MentorshipRequest)
                .where(
                    MentorshipRequest.teacher_id == teacher_user.id,
                    MentorshipRequest.status == "APPROVED",
                )
                .values(
                    status="ENDED",
                    resolved_at=now_utc,
                    resolved_by=admin_user.id,
                )
            )

            # 5. Auto-reject pending mentorship requests
            db.execute(
                update(MentorshipRequest)
                .where(
                    MentorshipRequest.teacher_id == teacher_user.id,
                    MentorshipRequest.status == "PENDING",
                )
                .values(
                    status="REJECTED",
                    resolved_at=now_utc,
                    resolved_by=admin_user.id,
                )
            )

            # 6. Delete active StudentTeacher links
            db.execute(
                delete(StudentTeacher).where(StudentTeacher.teacher_id == teacher_user.id)
            )

            # 7. Unpublish their custom problems and quizzes (keep submissions / attempts / XP)
            db.execute(
                update(CustomProblem)
                .where(CustomProblem.teacher_id == teacher_user.id)
                .values(is_published=False, visibility="CLASS_ONLY")
            )
            db.execute(
                update(Quiz)
                .where(Quiz.teacher_id == teacher_user.id)
                .values(is_published=False, visibility="CLASS_ONLY")
            )

            # 7.1 Deactivate all their teams and collect active team member IDs
            teams = db.scalars(
                select(Team).where(Team.teacher_id == teacher_user.id)
            ).all()
            team_ids = [t.id for t in teams]
            team_member_ids = []
            if team_ids:
                db.execute(
                    update(Team)
                    .where(Team.teacher_id == teacher_user.id)
                    .values(is_active=False)
                )
                team_member_ids = db.scalars(
                    select(TeamMember.student_id)
                    .where(
                        TeamMember.team_id.in_(team_ids),
                        TeamMember.status == "ACTIVE",
                    )
                ).all()

            # 8. In-app notification to the removed teacher
            notif_teacher = Notification(
                user_id=teacher_user.id,
                title="Faculty Status Removed",
                message=f"Your faculty status has been removed. Reason: {reason}",
                type="SYSTEM",
                is_read=False,
            )
            db.add(notif_teacher)

            # 9. In-app notifications to affected students
            for sid in all_affected_student_ids:
                notif_student = Notification(
                    user_id=sid,
                    title="Mentorship Update",
                    message=f"Your mentor {teacher_name} is no longer active on AlgoVerse.",
                    type="SYSTEM",
                    is_read=False,
                )
                db.add(notif_student)

            for sid in set(team_member_ids):
                if sid not in all_affected_student_ids:
                    notif_member = Notification(
                        user_id=sid,
                        title="Team Deactivated",
                        message=f"The team led by {teacher_name} is no longer active.",
                        type="SYSTEM",
                        is_read=False,
                    )
                    db.add(notif_member)

            # 10. Admin audit log entry
            audit_entry = AdminAuditLog(
                admin_id=admin_user.id,
                action="REMOVE_FACULTY",
                target_type="FACULTY",
                target_id=str(teacher_user.id),
                details={
                    "reason": reason,
                    "teacher_email": teacher_user.email,
                    "teacher_name": teacher_name,
                    "affected_students_count": len(all_affected_student_ids),
                },
                created_at=now_utc,
            )
            db.add(audit_entry)

            # Commit all changes atomically
            db.commit()

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            logger.error("Failed to remove faculty: %s", e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to remove faculty member: {str(e)}",
            )

        return FacultyRemoveResponse(
            teacher_id=teacher_user.id,
            message=f"Faculty member {teacher_name} has been removed and reverted to student.",
            status="REMOVED",
        )

    @staticmethod
    def get_audit_log(
        db: Session,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AdminAuditLogItem]:
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        query = select(AdminAuditLog).options(selectinload(AdminAuditLog.admin))

        count_query = select(func.count(AdminAuditLog.id))
        total = db.scalar(count_query) or 0
        total_pages = max(1, math.ceil(total / page_size))

        query = query.order_by(AdminAuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        records = db.scalars(query).all()

        items = []
        for a in records:
            admin_name = None
            admin_email = None
            if a.admin:
                admin_name = f"{a.admin.first_name or ''} {a.admin.last_name or ''}".strip() or a.admin.username
                admin_email = a.admin.email
            items.append(
                AdminAuditLogItem(
                    id=a.id,
                    admin_id=a.admin_id,
                    admin_name=admin_name,
                    admin_email=admin_email,
                    action=a.action,
                    target_type=a.target_type,
                    target_id=a.target_id,
                    details=a.details,
                    created_at=a.created_at,
                )
            )

        return PaginatedResponse[AdminAuditLogItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def get_admin_profile(db: Session, admin_user: User) -> AdminProfileResponse:
        now_utc = datetime.now(timezone.utc)
        month_start = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        actions_this_month = (
            db.scalar(
                select(func.count(AdminAuditLog.id)).where(
                    AdminAuditLog.admin_id == admin_user.id,
                    AdminAuditLog.created_at >= month_start,
                )
            )
            or 0
        )

        name = f"{admin_user.first_name or ''} {admin_user.last_name or ''}".strip() or admin_user.username
        role_label = admin_user.role.name if admin_user.role else "ADMIN"

        return AdminProfileResponse(
            name=name,
            email=admin_user.email,
            role=role_label,
            joined_date=admin_user.created_at,
            actions_this_month=actions_this_month,
        )

    @classmethod
    def get_dashboard_stats(cls, db: Session) -> AdminDashboardStatsResponse:
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)

        total_students = (
            db.scalar(
                select(func.count(User.id))
                .join(Role, User.role_id == Role.id)
                .where(Role.name == "STUDENT")
            )
            or 0
        )
        verified_educators = (
            db.scalar(
                select(func.count(TeacherProfile.id)).where(
                    TeacherProfile.is_verified.is_(True),
                    TeacherProfile.status == "APPROVED",
                )
            )
            or 0
        )
        institutions_verified = (
            db.scalar(select(func.count(Institution.id)).where(Institution.status == "VERIFIED")) or 0
        )
        institutions_pending = (
            db.scalar(select(func.count(Institution.id)).where(Institution.status == "PENDING")) or 0
        )
        pub_probs = (
            db.scalar(
                select(func.count(CustomProblem.id)).where(
                    CustomProblem.visibility == "PUBLIC",
                    CustomProblem.is_published.is_(True),
                    CustomProblem.is_hidden.is_(False),
                )
            )
            or 0
        )
        pub_quizzes = (
            db.scalar(
                select(func.count(Quiz.id)).where(
                    Quiz.visibility == "PUBLIC",
                    Quiz.is_published.is_(True),
                    Quiz.is_hidden.is_(False),
                )
            )
            or 0
        )
        pub_teams = (
            db.scalar(select(func.count(Team.id)).where(Team.visibility == "PUBLIC", Team.is_active.is_(True))) or 0
        )
        priv_teams = (
            db.scalar(select(func.count(Team.id)).where(Team.visibility == "PRIVATE", Team.is_active.is_(True))) or 0
        )
        classrooms = (
            db.scalar(
                select(func.count(TeacherProfile.id)).where(
                    TeacherProfile.is_class_active.is_(True),
                    TeacherProfile.status == "APPROVED",
                )
            )
            or 0
        )

        active_subs = set(
            db.scalars(
                select(Submission.student_id).where(Submission.created_at >= week_ago).distinct()
            ).all()
        )
        active_comps = set(
            db.scalars(
                select(LessonCompletion.student_id).where(LessonCompletion.completed_at >= week_ago).distinct()
            ).all()
        )
        active_students_this_week = len(active_subs | active_comps)

        submissions_this_week = (
            db.scalar(select(func.count(Submission.id)).where(Submission.created_at >= week_ago)) or 0
        )
        ac_submissions = (
            db.scalar(select(func.count(Submission.id)).where(Submission.verdict == "AC")) or 0
        )
        open_reports = (
            db.scalar(select(func.count(Report.id)).where(Report.status.in_(["PENDING", "UNDER_REVIEW"]))) or 0
        )
        pending_apps = (
            db.scalar(select(func.count(EducatorApplication.id)).where(EducatorApplication.status == "PENDING")) or 0
        )

        return AdminDashboardStatsResponse(
            total_students=total_students,
            verified_educators=verified_educators,
            institutions_verified=institutions_verified,
            institutions_pending=institutions_pending,
            published_public_problems=pub_probs,
            published_public_quizzes=pub_quizzes,
            public_teams=pub_teams,
            private_teams=priv_teams,
            classrooms=classrooms,
            active_students_this_week=active_students_this_week,
            submissions_this_week=submissions_this_week,
            problems_solved=ac_submissions,
            open_reports=open_reports,
            pending_applications=pending_apps,
            pending_institution_requests=institutions_pending,
        )

    @classmethod
    def get_user_detail(cls, db: Session, user_id: UUID) -> AdminUserDetailResponse:
        user = db.scalar(select(User).where(User.id == user_id).options(selectinload(User.role)))
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        # Institution info
        inst_mem = db.execute(
            select(InstitutionMember, Institution)
            .join(Institution, InstitutionMember.institution_id == Institution.id)
            .where(InstitutionMember.user_id == user_id)
        ).first()
        inst_id = inst_mem[0].institution_id if inst_mem else None
        inst_name = inst_mem[1].name if inst_mem else None
        verif = inst_mem[0].verification if inst_mem else None

        # Reports against this user
        rep_count = (
            db.scalar(
                select(func.count(Report.id)).where(
                    Report.target_type.in_(["USER", "FACULTY"]),
                    Report.target_id == user_id,
                )
            )
            or 0
        )

        # Audit logs for this user
        audit_rows = db.scalars(
            select(AdminAuditLog)
            .where(AdminAuditLog.target_id == str(user_id))
            .order_by(AdminAuditLog.created_at.desc())
            .limit(10)
        ).all()
        recent_actions = [
            AdminAuditLogItem(
                id=a.id,
                admin_id=a.admin_id,
                action=a.action,
                target_type=a.target_type,
                target_id=a.target_id,
                created_at=a.created_at,
            )
            for a in audit_rows
        ]

        return AdminUserDetailResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            role=user.role.name if user.role else "STUDENT",
            status=getattr(user, "status", "ACTIVE") or "ACTIVE",
            suspended_until=user.suspended_until,
            suspension_reason=user.suspension_reason,
            ban_reason=user.ban_reason,
            institution_id=inst_id,
            institution_name=inst_name,
            verification=verif,
            is_active=user.is_active,
            email_verified=user.email_verified,
            created_at=user.created_at,
            reports_against_count=rep_count,
            recent_actions=recent_actions,
        )

    @classmethod
    def suspend_user(
        cls,
        db: Session,
        user_id: UUID,
        admin_id: UUID,
        reason: str,
        suspended_until: datetime | None = None,
    ) -> AdminUserDetailResponse:
        user = db.scalar(select(User).where(User.id == user_id).options(selectinload(User.role)))
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        role_name = getattr(user.role, "name", None) or getattr(user, "role", None)
        if role_name == "ADMIN" or user.id == admin_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot be suspended.",
            )

        user.status = "SUSPENDED"
        user.suspension_reason = reason.strip()
        user.suspended_until = suspended_until or (datetime.now(timezone.utc) + timedelta(days=7))

        # Revoke all refresh tokens
        db.query(RefreshToken).filter(RefreshToken.user_id == user_id).delete()

        # Audit log
        db.add(
            AdminAuditLog(
                admin_id=admin_id,
                action="SUSPEND_USER",
                target_type="user",
                target_id=str(user.id),
                details={"reason": f"Suspended: {reason}. Until: {user.suspended_until}"},
            )
        )
        db.commit()
        db.refresh(user)

        return cls.get_user_detail(db, user.id)

    @classmethod
    def reactivate_user(cls, db: Session, user_id: UUID, admin_id: UUID) -> AdminUserDetailResponse:
        user = db.scalar(select(User).where(User.id == user_id))
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        user.status = "ACTIVE"
        user.suspended_until = None
        user.suspension_reason = None
        user.ban_reason = None

        db.add(
            AdminAuditLog(
                admin_id=admin_id,
                action="REACTIVATE_USER",
                target_type="user",
                target_id=str(user.id),
                details={"reason": "Account reactivated by administrator."},
            )
        )
        db.commit()
        db.refresh(user)

        return cls.get_user_detail(db, user.id)

    @classmethod
    def ban_user(
        cls, db: Session, user_id: UUID, admin_id: UUID, reason: str
    ) -> AdminUserDetailResponse:
        user = db.scalar(select(User).where(User.id == user_id).options(selectinload(User.role)))
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        role_name = getattr(user.role, "name", None) or getattr(user, "role", None)
        if role_name == "ADMIN" or user.id == admin_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot be banned.",
            )

        user.status = "BANNED"
        user.ban_reason = reason.strip()
        user.suspended_until = None

        # Revoke all refresh tokens
        db.query(RefreshToken).filter(RefreshToken.user_id == user_id).delete()

        db.add(
            AdminAuditLog(
                admin_id=admin_id,
                action="BAN_USER",
                target_type="user",
                target_id=str(user.id),
                details={"reason": f"Banned: {reason}"},
            )
        )
        db.commit()
        db.refresh(user)

        return cls.get_user_detail(db, user.id)
