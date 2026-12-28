from datetime import date
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

import tests
from tests import cleanup_test_user
from app.db.session import SessionLocal
from app.models.educator_application import EducatorApplication
from app.models.role import Role
from app.models.student_teacher import StudentTeacher
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.services.educator_application_service import EducatorApplicationService
from app.services.teacher_service import TeacherService

# Valid 1x1 JPEG with valid JFIF header and payload (> 100 bytes)
VALID_JPEG = b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00" + b"\x00" * 150 + b"\xFF\xD9"


class TestEducatorSystem(unittest.TestCase):
    def setUp(self):
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    @patch("app.services.supabase_storage_service.SupabaseStorageService.upload_file")
    def test_educator_registration_and_join_class(self, mock_upload):
        mock_upload.return_value = "storage/path/faculty_id.jpg"

        student_role = self.db.scalar(select(Role).where(Role.name == "STUDENT"))
        admin_role = self.db.scalar(select(Role).where(Role.name == "ADMIN"))
        if not student_role or not admin_role:
            self.skipTest("Required roles not configured in DB.")

        unique_suffix = uuid4().hex[:6]

        # Create test users
        admin_user = User(
            username=f"admin_{unique_suffix}",
            email=f"admin_{unique_suffix}@example.com",
            hashed_password="hashed_pw_test",
            first_name="Admin",
            last_name="System",
            role_id=admin_role.id,
            is_active=True,
        )
        teacher_user = User(
            username=f"educator_{unique_suffix}",
            email=f"educator_{unique_suffix}@example.com",
            hashed_password="hashed_pw_test",
            first_name="Prof",
            last_name="Tester",
            role_id=student_role.id,
            is_active=True,
        )
        joiner_student = User(
            username=f"joiner_{unique_suffix}",
            email=f"joiner_{unique_suffix}@example.com",
            hashed_password="hashed_pw_test",
            first_name="Alice",
            last_name="Learner",
            role_id=student_role.id,
            is_active=True,
        )
        ta_applicant = User(
            username=f"ta_{unique_suffix}",
            email=f"ta_{unique_suffix}@example.com",
            hashed_password="hashed_pw_test",
            first_name="Bob",
            last_name="Assistant",
            role_id=student_role.id,
            is_active=True,
        )
        self.db.add_all([admin_user, teacher_user, joiner_student, ta_applicant])
        self.db.commit()
        self.db.refresh(admin_user)
        self.db.refresh(teacher_user)
        self.db.refresh(joiner_student)
        self.db.refresh(ta_applicant)

        try:
            # 1. Adult Professor Registration (Age >= 25) -> PENDING with Gov ID
            reg_res = TeacherService.register_educator(
                db=self.db,
                user_id=teacher_user.id,
                institution_name="VIT University",
                designation="Professor",
                subject_expertise="Advanced Data Structures & Algorithms",
                date_of_birth=date(1990, 5, 15),
                bio="Passionate computer science educator.",
                consent=True,
                document_type="COLLEGE_ID",
                raw_files=[(VALID_JPEG, "faculty_id.jpg")],
            )
            self.assertEqual(reg_res.status, "PENDING")
            self.assertEqual(reg_res.role, "STUDENT")
            self.assertIsNone(reg_res.class_code)

            # Find the pending application
            app_record = self.db.scalar(
                select(EducatorApplication).where(EducatorApplication.user_id == teacher_user.id)
            )
            self.assertIsNotNone(app_record)
            self.assertEqual(app_record.status, "PENDING")
            self.assertEqual(app_record.requested_role, "PROFESSOR")

            # Admin reviews and approves the application
            approved_app = EducatorApplicationService.approve_application(
                db=self.db,
                application_id=app_record.id,
                admin_user=admin_user,
            )
            self.assertEqual(approved_app.status, "APPROVED")

            # Verify teacher profile is saved in DB and verified
            profile = self.db.scalar(select(TeacherProfile).where(TeacherProfile.user_id == teacher_user.id))
            self.assertIsNotNone(profile)
            self.assertTrue(profile.class_code.startswith("VIT-") or "-" in profile.class_code)
            self.assertTrue(profile.is_verified)
            self.assertEqual(profile.status, "VERIFIED")

            # Verify user's role was updated to TEACHER
            self.db.refresh(teacher_user)
            self.assertEqual(teacher_user.role.name, "TEACHER")

            # 2. Age-Gate rejection test: Under 25 trying to register directly as Professor -> 400
            with self.assertRaises(HTTPException) as ctx:
                TeacherService.register_educator(
                    db=self.db,
                    user_id=ta_applicant.id,
                    institution_name="VIT University",
                    designation="Professor",
                    subject_expertise="Data Structures",
                    date_of_birth=date(2005, 1, 1),  # Age < 25
                    consent=True,
                    document_type="COLLEGE_ID",
                    raw_files=[(VALID_JPEG, "doc.jpg")],
                )
            self.assertEqual(ctx.exception.status_code, 400)
            self.assertIn("Assistant", ctx.exception.detail)

            # 3. Under 25 TA application -> PENDING Assistant application
            ta_res = TeacherService.register_educator(
                db=self.db,
                user_id=ta_applicant.id,
                institution_name="VIT University",
                designation="Teaching Assistant",
                subject_expertise="Data Structures",
                date_of_birth=date(2005, 1, 1),
                supervisor_email=teacher_user.email,
                bio="Eager student TA.",
                consent=True,
                document_type="COLLEGE_ID",
                raw_files=[(VALID_JPEG, "ta_id.jpg")],
            )
            self.assertEqual(ta_res.status, "PENDING")
            self.db.refresh(ta_applicant)
            self.assertEqual(ta_applicant.role.name, "STUDENT")

            # Admin approves TA application
            ta_app_record = self.db.scalar(
                select(EducatorApplication).where(EducatorApplication.user_id == ta_applicant.id)
            )
            EducatorApplicationService.approve_application(
                db=self.db,
                application_id=ta_app_record.id,
                admin_user=admin_user,
            )

            # TA applicant is now TEACHER
            self.db.refresh(ta_applicant)
            self.assertEqual(ta_applicant.role.name, "TEACHER")

            # 4. Student joins class using teacher's class code
            join_res = TeacherService.join_class_by_code(
                db=self.db,
                student_id=joiner_student.id,
                class_code=profile.class_code.lower(),  # Test case insensitivity
            )
            self.assertEqual(join_res.teacher_id, teacher_user.id)
            self.assertEqual(join_res.class_code, profile.class_code)

            # 5. Verify student is paired in student_teachers table
            pair = self.db.scalar(
                select(StudentTeacher).where(
                    StudentTeacher.student_id == joiner_student.id,
                    StudentTeacher.teacher_id == teacher_user.id,
                )
            )
            self.assertIsNotNone(pair)

            # 6. Verify get_my_teacher returns the teacher
            my_teacher = TeacherService.get_my_teacher(db=self.db, student_id=joiner_student.id)
            self.assertTrue(my_teacher.has_teacher)
            self.assertEqual(my_teacher.teacher.id, teacher_user.id)
            self.assertEqual(my_teacher.teacher.class_code, profile.class_code)

        finally:
            cleanup_test_user(self.db, admin_user.id)
            cleanup_test_user(self.db, teacher_user.id)
            cleanup_test_user(self.db, joiner_student.id)
            cleanup_test_user(self.db, ta_applicant.id)


if __name__ == "__main__":
    unittest.main()
