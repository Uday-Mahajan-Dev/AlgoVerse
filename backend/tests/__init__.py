"""
tests package initialization.

Enforces:
1. TEST_DATABASE_URL must be set, else the test suite refuses to run.
2. Aborts if host contains 'supabase.com' or 'supabase.co' unless ALLOW_TEST_ON_REMOTE=1.
3. Automatically points SQLAlchemy engine & SessionLocal to TEST_DATABASE_URL.
4. Provides test cleanup helpers for tearDown.
"""

import os
import sys
from urllib.parse import urlparse

_initialized = False


def enforce_test_db():
    global _initialized
    if _initialized:
        return

    test_db_url = os.getenv("TEST_DATABASE_URL")
    if not test_db_url or not test_db_url.strip():
        raise RuntimeError(
            "\n"
            "====================================================================================\n"
            "REFUSING TO RUN TESTS: TEST_DATABASE_URL is not set.\n"
            "Tests must NOT run against the default or production database (DATABASE_URL).\n"
            "\n"
            "To run tests locally against a Docker Postgres instance:\n"
            "  1. Start container:\n"
            "     docker run -d --name algoverse-testdb -e POSTGRES_PASSWORD=postgres -p 5433:5432 postgres:16\n"
            "  2. Set environment variable:\n"
            "     TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/postgres\n"
            "====================================================================================\n"
        )

    test_db_url = test_db_url.strip()
    parsed = urlparse(test_db_url)
    host = (parsed.hostname or "").lower()

    if ("supabase.com" in host or "supabase.co" in host) and os.getenv("ALLOW_TEST_ON_REMOTE") != "1":
        raise RuntimeError(
            "\n"
            "====================================================================================\n"
            f"REFUSING TO RUN TESTS: TEST_DATABASE_URL points to Supabase host '{host}'.\n"
            "Running automated tests against remote Supabase is blocked to prevent data corruption\n"
            "and production pollution. Set ALLOW_TEST_ON_REMOTE=1 explicitly if this is intentional.\n"
            "====================================================================================\n"
        )

    # Rebind engine & SessionLocal to the TEST_DATABASE_URL
    from app.core.config import settings
    settings.DATABASE_URL = test_db_url
    settings.TEST_DATABASE_URL = test_db_url

    from app.db import session as db_session
    db_session.engine = db_session.create_db_engine(test_db_url)
    db_session.SessionLocal.configure(bind=db_session.engine)

    # Ensure tables exist in the test DB
    from app.db.base_class import Base
    import app.models  # noqa: F401
    import sqlalchemy as sa
    Base.metadata.create_all(bind=db_session.engine)

    # Ensure additive columns exist in the test DB
    with db_session.engine.connect() as conn:
        conn.execute(sa.text("ALTER TABLE teacher_profiles ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'PENDING' NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE teacher_profiles ADD COLUMN IF NOT EXISTS is_class_active BOOLEAN DEFAULT TRUE NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE teacher_profiles ADD COLUMN IF NOT EXISTS approved_at TIMESTAMPTZ;"))
        conn.execute(sa.text("ALTER TABLE teacher_profiles ADD COLUMN IF NOT EXISTS approved_by UUID REFERENCES users(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE custom_problems ADD COLUMN IF NOT EXISTS is_published BOOLEAN DEFAULT TRUE NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE quizzes ADD COLUMN IF NOT EXISTS is_published BOOLEAN DEFAULT TRUE NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE mentorship_requests ADD COLUMN IF NOT EXISTS team_id UUID REFERENCES teams(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE educator_applications ADD COLUMN IF NOT EXISTS institution_id UUID REFERENCES institutions(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE educator_applications ADD COLUMN IF NOT EXISTS department_id UUID REFERENCES departments(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE educator_applications ADD COLUMN IF NOT EXISTS admin_feedback TEXT;"))
        conn.execute(sa.text("ALTER TABLE teams ADD COLUMN IF NOT EXISTS institution_id UUID REFERENCES institutions(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE teams ADD COLUMN IF NOT EXISTS team_code VARCHAR(10);"))
        conn.execute(sa.text("ALTER TABLE teams ADD COLUMN IF NOT EXISTS is_hidden BOOLEAN DEFAULT FALSE NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE custom_problems ADD COLUMN IF NOT EXISTS institution_id UUID REFERENCES institutions(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE custom_problems ADD COLUMN IF NOT EXISTS is_hidden BOOLEAN DEFAULT FALSE NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE quizzes ADD COLUMN IF NOT EXISTS institution_id UUID REFERENCES institutions(id) ON DELETE SET NULL;"))
        conn.execute(sa.text("ALTER TABLE quizzes ADD COLUMN IF NOT EXISTS is_hidden BOOLEAN DEFAULT FALSE NOT NULL;"))
        conn.execute(sa.text("UPDATE custom_problems SET visibility = 'CLASSROOM' WHERE visibility = 'CLASS_ONLY';"))
        conn.execute(sa.text("UPDATE quizzes SET visibility = 'CLASSROOM' WHERE visibility = 'CLASS_ONLY';"))
        conn.execute(sa.text("ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL;"))
        conn.execute(sa.text("ALTER TABLE users ADD COLUMN IF NOT EXISTS suspended_until TIMESTAMPTZ;"))
        conn.execute(sa.text("ALTER TABLE users ADD COLUMN IF NOT EXISTS suspension_reason TEXT;"))
        conn.execute(sa.text("ALTER TABLE users ADD COLUMN IF NOT EXISTS ban_reason TEXT;"))
        conn.commit()

    _initialized = True


def cleanup_test_user(db, user_id):
    """Clean up a user and all referencing child records in reverse dependency order."""
    from sqlalchemy import delete, select, text
    from app.models.assignment import Assignment
    from app.models.auth_provider import AuthProvider
    from app.models.course_enrollment import CourseEnrollment
    from app.models.custom_problem import CustomProblem
    from app.models.custom_problem_completion import CustomProblemCompletion
    from app.models.educator_application import EducatorApplication
    from app.models.educator_application_document import EducatorApplicationDocument
    from app.models.email_otp import EmailOTP
    from app.models.lesson_completion import LessonCompletion
    from app.models.lesson_feedback import LessonFeedback
    from app.models.mentorship_request import MentorshipRequest
    from app.models.notification import Notification
    from app.models.problem_feedback import ProblemFeedback
    from app.models.professor_rating import ProfessorRating
    from app.models.quiz import Quiz
    from app.models.quiz_attempt import QuizAttempt
    from app.models.refresh_token import RefreshToken
    from app.models.student_lesson_activity import StudentLessonActivity
    from app.models.student_teacher import StudentTeacher
    from app.models.submission import Submission
    from app.models.ta_approval_request import TAApprovalRequest
    from app.models.teacher_invitation import TeacherInvitation
    from app.models.teacher_profile import TeacherProfile
    from app.models.user import User
    from app.models.user_badge import UserBadge
    from app.models.admin_audit_log import AdminAuditLog
    from app.models.team_announcement import TeamAnnouncement
    from app.models.team_member import TeamMember
    from app.models.team import Team
    from app.models.institution_member import InstitutionMember
    from app.models.institution import Institution

    # 0. Admin audit log
    db.execute(delete(AdminAuditLog).where((AdminAuditLog.admin_id == user_id) | (AdminAuditLog.target_id == str(user_id))))
    db.execute(text("DELETE FROM reports WHERE reporter_id = :uid OR target_id = :uid"), {"uid": user_id})

    # 0.05 Institution members
    db.execute(delete(InstitutionMember).where(InstitutionMember.user_id == user_id))
    db.execute(text("UPDATE institutions SET submitted_by = NULL WHERE submitted_by = :uid"), {"uid": user_id})
    db.execute(text("UPDATE institutions SET verified_by = NULL WHERE verified_by = :uid"), {"uid": user_id})

    # 0.1 Teams, team members, and announcements
    owned_team_ids = db.scalars(select(Team.id).where(Team.teacher_id == user_id)).all()
    if owned_team_ids:
        db.execute(delete(TeamAnnouncement).where(TeamAnnouncement.team_id.in_(owned_team_ids)))
        db.execute(delete(TeamMember).where(TeamMember.team_id.in_(owned_team_ids)))
    db.execute(delete(TeamAnnouncement).where(TeamAnnouncement.teacher_id == user_id))
    db.execute(delete(TeamMember).where(TeamMember.student_id == user_id))
    db.execute(delete(Team).where(Team.teacher_id == user_id))

    # 1. Documents & Applications
    app_ids = db.scalars(
        select(EducatorApplication.id).where(EducatorApplication.user_id == user_id)
    ).all()
    if app_ids:
        db.execute(
            delete(EducatorApplicationDocument).where(
                EducatorApplicationDocument.application_id.in_(app_ids)
            )
        )
        db.execute(
            delete(EducatorApplication).where(EducatorApplication.id.in_(app_ids))
        )

    # 2. Child activity & assignments
    db.execute(delete(CustomProblemCompletion).where(CustomProblemCompletion.student_id == user_id))
    db.execute(delete(Assignment).where((Assignment.student_id == user_id) | (Assignment.teacher_id == user_id)))
    db.execute(delete(MentorshipRequest).where((MentorshipRequest.student_id == user_id) | (MentorshipRequest.teacher_id == user_id)))
    db.execute(delete(ProfessorRating).where((ProfessorRating.student_id == user_id) | (ProfessorRating.teacher_id == user_id)))
    db.execute(delete(LessonFeedback).where(LessonFeedback.student_id == user_id))
    db.execute(delete(ProblemFeedback).where(ProblemFeedback.student_id == user_id))
    db.execute(delete(Submission).where(Submission.student_id == user_id))
    db.execute(delete(QuizAttempt).where(QuizAttempt.student_id == user_id))
    db.execute(delete(Quiz).where(Quiz.teacher_id == user_id))
    db.execute(delete(CustomProblem).where(CustomProblem.teacher_id == user_id))
    db.execute(delete(CourseEnrollment).where(CourseEnrollment.student_id == user_id))
    db.execute(delete(LessonCompletion).where(LessonCompletion.student_id == user_id))
    db.execute(delete(StudentLessonActivity).where(StudentLessonActivity.student_id == user_id))
    db.execute(delete(TAApprovalRequest).where((TAApprovalRequest.applicant_id == user_id) | (TAApprovalRequest.supervisor_id == user_id)))
    db.execute(delete(StudentTeacher).where((StudentTeacher.student_id == user_id) | (StudentTeacher.teacher_id == user_id)))
    db.execute(delete(TeacherInvitation).where(TeacherInvitation.invited_by == user_id))
    db.execute(delete(TeacherProfile).where(TeacherProfile.user_id == user_id))
    db.execute(delete(UserBadge).where(UserBadge.user_id == user_id))
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
    db.execute(delete(EmailOTP).where(EmailOTP.user_id == user_id))
    db.execute(delete(AuthProvider).where(AuthProvider.user_id == user_id))
    db.execute(delete(Notification).where(Notification.user_id == user_id))

    # 3. User
    db.execute(delete(User).where(User.id == user_id))
    db.commit()


def load_tests(loader, standard_tests, pattern):
    enforce_test_db()
    return standard_tests


# Enforce immediately on import
enforce_test_db()
