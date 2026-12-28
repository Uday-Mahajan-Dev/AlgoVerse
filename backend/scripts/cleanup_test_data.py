#!/usr/bin/env python3
"""
cleanup_test_data.py

Safely cleans up test data from the database.
TARGET: Targets production DATABASE_URL (Supabase). Never touches TEST_DATABASE_URL or alembic_version.

Modes:
1. Default: Dry-run / cleanup of leftover users whose email ends with '@example.com'.
   Usage:
     python scripts/cleanup_test_data.py           # Dry-run
     python scripts/cleanup_test_data.py --confirm # Deletion

2. Review Teachers:
   Usage:
     python scripts/cleanup_test_data.py --list-teachers

3. Review Courses:
   Usage:
     python scripts/cleanup_test_data.py --list-courses

4. Deletion from an allowlist file:
   Usage:
     python scripts/cleanup_test_data.py --delete-from cleanup_ids.txt           # Dry-run
     python scripts/cleanup_test_data.py --delete-from cleanup_ids.txt --confirm # Deletion
"""

import argparse
import os
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import urlparse

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(backend_dir))

from dotenv import dotenv_values, load_dotenv

# Explicitly load production DATABASE_URL from backend/.env
env_path = backend_dir / ".env"
load_dotenv(env_path, override=True)
env_file_values = dotenv_values(env_path)

from app.core.config import settings

prod_db_url = env_file_values.get("DATABASE_URL") or settings.DATABASE_URL

# Safety check: Never run against TEST_DATABASE_URL
test_db_url = os.getenv("TEST_DATABASE_URL")
if test_db_url and prod_db_url and prod_db_url.strip() == test_db_url.strip():
    raise RuntimeError(
        f"Target DB ({prod_db_url}) matches TEST_DATABASE_URL! "
        "cleanup_test_data.py must target production DATABASE_URL, never TEST_DATABASE_URL."
    )

from sqlalchemy import create_engine, delete, func, inspect, select
from sqlalchemy.orm import joinedload, sessionmaker

connect_args = {}
if "pooler" in prod_db_url or "6543" in prod_db_url:
    connect_args["prepare_threshold"] = None

engine = create_engine(
    prod_db_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_recycle=300,
    connect_args=connect_args,
)

inspector = inspect(engine)
existing_tables = set(inspector.get_table_names())
has_teams_table = "teams" in existing_tables

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

from app.models.admin_audit_log import AdminAuditLog
from app.models.assignment import Assignment
from app.models.auth_provider import AuthProvider
from app.models.course import Course
from app.models.course_enrollment import CourseEnrollment
from app.models.course_module import CourseModule
from app.models.custom_problem import CustomProblem
from app.models.custom_problem_completion import CustomProblemCompletion
from app.models.educator_application import EducatorApplication
from app.models.educator_application_document import EducatorApplicationDocument
from app.models.email_otp import EmailOTP
from app.models.lesson import Lesson
from app.models.lesson_completion import LessonCompletion
from app.models.lesson_feedback import LessonFeedback
from app.models.mentorship_request import MentorshipRequest
from app.models.notification import Notification
from app.models.problem import Problem
from app.models.problem_feedback import ProblemFeedback
from app.models.professor_rating import ProfessorRating
from app.models.quiz import Quiz
from app.models.quiz_attempt import QuizAttempt
from app.models.refresh_token import RefreshToken
from app.models.role import Role
from app.models.student_lesson_activity import StudentLessonActivity
from app.models.student_teacher import StudentTeacher
from app.models.submission import Submission
from app.models.ta_approval_request import TAApprovalRequest
from app.models.teacher_invitation import TeacherInvitation
from app.models.teacher_profile import TeacherProfile
from app.models.team import Team
from app.models.team_announcement import TeamAnnouncement
from app.models.team_member import TeamMember
from app.models.test_case import TestCase
from app.models.user import User
from app.models.user_badge import UserBadge
from app.services.supabase_storage_service import SupabaseStorageService


def is_arrays_course(course: Course) -> bool:
    slug = (course.slug or "").strip().lower()
    title = (course.title or "").strip().lower()
    return slug == "arrays" or "array" in slug or "arrays" in title


def print_target_db_header(target_host: str, target_db: str, mode_desc: str):
    print("=" * 70)
    print(f"Target DB: {target_host} / {target_db}")
    print("AlgoVerse Test Data Cleanup Utility")
    print(f"Mode: {mode_desc}")
    print("=" * 70)


def list_teachers(db):
    print("\n--- Reviewing Teachers & Teacher Profiles ---")

    teacher_roles = db.scalars(select(Role).where(Role.name.ilike("%teacher%"))).all()
    teacher_role_ids = [r.id for r in teacher_roles]

    teacher_profile_user_ids = db.scalars(select(TeacherProfile.user_id)).all()

    candidate_user_ids = set(teacher_profile_user_ids)
    if teacher_role_ids:
        role_user_ids = db.scalars(
            select(User.id).where(User.role_id.in_(teacher_role_ids))
        ).all()
        candidate_user_ids.update(role_user_ids)

    if not candidate_user_ids:
        print("No users found with a teacher profile or TEACHER role.")
        return

    teachers = db.scalars(
        select(User)
        .options(joinedload(User.role))
        .where(User.id.in_(candidate_user_ids))
        .order_by(User.created_at.desc())
    ).all()

    print(f"Total Teachers Found: {len(teachers)}\n")
    print("-" * 70)

    for idx, u in enumerate(teachers, 1):
        name = f"{u.first_name or ''} {u.last_name or ''}".strip() or u.username or "N/A"
        created_str = u.created_at.strftime("%Y-%m-%d %H:%M:%S") if u.created_at else "N/A"

        tp = db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == u.id))
        app = db.scalar(
            select(EducatorApplication)
            .where(EducatorApplication.user_id == u.id)
            .order_by(EducatorApplication.created_at.desc())
        )

        if tp:
            verified_status = f"{tp.status} (verified={tp.is_verified})"
        elif app:
            verified_status = f"APPLICATION:{app.status}"
        else:
            role_name = u.role.name if u.role else "TEACHER"
            verified_status = f"ROLE:{role_name} (no profile)"

        mentees_count = (
            db.scalar(
                select(func.count(StudentTeacher.id)).where(
                    StudentTeacher.teacher_id == u.id,
                )
            )
            or 0
        )

        cp_count = (
            db.scalar(
                select(func.count(CustomProblem.id)).where(
                    CustomProblem.teacher_id == u.id
                )
            )
            or 0
        )

        quiz_count = (
            db.scalar(
                select(func.count(Quiz.id)).where(Quiz.teacher_id == u.id)
            )
            or 0
        )

        if has_teams_table:
            teams = db.scalars(select(Team).where(Team.teacher_id == u.id)).all()
            team_descriptions = []
            if tp and tp.class_code:
                team_descriptions.append(f"Profile Code: {tp.class_code}")
            for t in teams:
                team_descriptions.append(
                    f"Team '{t.name}' (Code: {t.class_code or 'PUBLIC'}, {t.visibility})"
                )
            teams_code_str = "; ".join(team_descriptions) if team_descriptions else "None"
        else:
            teams_code_str = f"Profile Code: {tp.class_code}" if (tp and tp.class_code) else "None"

        print(f"[{idx}] ID: {u.id}")
        print(f"    Name: {name} (username: {u.username})")
        print(f"    Email: {u.email}")
        print(f"    Created At: {created_str}")
        print(f"    Status: {verified_status}")
        print(f"    Mentees (Approved): {mentees_count}")
        print(f"    Custom Problems: {cp_count} | Quizzes: {quiz_count}")
        print(f"    Teams / Classroom Code: {teams_code_str}")
        print("-" * 70)


def list_courses(db):
    print("\n--- Reviewing Courses ---")

    courses = db.scalars(select(Course).order_by(Course.created_at.desc())).all()

    if not courses:
        print("No courses found in database.")
        return

    print(f"Total Courses Found: {len(courses)}\n")
    print("-" * 70)

    for idx, c in enumerate(courses, 1):
        created_str = c.created_at.strftime("%Y-%m-%d %H:%M:%S") if c.created_at else "N/A"
        is_arr = is_arrays_course(c)
        arrays_badge = "YES (PROTECTED CANONICAL COURSE)" if is_arr else "No"

        mod_count = (
            db.scalar(
                select(func.count(CourseModule.id)).where(
                    CourseModule.course_id == c.id
                )
            )
            or 0
        )

        lesson_count = (
            db.scalar(
                select(func.count(Lesson.id))
                .join(CourseModule, Lesson.module_id == CourseModule.id)
                .where(CourseModule.course_id == c.id)
            )
            or 0
        )

        enrollment_count = (
            db.scalar(
                select(func.count(CourseEnrollment.id)).where(
                    CourseEnrollment.course_id == c.id
                )
            )
            or 0
        )

        comp_count = (
            db.scalar(
                select(func.count(LessonCompletion.id))
                .join(Lesson, LessonCompletion.lesson_id == Lesson.id)
                .join(CourseModule, Lesson.module_id == CourseModule.id)
                .where(CourseModule.course_id == c.id)
            )
            or 0
        )

        print(f"[{idx}] ID: {c.id}")
        print(f"    Title: {c.title}")
        print(f"    Slug: {c.slug}")
        print(f"    Is Arrays Course: {arrays_badge}")
        print(f"    Created At: {created_str}")
        print(f"    Modules: {mod_count} | Lessons: {lesson_count}")
        print(f"    Enrollments: {enrollment_count} | Lesson Completions: {comp_count}")
        print("-" * 70)


def parse_allowlist_file(file_path: Path):
    if not file_path.is_file():
        raise FileNotFoundError(f"Allowlist file '{file_path}' does not exist.")

    lines = file_path.read_text(encoding="utf-8").splitlines()
    target_user_ids = []
    target_course_ids = []

    for line_num, line in enumerate(lines, 1):
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue

        if cleaned.startswith("user:"):
            raw_id = cleaned[len("user:"):].strip()
            try:
                target_user_ids.append(uuid.UUID(raw_id))
            except ValueError:
                raise ValueError(
                    f"Line {line_num}: invalid UUID '{raw_id}' in '{cleaned}'."
                )
        elif cleaned.startswith("course:"):
            raw_id = cleaned[len("course:"):].strip()
            try:
                target_course_ids.append(uuid.UUID(raw_id))
            except ValueError:
                raise ValueError(
                    f"Line {line_num}: invalid UUID '{raw_id}' in '{cleaned}'."
                )
        else:
            raise ValueError(
                f"Line {line_num}: unrecognized item format '{cleaned}'. "
                "Expected 'user:<uuid>' or 'course:<uuid>'."
            )

    return list(dict.fromkeys(target_user_ids)), list(dict.fromkeys(target_course_ids))


def delete_from_allowlist(db, allowlist_file: Path, confirm: bool, target_host: str, target_db: str):
    print(f"\nLoading allowlist from: {allowlist_file}")
    user_ids, course_ids = parse_allowlist_file(allowlist_file)

    print(f"Parsed from file: {len(user_ids)} users, {len(course_ids)} courses.")

    # 1. Fetch Users & Safety Checks
    users_to_delete = (
        db.scalars(
            select(User)
            .options(joinedload(User.role))
            .where(User.id.in_(user_ids))
        ).all()
        if user_ids
        else []
    )

    found_user_ids = {u.id for u in users_to_delete}
    missing_user_ids = set(user_ids) - found_user_ids
    if missing_user_ids:
        print(f"Notice: {len(missing_user_ids)} user UUIDs in file not found in DB: {[str(u) for u in missing_user_ids]}")

    for u in users_to_delete:
        role_name = (u.role.name if u.role else "").upper()
        if role_name == "ADMIN" or "ADMIN" in role_name:
            print("\n" + "!" * 70)
            print("CRITICAL SAFETY CHECK FAILED:")
            print(f"  User {u.id} ({u.email}) is an ADMIN. Deletion is forbidden!")
            print("!" * 70)
            db.rollback()
            sys.exit(1)

        if u.email.strip().lower() == "admin@algoverse.dev":
            print("\n" + "!" * 70)
            print("CRITICAL SAFETY CHECK FAILED:")
            print(f"  User {u.id} is the protected root admin (admin@algoverse.dev). Deletion is forbidden!")
            print("!" * 70)
            db.rollback()
            sys.exit(1)

    # 2. Fetch Courses & Safety Checks
    courses_to_delete = (
        db.scalars(select(Course).where(Course.id.in_(course_ids))).all()
        if course_ids
        else []
    )

    found_course_ids = {c.id for c in courses_to_delete}
    missing_course_ids = set(course_ids) - found_course_ids
    if missing_course_ids:
        print(f"Notice: {len(missing_course_ids)} course UUIDs in file not found in DB: {[str(c) for c in missing_course_ids]}")

    for c in courses_to_delete:
        if is_arrays_course(c):
            print("\n" + "!" * 70)
            print("CRITICAL SAFETY CHECK FAILED:")
            print(f"  Course '{c.title}' (slug: '{c.slug}', id: {c.id}) is the canonical Arrays course. Deletion is forbidden!")
            print("!" * 70)
            db.rollback()
            sys.exit(1)

        # Check course enrollments: All enrolled users MUST be in the same file
        enrolled_student_ids = db.scalars(
            select(CourseEnrollment.student_id).where(CourseEnrollment.course_id == c.id)
        ).all()

        external_student_ids = [sid for sid in enrolled_student_ids if sid not in user_ids]
        if external_student_ids:
            ext_users = db.scalars(select(User).where(User.id.in_(external_student_ids))).all()
            ext_info = (
                ", ".join(f"{u.email} ({u.id})" for u in ext_users)
                if ext_users
                else ", ".join(str(sid) for sid in external_student_ids)
            )
            print("\n" + "!" * 70)
            print("CRITICAL SAFETY CHECK FAILED:")
            print(f"  Course '{c.title}' ({c.id}) has {len(external_student_ids)} enrollment(s) by user(s) NOT in the cleanup file:")
            print(f"  Enrolled Users: {ext_info}")
            print("  Cannot delete a course with active enrollments from non-cleanup users.")
            print("!" * 70)
            db.rollback()
            sys.exit(1)

    # 3. Compute Child Records for Users
    effective_user_ids = [u.id for u in users_to_delete]
    app_ids = (
        db.scalars(
            select(EducatorApplication.id).where(
                EducatorApplication.user_id.in_(effective_user_ids)
            )
        ).all()
        if effective_user_ids
        else []
    )

    storage_paths = (
        db.scalars(
            select(EducatorApplicationDocument.storage_path).where(
                EducatorApplicationDocument.application_id.in_(app_ids)
            )
        ).all()
        if app_ids
        else []
    )

    user_team_ids = (
        db.scalars(
            select(Team.id).where(Team.teacher_id.in_(effective_user_ids))
        ).all()
        if (effective_user_ids and has_teams_table)
        else []
    )

    # 4. Compute Child Records for Courses
    effective_course_ids = [c.id for c in courses_to_delete]
    module_ids = (
        db.scalars(
            select(CourseModule.id).where(
                CourseModule.course_id.in_(effective_course_ids)
            )
        ).all()
        if effective_course_ids
        else []
    )

    lesson_ids = (
        db.scalars(
            select(Lesson.id).where(Lesson.module_id.in_(module_ids))
        ).all()
        if module_ids
        else []
    )

    problem_ids = (
        db.scalars(
            select(Problem.id).where(Problem.lesson_id.in_(lesson_ids))
        ).all()
        if lesson_ids
        else []
    )

    print("\nRecords matching allowlist to be deleted:")
    print(f"  - Target Users: {len(users_to_delete)}")
    for u in users_to_delete:
        print(f"      [{u.id}] {u.email} ({u.first_name} {u.last_name}, role: {u.role.name if u.role else 'None'})")

    print(f"  - Target Courses: {len(courses_to_delete)}")
    for c in courses_to_delete:
        print(f"      [{c.id}] {c.title} (slug: {c.slug})")

    # Counts
    user_id_strs = [str(uid) for uid in effective_user_ids]
    doc_count = len(storage_paths)
    app_count = len(app_ids)

    tp_count = (
        db.scalar(
            select(func.count(TeacherProfile.id)).where(
                TeacherProfile.user_id.in_(effective_user_ids)
            )
        )
        if effective_user_ids
        else 0
    ) or 0

    custom_prob_count = (
        db.scalar(
            select(func.count(CustomProblem.id)).where(
                CustomProblem.teacher_id.in_(effective_user_ids)
            )
        )
        if effective_user_ids
        else 0
    ) or 0

    quiz_count = (
        db.scalar(
            select(func.count(Quiz.id)).where(
                Quiz.teacher_id.in_(effective_user_ids)
            )
        )
        if effective_user_ids
        else 0
    ) or 0

    print("\nChild rows referencing these records:")
    print(f"  - educator_application_documents + Storage objects : {doc_count} (Storage paths: {len(storage_paths)})")
    print(f"  - educator_applications           : {app_count}")
    print(f"  - teacher_profiles                : {tp_count}")
    print(f"  - custom_problems                 : {custom_prob_count}")
    print(f"  - quizzes                         : {quiz_count}")
    print(f"  - teams                           : {len(user_team_ids)}")
    print(f"  - course_modules                  : {len(module_ids)}")
    print(f"  - lessons (with visualizer data)  : {len(lesson_ids)}")
    print(f"  - problems                        : {len(problem_ids)}")

    if not confirm:
        print("\n[DRY RUN COMPLETE] No records were deleted.")
        print("To delete these records in a single atomic transaction, rerun with:")
        print(f"    python scripts/cleanup_test_data.py --delete-from {allowlist_file} --confirm")
        db.rollback()
        return

    # Interactive confirmation: require typing the host's first word
    first_word = re.split(r"[.\-_]", target_host)[0]
    first_segment = target_host.split(".")[0]
    print("\n" + "!" * 70)
    print("SAFETY CONFIRMATION REQUIRED BEFORE PROCEEDING WITH DELETION")
    print(f"Target Database: {target_host} / {target_db}")
    print("!" * 70)
    confirm_input = input(f"Type '{first_word}' to confirm deletion: ").strip()

    if confirm_input.lower() not in (first_word.lower(), first_segment.lower()):
        print(f"Confirmation mismatch ('{confirm_input}' != '{first_word}'). Deletion aborted. No changes were made.")
        db.rollback()
        return

    # Rollback read transaction before beginning deletion transaction
    db.rollback()

    print("\nExecuting atomic deletion (children before parents)...")
    deleted_counts = {}

    with db.begin():
        # 0. Delete Supabase Storage objects
        if storage_paths:
            storage_del_count = 0
            for sp in storage_paths:
                try:
                    SupabaseStorageService.delete_file(sp)
                    storage_del_count += 1
                except Exception as e:
                    print(f"Warning: could not delete storage file {sp}: {e}")
            deleted_counts["storage_objects"] = storage_del_count

        # Course children (problem test cases, submissions, feedbacks)
        if problem_ids:
            res = db.execute(delete(TestCase).where(TestCase.problem_id.in_(problem_ids)))
            deleted_counts["test_cases"] = res.rowcount

            res = db.execute(delete(ProblemFeedback).where(ProblemFeedback.problem_id.in_(problem_ids)))
            deleted_counts["problem_feedback (course)"] = res.rowcount

            res = db.execute(delete(Submission).where(Submission.problem_id.in_(problem_ids)))
            deleted_counts["submissions (course)"] = res.rowcount

            res = db.execute(delete(Problem).where(Problem.id.in_(problem_ids)))
            deleted_counts["problems"] = res.rowcount

        # Lesson children (completions, feedback, activities)
        if lesson_ids:
            res = db.execute(delete(LessonFeedback).where(LessonFeedback.lesson_id.in_(lesson_ids)))
            deleted_counts["lesson_feedback (course)"] = res.rowcount

            res = db.execute(delete(StudentLessonActivity).where(StudentLessonActivity.lesson_id.in_(lesson_ids)))
            deleted_counts["student_lesson_activities (course)"] = res.rowcount

            res = db.execute(delete(LessonCompletion).where(LessonCompletion.lesson_id.in_(lesson_ids)))
            deleted_counts["lesson_completions (course)"] = res.rowcount

            res = db.execute(delete(Lesson).where(Lesson.id.in_(lesson_ids)))
            deleted_counts["lessons"] = res.rowcount

        if module_ids:
            res = db.execute(delete(CourseModule).where(CourseModule.id.in_(module_ids)))
            deleted_counts["course_modules"] = res.rowcount

        if effective_course_ids:
            res = db.execute(delete(CourseEnrollment).where(CourseEnrollment.course_id.in_(effective_course_ids)))
            deleted_counts["course_enrollments (course)"] = res.rowcount

            res = db.execute(delete(Course).where(Course.id.in_(effective_course_ids)))
            deleted_counts["courses"] = res.rowcount

        # User children
        if effective_user_ids:
            if app_ids:
                res = db.execute(delete(EducatorApplicationDocument).where(EducatorApplicationDocument.application_id.in_(app_ids)))
                deleted_counts["educator_application_documents"] = res.rowcount

            res = db.execute(delete(EducatorApplication).where(EducatorApplication.user_id.in_(effective_user_ids)))
            deleted_counts["educator_applications"] = res.rowcount

            res = db.execute(delete(CustomProblemCompletion).where(CustomProblemCompletion.student_id.in_(effective_user_ids)))
            deleted_counts["custom_problem_completions"] = res.rowcount

            res = db.execute(
                delete(Assignment).where(
                    (Assignment.student_id.in_(effective_user_ids)) | (Assignment.teacher_id.in_(effective_user_ids))
                )
            )
            deleted_counts["assignments"] = res.rowcount

            mentorship_condition = (
                (MentorshipRequest.student_id.in_(effective_user_ids))
                | (MentorshipRequest.teacher_id.in_(effective_user_ids))
            )
            if has_teams_table and user_team_ids:
                mentorship_condition = mentorship_condition | (MentorshipRequest.team_id.in_(user_team_ids))
            res = db.execute(delete(MentorshipRequest).where(mentorship_condition))
            deleted_counts["mentorship_requests"] = res.rowcount

            res = db.execute(
                delete(ProfessorRating).where(
                    (ProfessorRating.student_id.in_(effective_user_ids)) | (ProfessorRating.teacher_id.in_(effective_user_ids))
                )
            )
            deleted_counts["professor_ratings"] = res.rowcount

            res = db.execute(delete(LessonFeedback).where(LessonFeedback.student_id.in_(effective_user_ids)))
            deleted_counts["lesson_feedback (user)"] = res.rowcount

            res = db.execute(delete(ProblemFeedback).where(ProblemFeedback.student_id.in_(effective_user_ids)))
            deleted_counts["problem_feedback (user)"] = res.rowcount

            res = db.execute(delete(Submission).where(Submission.student_id.in_(effective_user_ids)))
            deleted_counts["submissions (user)"] = res.rowcount

            res = db.execute(delete(QuizAttempt).where(QuizAttempt.student_id.in_(effective_user_ids)))
            deleted_counts["quiz_attempts"] = res.rowcount

            res = db.execute(delete(Quiz).where(Quiz.teacher_id.in_(effective_user_ids)))
            deleted_counts["quizzes"] = res.rowcount

            res = db.execute(delete(CustomProblem).where(CustomProblem.teacher_id.in_(effective_user_ids)))
            deleted_counts["custom_problems"] = res.rowcount

            res = db.execute(delete(CourseEnrollment).where(CourseEnrollment.student_id.in_(effective_user_ids)))
            deleted_counts["course_enrollments (user)"] = res.rowcount

            res = db.execute(delete(LessonCompletion).where(LessonCompletion.student_id.in_(effective_user_ids)))
            deleted_counts["lesson_completions (user)"] = res.rowcount

            res = db.execute(delete(StudentLessonActivity).where(StudentLessonActivity.student_id.in_(effective_user_ids)))
            deleted_counts["student_lesson_activities (user)"] = res.rowcount

            res = db.execute(
                delete(TAApprovalRequest).where(
                    (TAApprovalRequest.applicant_id.in_(effective_user_ids)) | (TAApprovalRequest.supervisor_id.in_(effective_user_ids))
                )
            )
            deleted_counts["ta_approval_requests"] = res.rowcount

            res = db.execute(
                delete(StudentTeacher).where(
                    (StudentTeacher.student_id.in_(effective_user_ids)) | (StudentTeacher.teacher_id.in_(effective_user_ids))
                )
            )
            deleted_counts["student_teachers"] = res.rowcount

            res = db.execute(delete(TeacherInvitation).where(TeacherInvitation.invited_by.in_(effective_user_ids)))
            deleted_counts["teacher_invitations"] = res.rowcount

            if has_teams_table:
                announcement_condition = TeamAnnouncement.teacher_id.in_(effective_user_ids)
                if user_team_ids:
                    announcement_condition = announcement_condition | TeamAnnouncement.team_id.in_(user_team_ids)
                res = db.execute(delete(TeamAnnouncement).where(announcement_condition))
                deleted_counts["team_announcements"] = res.rowcount

                member_condition = TeamMember.student_id.in_(effective_user_ids)
                if user_team_ids:
                    member_condition = member_condition | TeamMember.team_id.in_(user_team_ids)
                res = db.execute(delete(TeamMember).where(member_condition))
                deleted_counts["team_members"] = res.rowcount

                if user_team_ids:
                    res = db.execute(delete(Team).where(Team.id.in_(user_team_ids)))
                    deleted_counts["teams"] = res.rowcount

            res = db.execute(
                delete(TeacherProfile).where(
                    (TeacherProfile.user_id.in_(effective_user_ids)) | (TeacherProfile.supervisor_id.in_(effective_user_ids))
                )
            )
            deleted_counts["teacher_profiles"] = res.rowcount

            res = db.execute(
                delete(AdminAuditLog).where(
                    (AdminAuditLog.admin_id.in_(effective_user_ids)) | (AdminAuditLog.target_id.in_(user_id_strs))
                )
            )
            deleted_counts["admin_audit_log"] = res.rowcount

            res = db.execute(delete(UserBadge).where(UserBadge.user_id.in_(effective_user_ids)))
            deleted_counts["user_badges"] = res.rowcount

            res = db.execute(delete(RefreshToken).where(RefreshToken.user_id.in_(effective_user_ids)))
            deleted_counts["refresh_tokens"] = res.rowcount

            res = db.execute(delete(EmailOTP).where(EmailOTP.user_id.in_(effective_user_ids)))
            deleted_counts["email_otps"] = res.rowcount

            res = db.execute(delete(AuthProvider).where(AuthProvider.user_id.in_(effective_user_ids)))
            deleted_counts["auth_providers"] = res.rowcount

            res = db.execute(delete(Notification).where(Notification.user_id.in_(effective_user_ids)))
            deleted_counts["notifications"] = res.rowcount

            res = db.execute(delete(User).where(User.id.in_(effective_user_ids)))
            deleted_counts["users"] = res.rowcount

    print("\n[SUCCESS] Deletion completed in a single atomic transaction.")
    print("Summary of rows deleted per table:")
    for table, count in deleted_counts.items():
        if count > 0:
            print(f"  - {table}: {count}")


def cleanup_example_users(db, confirm: bool, target_host: str, target_db: str):
    # 1. Query all users ending with @example.com
    test_users = db.scalars(
        select(User).where(User.email.ilike("%@example.com"))
    ).all()

    # Strict safety check: Never delete any user whose email doesn't end with @example.com
    for u in test_users:
        if not u.email.lower().endswith("@example.com"):
            raise ValueError(
                f"CRITICAL SAFETY CHECK FAILED: User {u.id} has email '{u.email}' which does not end with @example.com! Aborting."
            )

    print(f"Found {len(test_users)} test users with '@example.com' emails:")
    for u in test_users:
        print(f"  - [{u.id}] {u.email} ({u.first_name} {u.last_name}, username: {u.username})")

    if not test_users:
        print("\nNo test users ending with '@example.com' found. Database is clean.")
        db.rollback()
        return

    user_ids = [u.id for u in test_users]

    # Find referencing application IDs
    app_ids = db.scalars(
        select(EducatorApplication.id).where(EducatorApplication.user_id.in_(user_ids))
    ).all()

    storage_paths = (
        db.scalars(
            select(EducatorApplicationDocument.storage_path).where(
                EducatorApplicationDocument.application_id.in_(app_ids)
            )
        ).all()
        if app_ids
        else []
    )

    user_team_ids = (
        db.scalars(select(Team.id).where(Team.teacher_id.in_(user_ids))).all()
        if (user_ids and has_teams_table)
        else []
    )

    doc_count = len(storage_paths)
    app_count = len(app_ids)

    tp_count = db.scalar(
        select(func.count(TeacherProfile.id)).where(TeacherProfile.user_id.in_(user_ids))
    ) or 0

    mentorship_count = db.scalar(
        select(func.count(MentorshipRequest.id)).where(
            (MentorshipRequest.student_id.in_(user_ids)) | (MentorshipRequest.teacher_id.in_(user_ids))
        )
    ) or 0

    rating_count = db.scalar(
        select(func.count(ProfessorRating.id)).where(
            (ProfessorRating.student_id.in_(user_ids)) | (ProfessorRating.teacher_id.in_(user_ids))
        )
    ) or 0

    submission_count = db.scalar(
        select(func.count(Submission.id)).where(Submission.student_id.in_(user_ids))
    ) or 0

    enrollment_count = db.scalar(
        select(func.count(CourseEnrollment.id)).where(CourseEnrollment.student_id.in_(user_ids))
    ) or 0

    quiz_attempt_count = db.scalar(
        select(func.count(QuizAttempt.id)).where(QuizAttempt.student_id.in_(user_ids))
    ) or 0

    custom_prob_comp_count = db.scalar(
        select(func.count(CustomProblemCompletion.id)).where(CustomProblemCompletion.student_id.in_(user_ids))
    ) or 0

    assignment_count = db.scalar(
        select(func.count(Assignment.id)).where(
            (Assignment.student_id.in_(user_ids)) | (Assignment.teacher_id.in_(user_ids))
        )
    ) or 0

    custom_prob_count = db.scalar(
        select(func.count(CustomProblem.id)).where(CustomProblem.teacher_id.in_(user_ids))
    ) or 0

    quiz_count = db.scalar(
        select(func.count(Quiz.id)).where(Quiz.teacher_id.in_(user_ids))
    ) or 0

    ta_request_count = db.scalar(
        select(func.count(TAApprovalRequest.id)).where(
            (TAApprovalRequest.applicant_id.in_(user_ids)) | (TAApprovalRequest.supervisor_id.in_(user_ids))
        )
    ) or 0

    student_teacher_count = db.scalar(
        select(func.count(StudentTeacher.id)).where(
            (StudentTeacher.student_id.in_(user_ids)) | (StudentTeacher.teacher_id.in_(user_ids))
        )
    ) or 0

    teacher_inv_count = db.scalar(
        select(func.count(TeacherInvitation.id)).where(TeacherInvitation.invited_by.in_(user_ids))
    ) or 0

    user_badge_count = db.scalar(
        select(func.count(UserBadge.id)).where(UserBadge.user_id.in_(user_ids))
    ) or 0

    refresh_token_count = db.scalar(
        select(func.count(RefreshToken.id)).where(RefreshToken.user_id.in_(user_ids))
    ) or 0

    email_otp_count = db.scalar(
        select(func.count(EmailOTP.id)).where(EmailOTP.user_id.in_(user_ids))
    ) or 0

    auth_provider_count = db.scalar(
        select(func.count(AuthProvider.id)).where(AuthProvider.user_id.in_(user_ids))
    ) or 0

    notification_count = db.scalar(
        select(func.count(Notification.id)).where(Notification.user_id.in_(user_ids))
    ) or 0

    lesson_comp_count = db.scalar(
        select(func.count(LessonCompletion.id)).where(LessonCompletion.student_id.in_(user_ids))
    ) or 0

    activity_count = db.scalar(
        select(func.count(StudentLessonActivity.id)).where(StudentLessonActivity.student_id.in_(user_ids))
    ) or 0

    lesson_fb_count = db.scalar(
        select(func.count(LessonFeedback.id)).where(LessonFeedback.student_id.in_(user_ids))
    ) or 0

    problem_fb_count = db.scalar(
        select(func.count(ProblemFeedback.id)).where(ProblemFeedback.student_id.in_(user_ids))
    ) or 0

    user_id_strs = [str(uid) for uid in user_ids]
    audit_log_count = db.scalar(
        select(func.count(AdminAuditLog.id)).where(
            (AdminAuditLog.admin_id.in_(user_ids)) | (AdminAuditLog.target_id.in_(user_id_strs))
        )
    ) or 0

    print("\nChild rows referencing these test users:")
    print(f"  - educator_application_documents + Storage objects : {doc_count} (Storage paths: {len(storage_paths)})")
    print(f"  - educator_applications           : {app_count}")
    print(f"  - teacher_profiles                : {tp_count}")
    print(f"  - mentorship_requests             : {mentorship_count}")
    print(f"  - professor_ratings               : {rating_count}")
    print(f"  - submissions                     : {submission_count}")
    print(f"  - course_enrollments              : {enrollment_count}")
    print(f"  - lesson_completions              : {lesson_comp_count}")
    print(f"  - student_lesson_activities       : {activity_count}")
    print(f"  - lesson_feedback                 : {lesson_fb_count}")
    print(f"  - problem_feedback                : {problem_fb_count}")
    print(f"  - quiz_attempts                   : {quiz_attempt_count}")
    print(f"  - custom_problem_completions      : {custom_prob_comp_count}")
    print(f"  - assignments                     : {assignment_count}")
    print(f"  - custom_problems                 : {custom_prob_count}")
    print(f"  - quizzes                         : {quiz_count}")
    print(f"  - ta_approval_requests            : {ta_request_count}")
    print(f"  - student_teachers                : {student_teacher_count}")
    print(f"  - teacher_invitations             : {teacher_inv_count}")
    print(f"  - teams                           : {len(user_team_ids)}")
    print(f"  - user_badges                     : {user_badge_count}")
    print(f"  - admin_audit_log                 : {audit_log_count}")
    print(f"  - refresh_tokens                  : {refresh_token_count}")
    print(f"  - email_otps                      : {email_otp_count}")
    print(f"  - auth_providers                  : {auth_provider_count}")
    print(f"  - notifications                   : {notification_count}")
    print(f"  - users                           : {len(user_ids)}")

    if not confirm:
        print("\n[DRY RUN COMPLETE] No records were deleted.")
        print("To delete these records in a single atomic transaction, rerun with:")
        print("    python scripts/cleanup_test_data.py --confirm")
        db.rollback()
        return

    # Interactive confirmation: require typing the host's first word
    first_word = re.split(r"[.\-_]", target_host)[0]
    first_segment = target_host.split(".")[0]
    print("\n" + "!" * 70)
    print("SAFETY CONFIRMATION REQUIRED BEFORE PROCEEDING WITH DELETION")
    print(f"Target Database: {target_host} / {target_db}")
    print("!" * 70)
    confirm_input = input(f"Type '{first_word}' to confirm deletion: ").strip()

    if confirm_input.lower() not in (first_word.lower(), first_segment.lower()):
        print(f"Confirmation mismatch ('{confirm_input}' != '{first_word}'). Deletion aborted. No changes were made.")
        db.rollback()
        return

    # Rollback read transaction before beginning deletion transaction
    db.rollback()

    print("\nExecuting atomic deletion (children before parents)...")
    deleted_counts = {}

    with db.begin():
        # 0. Delete Supabase Storage objects
        if storage_paths:
            storage_del_count = 0
            for sp in storage_paths:
                try:
                    SupabaseStorageService.delete_file(sp)
                    storage_del_count += 1
                except Exception as e:
                    print(f"Warning: could not delete storage file {sp}: {e}")
            deleted_counts["storage_objects"] = storage_del_count

        # 1. Documents
        if app_ids:
            res = db.execute(
                delete(EducatorApplicationDocument).where(
                    EducatorApplicationDocument.application_id.in_(app_ids)
                )
            )
            deleted_counts["educator_application_documents"] = res.rowcount
        else:
            deleted_counts["educator_application_documents"] = 0

        # 2. Applications
        res = db.execute(
            delete(EducatorApplication).where(EducatorApplication.user_id.in_(user_ids))
        )
        deleted_counts["educator_applications"] = res.rowcount

        # 3. Custom problem completions
        res = db.execute(
            delete(CustomProblemCompletion).where(CustomProblemCompletion.student_id.in_(user_ids))
        )
        deleted_counts["custom_problem_completions"] = res.rowcount

        # 4. Assignments
        res = db.execute(
            delete(Assignment).where(
                (Assignment.student_id.in_(user_ids)) | (Assignment.teacher_id.in_(user_ids))
            )
        )
        deleted_counts["assignments"] = res.rowcount

        # 5. Mentorship requests
        mentorship_cond = (MentorshipRequest.student_id.in_(user_ids)) | (MentorshipRequest.teacher_id.in_(user_ids))
        if has_teams_table and user_team_ids:
            mentorship_cond = mentorship_cond | (MentorshipRequest.team_id.in_(user_team_ids))
        res = db.execute(delete(MentorshipRequest).where(mentorship_cond))
        deleted_counts["mentorship_requests"] = res.rowcount

        # 6. Ratings
        res = db.execute(
            delete(ProfessorRating).where(
                (ProfessorRating.student_id.in_(user_ids)) | (ProfessorRating.teacher_id.in_(user_ids))
            )
        )
        deleted_counts["professor_ratings"] = res.rowcount

        # 7. Feedbacks
        res = db.execute(
            delete(LessonFeedback).where(LessonFeedback.student_id.in_(user_ids))
        )
        deleted_counts["lesson_feedback"] = res.rowcount

        res = db.execute(
            delete(ProblemFeedback).where(ProblemFeedback.student_id.in_(user_ids))
        )
        deleted_counts["problem_feedback"] = res.rowcount

        # 8. Submissions
        res = db.execute(
            delete(Submission).where(Submission.student_id.in_(user_ids))
        )
        deleted_counts["submissions"] = res.rowcount

        # 9. Quiz attempts & Quizzes
        res = db.execute(
            delete(QuizAttempt).where(QuizAttempt.student_id.in_(user_ids))
        )
        deleted_counts["quiz_attempts"] = res.rowcount

        res = db.execute(
            delete(Quiz).where(Quiz.teacher_id.in_(user_ids))
        )
        deleted_counts["quizzes"] = res.rowcount

        # 10. Custom problems
        res = db.execute(
            delete(CustomProblem).where(CustomProblem.teacher_id.in_(user_ids))
        )
        deleted_counts["custom_problems"] = res.rowcount

        # 11. Enrollments, completions, activities
        res = db.execute(
            delete(CourseEnrollment).where(CourseEnrollment.student_id.in_(user_ids))
        )
        deleted_counts["course_enrollments"] = res.rowcount

        res = db.execute(
            delete(LessonCompletion).where(LessonCompletion.student_id.in_(user_ids))
        )
        deleted_counts["lesson_completions"] = res.rowcount

        res = db.execute(
            delete(StudentLessonActivity).where(StudentLessonActivity.student_id.in_(user_ids))
        )
        deleted_counts["student_lesson_activities"] = res.rowcount

        # 12. TA requests, student-teacher links, invitations
        res = db.execute(
            delete(TAApprovalRequest).where(
                (TAApprovalRequest.applicant_id.in_(user_ids)) | (TAApprovalRequest.supervisor_id.in_(user_ids))
            )
        )
        deleted_counts["ta_approval_requests"] = res.rowcount

        res = db.execute(
            delete(StudentTeacher).where(
                (StudentTeacher.student_id.in_(user_ids)) | (StudentTeacher.teacher_id.in_(user_ids))
            )
        )
        deleted_counts["student_teachers"] = res.rowcount

        res = db.execute(
            delete(TeacherInvitation).where(TeacherInvitation.invited_by.in_(user_ids))
        )
        deleted_counts["teacher_invitations"] = res.rowcount

        # 13. Teams
        if has_teams_table:
            ann_cond = TeamAnnouncement.teacher_id.in_(user_ids)
            if user_team_ids:
                ann_cond = ann_cond | TeamAnnouncement.team_id.in_(user_team_ids)
            res = db.execute(delete(TeamAnnouncement).where(ann_cond))
            deleted_counts["team_announcements"] = res.rowcount

            mem_cond = TeamMember.student_id.in_(user_ids)
            if user_team_ids:
                mem_cond = mem_cond | TeamMember.team_id.in_(user_team_ids)
            res = db.execute(delete(TeamMember).where(mem_cond))
            deleted_counts["team_members"] = res.rowcount

            if user_team_ids:
                res = db.execute(delete(Team).where(Team.id.in_(user_team_ids)))
                deleted_counts["teams"] = res.rowcount

        # 14. Teacher profiles
        res = db.execute(
            delete(TeacherProfile).where(
                (TeacherProfile.user_id.in_(user_ids)) | (TeacherProfile.supervisor_id.in_(user_ids))
            )
        )
        deleted_counts["teacher_profiles"] = res.rowcount

        # 15. Badges, tokens, OTPs, notifications, auth providers, audit logs
        res = db.execute(
            delete(AdminAuditLog).where(
                (AdminAuditLog.admin_id.in_(user_ids)) | (AdminAuditLog.target_id.in_(user_id_strs))
            )
        )
        deleted_counts["admin_audit_log"] = res.rowcount

        res = db.execute(
            delete(UserBadge).where(UserBadge.user_id.in_(user_ids))
        )
        deleted_counts["user_badges"] = res.rowcount

        res = db.execute(
            delete(RefreshToken).where(RefreshToken.user_id.in_(user_ids))
        )
        deleted_counts["refresh_tokens"] = res.rowcount

        res = db.execute(
            delete(EmailOTP).where(EmailOTP.user_id.in_(user_ids))
        )
        deleted_counts["email_otps"] = res.rowcount

        res = db.execute(
            delete(AuthProvider).where(AuthProvider.user_id.in_(user_ids))
        )
        deleted_counts["auth_providers"] = res.rowcount

        res = db.execute(
            delete(Notification).where(Notification.user_id.in_(user_ids))
        )
        deleted_counts["notifications"] = res.rowcount

        # 16. Finally, Users
        res = db.execute(
            delete(User).where(User.id.in_(user_ids))
        )
        deleted_counts["users"] = res.rowcount

    print("\n[SUCCESS] Deletion completed in a single atomic transaction.")
    print("Summary of rows deleted per table:")
    for table, count in deleted_counts.items():
        if count > 0:
            print(f"  - {table}: {count}")


def main():
    parser = argparse.ArgumentParser(
        description="Clean up test users, courses, and referencing records from the database."
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        default=False,
        help="Execute the deletion in an atomic transaction. Default is dry-run.",
    )
    parser.add_argument(
        "--list-teachers",
        action="store_true",
        help="Print all users with a teacher profile or TEACHER role.",
    )
    parser.add_argument(
        "--list-courses",
        action="store_true",
        help="Print all courses, lessons, and enrollment statistics.",
    )
    parser.add_argument(
        "--delete-from",
        type=str,
        metavar="FILE",
        help="Allowlist file containing 'user:<uuid>' and 'course:<uuid>' lines to delete.",
    )
    args = parser.parse_args()

    parsed_url = urlparse(prod_db_url)
    target_host = parsed_url.hostname or "unknown"
    target_db = parsed_url.path.lstrip("/") or "unknown"

    if args.list_teachers:
        mode_desc = "REVIEW TEACHERS"
    elif args.list_courses:
        mode_desc = "REVIEW COURSES"
    elif args.delete_from:
        mode_desc = f"ALLOWLIST DELETION ({args.delete_from}) - {'CONFIRMED' if args.confirm else 'DRY RUN'}"
    else:
        mode_desc = f"@example.com CLEANUP - {'CONFIRMED' if args.confirm else 'DRY RUN'}"

    print_target_db_header(target_host, target_db, mode_desc)

    db = SessionLocal()

    try:
        if args.list_teachers:
            list_teachers(db)
        elif args.list_courses:
            list_courses(db)
        elif args.delete_from:
            delete_from_allowlist(
                db=db,
                allowlist_file=Path(args.delete_from),
                confirm=args.confirm,
                target_host=target_host,
                target_db=target_db,
            )
        else:
            cleanup_example_users(
                db=db,
                confirm=args.confirm,
                target_host=target_host,
                target_db=target_db,
            )
    finally:
        db.close()


if __name__ == "__main__":
    main()
