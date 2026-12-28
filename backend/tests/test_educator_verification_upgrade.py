import unittest
import uuid
from datetime import date, timedelta

from app.db.session import SessionLocal
from app.models.department import Department
from app.models.educator_application import EducatorApplication
from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.role import Role
from app.models.user import User
from app.services.educator_application_service import EducatorApplicationService
from fastapi import HTTPException
from tests import enforce_test_db


class TestEducatorVerificationUpgrade(unittest.TestCase):
    def setUp(self):
        enforce_test_db()
        self.db = SessionLocal()

        # Get or create student role and admin role
        self.student_role = self.db.query(Role).filter_by(name="STUDENT").first()
        if not self.student_role:
            self.student_role = Role(id=uuid.uuid4(), name="STUDENT")
            self.db.add(self.student_role)

        self.admin_role = self.db.query(Role).filter_by(name="ADMIN").first()
        if not self.admin_role:
            self.admin_role = Role(id=uuid.uuid4(), name="ADMIN")
            self.db.add(self.admin_role)

        self.teacher_role = self.db.query(Role).filter_by(name="TEACHER").first()
        if not self.teacher_role:
            self.teacher_role = Role(id=uuid.uuid4(), name="TEACHER")
            self.db.add(self.teacher_role)

        # Admin user
        self.admin_user = User(
            id=uuid.uuid4(),
            username=f"admin_{uuid.uuid4().hex[:8]}",
            email=f"admin_{uuid.uuid4().hex[:8]}@algoverse.dev",
            hashed_password="pw",
            first_name="Admin",
            last_name="Test",
            role_id=self.admin_role.id,
            email_verified=True,
            is_active=True,
        )
        self.db.add(self.admin_user)

        # Test institution & department
        self.institution = Institution(
            id=uuid.uuid4(),
            name=f"Test Engineering College {uuid.uuid4().hex[:6]}",
            city="Mumbai",
            state="Maharashtra",
            email_domains=[f"tec_{uuid.uuid4().hex[:4]}.edu"],
            status="VERIFIED",
        )
        self.db.add(self.institution)
        self.db.flush()

        self.department = Department(
            id=uuid.uuid4(),
            institution_id=self.institution.id,
            name="Information Technology",
            code="IT",
        )
        self.db.add(self.department)
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        # Clean up
        self.db.query(EducatorApplication).filter(
            EducatorApplication.institution_name.ilike("Test Engineering College%")
        ).delete(synchronize_session=False)
        self.db.query(InstitutionMember).filter_by(institution_id=self.institution.id).delete()
        self.db.query(Department).filter_by(id=self.department.id).delete()
        self.db.query(Institution).filter_by(id=self.institution.id).delete()
        self.db.query(User).filter(User.id == self.admin_user.id).delete()
        self.db.commit()
        self.db.close()

    def _create_user(self, email_prefix="user") -> User:
        user = User(
            id=uuid.uuid4(),
            username=f"{email_prefix}_{uuid.uuid4().hex[:8]}",
            email=f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com",
            hashed_password="pw",
            first_name="Test",
            last_name="Applicant",
            role_id=self.student_role.id,
            email_verified=True,
            is_active=True,
        )
        self.db.add(user)
        self.db.commit()
        return user

    def test_application_without_any_evidence_raises_400(self):
        user = self._create_user("no_evidence")
        with self.assertRaises(HTTPException) as ctx:
            EducatorApplicationService.create_application_with_documents(
                db=self.db,
                user_id=user.id,
                requested_role="ASSISTANT",
                date_of_birth=date(1998, 1, 1),
                institution_name=self.institution.name,
                designation="Assistant Professor",
                subject_expertise="Algorithms",
                consent=True,
                raw_files=[],
                institution_id=self.institution.id,
                department_id=self.department.id,
            )
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Verification evidence required", ctx.exception.detail)

    def test_application_with_email_verified_only_allowed(self):
        user = self._create_user("email_verified")
        # Add verified institution membership
        member = InstitutionMember(
            id=uuid.uuid4(),
            user_id=user.id,
            institution_id=self.institution.id,
            department_id=self.department.id,
            role_in_institution="STUDENT",
            verification="EMAIL_VERIFIED",
            college_email=f"user@{self.institution.email_domains[0]}",
        )
        self.db.add(member)
        self.db.commit()

        # Submitting without files should succeed because email is verified
        app_resp = EducatorApplicationService.create_application_with_documents(
            db=self.db,
            user_id=user.id,
            requested_role="ASSISTANT",
            date_of_birth=date(1998, 1, 1),
            institution_name=self.institution.name,
            designation="Assistant Professor",
            subject_expertise="Algorithms",
            consent=True,
            raw_files=[],
            institution_id=self.institution.id,
            department_id=self.department.id,
        )
        self.assertEqual(app_resp.status, "PENDING")
        self.assertEqual(app_resp.institution_id, self.institution.id)
        self.assertEqual(app_resp.department_id, self.department.id)

    def test_needs_info_round_trip(self):
        user = self._create_user("needs_info_user")
        # Add verified membership for submission
        member = InstitutionMember(
            id=uuid.uuid4(),
            user_id=user.id,
            institution_id=self.institution.id,
            department_id=self.department.id,
            role_in_institution="STUDENT",
            verification="EMAIL_VERIFIED",
        )
        self.db.add(member)
        self.db.commit()

        app_resp = EducatorApplicationService.create_application_with_documents(
            db=self.db,
            user_id=user.id,
            requested_role="ASSISTANT",
            date_of_birth=date(1998, 1, 1),
            institution_name=self.institution.name,
            designation="Assistant Professor",
            subject_expertise="Algorithms",
            consent=True,
            raw_files=[],
            institution_id=self.institution.id,
            department_id=self.department.id,
        )
        self.assertEqual(app_resp.status, "PENDING")

        # Admin requests more info
        req_info_resp = EducatorApplicationService.request_more_info(
            db=self.db,
            application_id=app_resp.id,
            admin_user=self.admin_user,
            message="Please provide departmental appointment letter",
        )
        self.assertEqual(req_info_resp.status, "NEEDS_INFO")
        self.assertEqual(req_info_resp.admin_feedback, "Please provide departmental appointment letter")

        # Applicant provides reply
        reply_resp = EducatorApplicationService.provide_more_info(
            db=self.db,
            application_id=app_resp.id,
            user_id=user.id,
            message="Uploaded verification details",
        )
        self.assertEqual(reply_resp.status, "PENDING")
        self.assertIn("Uploaded verification details", reply_resp.admin_feedback)

    def test_approval_sets_institution_membership(self):
        user = self._create_user("approval_user")
        member = InstitutionMember(
            id=uuid.uuid4(),
            user_id=user.id,
            institution_id=self.institution.id,
            department_id=self.department.id,
            role_in_institution="STUDENT",
            verification="EMAIL_VERIFIED",
        )
        self.db.add(member)
        self.db.commit()

        app_resp = EducatorApplicationService.create_application_with_documents(
            db=self.db,
            user_id=user.id,
            requested_role="PROFESSOR",
            date_of_birth=date(1990, 1, 1),  # Age > 25
            institution_name=self.institution.name,
            designation="Professor",
            subject_expertise="Algorithms",
            consent=True,
            raw_files=[],
            institution_id=self.institution.id,
            department_id=self.department.id,
        )

        # Admin approves
        approved_resp = EducatorApplicationService.approve_application(
            db=self.db,
            application_id=app_resp.id,
            admin_user=self.admin_user,
        )
        self.assertEqual(approved_resp.status, "APPROVED")

        # Check user's institution membership
        updated_member = self.db.query(InstitutionMember).filter_by(
            user_id=user.id,
            institution_id=self.institution.id,
        ).first()
        self.assertIsNotNone(updated_member)
        self.assertEqual(updated_member.role_in_institution, "FACULTY")
        self.assertEqual(updated_member.verification, "ADMIN_VERIFIED")

    def test_old_application_without_institution_loads(self):
        user = self._create_user("old_app_user")
        old_app = EducatorApplication(
            id=uuid.uuid4(),
            user_id=user.id,
            requested_role="ASSISTANT",
            date_of_birth_at_application=date(1995, 1, 1),
            age_at_application=29,
            institution_name="Legacy University",
            institution_id=None,
            department_id=None,
            designation="Lecturer",
            subject_expertise="Math",
            status="PENDING",
        )
        self.db.add(old_app)
        self.db.commit()

        resp = EducatorApplicationService.get_user_application(db=self.db, user_id=user.id)
        self.assertIsNotNone(resp)
        self.assertIsNone(resp.institution_id)
        self.assertIsNone(resp.department_id)
        self.assertEqual(resp.institution_name, "Legacy University")


if __name__ == "__main__":
    unittest.main()
