import tests
from tests import cleanup_test_user
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.admin_audit_log import AdminAuditLog
from app.models.custom_problem import CustomProblem
from app.models.educator_application import EducatorApplication
from app.models.educator_application_document import EducatorApplicationDocument
from app.models.mentorship_request import MentorshipRequest
from app.models.notification import Notification
from app.models.professor_rating import ProfessorRating
from app.models.quiz import Quiz
from app.models.quiz_attempt import QuizAttempt
from app.models.role import Role
from app.models.student_teacher import StudentTeacher
from app.models.submission import Submission
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.services.supabase_storage_service import SupabaseStorageService


class TestAdminDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.db = SessionLocal()

        cls.student_role = cls.db.scalar(select(Role).where(Role.name == "STUDENT"))
        if not cls.student_role:
            cls.student_role = Role(name="STUDENT")
            cls.db.add(cls.student_role)
            cls.db.commit()

        cls.teacher_role = cls.db.scalar(select(Role).where(Role.name == "TEACHER"))
        if not cls.teacher_role:
            cls.teacher_role = Role(name="TEACHER")
            cls.db.add(cls.teacher_role)
            cls.db.commit()

        cls.admin_role = cls.db.scalar(select(Role).where(Role.name == "ADMIN"))
        if not cls.admin_role:
            cls.admin_role = Role(name="ADMIN")
            cls.db.add(cls.admin_role)
            cls.db.commit()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def setUp(self):
        self.created_user_ids = []
        self.storage_patch = patch.object(
            SupabaseStorageService, "create_signed_url", return_value="https://storage.mock/signed-doc.pdf?token=123"
        )
        self.storage_patch.start()

    def tearDown(self):
        self.storage_patch.stop()
        for uid in getattr(self, "created_user_ids", []):
            cleanup_test_user(self.db, uid)

    def _create_user(self, role_name: str, prefix: str, dob: date | None = None) -> tuple[User, str]:
        role = (
            self.student_role
            if role_name == "STUDENT"
            else (self.admin_role if role_name == "ADMIN" else self.teacher_role)
        )
        suffix = uuid4().hex[:6]
        user = User(
            username=f"{prefix}_{suffix}",
            email=f"{prefix}_{suffix}@example.com",
            hashed_password="hashed_pw_test",
            first_name=prefix.capitalize(),
            last_name="Tester",
            role_id=role.id,
            is_active=True,
            date_of_birth=dob or date(1990, 1, 1),
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        self.created_user_ids.append(user.id)
        token = create_access_token(subject=str(user.id))
        return user, token

    def _create_faculty(
        self,
        prefix: str,
        is_verified: bool = True,
        status: str = "VERIFIED",
        institution: str = "Algo University",
        class_code: str | None = None,
    ) -> tuple[User, TeacherProfile, str]:
        user, token = self._create_user("TEACHER", prefix, dob=date(1985, 5, 20))
        code = class_code or f"CLS_{uuid4().hex[:4].upper()}"
        profile = TeacherProfile(
            user_id=user.id,
            institution_name=institution,
            designation="Professor",
            subject_expertise="Algorithms",
            class_code=code,
            is_verified=is_verified,
            status=status,
            is_class_active=(status != "REMOVED"),
            max_students=50,
        )
        self.db.add(profile)
        self.db.commit()
        self.db.refresh(profile)
        return user, profile, token

    def test_overview_counts(self):
        """GET /api/v1/admin/overview returns correct counts."""
        admin, admin_token = self._create_user("ADMIN", "admin_ov")
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Create 1 student, 1 verified faculty, 1 pending app
        student, _ = self._create_user("STUDENT", "student_ov")
        fac_user, fac_profile, _ = self._create_faculty("prof_ov", is_verified=True, status="VERIFIED")

        app_rec = EducatorApplication(
            user_id=student.id,
            requested_role="PROFESSOR",
            date_of_birth_at_application=date(1992, 1, 1),
            age_at_application=34,
            institution_name="Test College",
            designation="Professor",
            subject_expertise="Math",
            status="PENDING",
            consent_at=datetime.now(timezone.utc),
        )
        self.db.add(app_rec)
        self.db.commit()

        resp = self.client.get("/api/v1/admin/overview", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()

        self.assertGreaterEqual(data["total_users"], 3)
        self.assertGreaterEqual(data["students"], 1)
        self.assertGreaterEqual(data["verified_educators"], 1)
        self.assertGreaterEqual(data["pending_applications"], 1)
        self.assertIn("active_users_this_week", data)
        self.assertIn("submissions_today", data)
        self.assertIn("quizzes_taken_this_week", data)
        self.assertIn("new_signups_this_week", data)

    def test_search_and_pagination(self):
        """Search by name/email/institution and verify pagination."""
        admin, admin_token = self._create_user("ADMIN", "admin_search")
        headers = {"Authorization": f"Bearer {admin_token}"}

        unique_inst = f"SpecialTech_{uuid4().hex[:6]}"
        u1, p1, _ = self._create_faculty("prof_alpha", institution=unique_inst)
        u2, p2, _ = self._create_faculty("prof_beta", institution=unique_inst)

        # 1. Search educators by institution
        resp = self.client.get(f"/api/v1/admin/educators?q={unique_inst}", headers=headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["items"]), 2)

        # 2. Search educators by name
        resp_name = self.client.get(f"/api/v1/admin/educators?q={u1.first_name}", headers=headers)
        self.assertEqual(resp_name.status_code, 200)
        self.assertGreaterEqual(resp_name.json()["total"], 1)

        # 3. Search educators by email
        resp_email = self.client.get(f"/api/v1/admin/educators?q={u2.email}", headers=headers)
        self.assertEqual(resp_email.status_code, 200)
        self.assertEqual(resp_email.json()["total"], 1)

        # 4. Pagination (page_size = 1)
        resp_p1 = self.client.get(f"/api/v1/admin/educators?q={unique_inst}&page=1&page_size=1", headers=headers)
        self.assertEqual(resp_p1.status_code, 200)
        d_p1 = resp_p1.json()
        self.assertEqual(d_p1["page"], 1)
        self.assertEqual(d_p1["page_size"], 1)
        self.assertEqual(d_p1["total"], 2)
        self.assertEqual(d_p1["total_pages"], 2)
        self.assertEqual(len(d_p1["items"]), 1)

        resp_p2 = self.client.get(f"/api/v1/admin/educators?q={unique_inst}&page=2&page_size=1", headers=headers)
        self.assertEqual(resp_p2.status_code, 200)
        d_p2 = resp_p2.json()
        self.assertEqual(d_p2["page"], 2)
        self.assertEqual(len(d_p2["items"]), 1)
        self.assertNotEqual(d_p1["items"][0]["id"], d_p2["items"][0]["id"])

    def test_faculty_detail(self):
        """GET /api/v1/admin/educators/{teacher_id} returns full faculty profile."""
        admin, admin_token = self._create_user("ADMIN", "admin_detail")
        headers = {"Authorization": f"Bearer {admin_token}"}

        teacher, profile, _ = self._create_faculty("prof_detail", is_verified=True, status="VERIFIED")
        student, _ = self._create_user("STUDENT", "student_detail")

        # Add 1 approved mentee
        st = StudentTeacher(student_id=student.id, teacher_id=teacher.id)
        self.db.add(st)

        # Add 1 custom problem & 1 quiz
        prob = CustomProblem(
            teacher_id=teacher.id,
            title="Two Sum Special",
            description="Find two numbers",
            starter_code="",
            test_cases=[],
            is_published=True,
            visibility="CLASS_ONLY",
        )
        self.db.add(prob)

        quiz = Quiz(
            teacher_id=teacher.id,
            title="Algorithms Quiz 1",
            is_published=True,
            visibility="CLASS_ONLY",
        )
        self.db.add(quiz)

        # Add 1 rating
        rating = ProfessorRating(
            teacher_id=teacher.id,
            student_id=student.id,
            rating=5,
            comment="Awesome professor!",
        )
        self.db.add(rating)

        # Add application and document
        app_rec = EducatorApplication(
            user_id=teacher.id,
            requested_role="PROFESSOR",
            date_of_birth_at_application=date(1985, 5, 20),
            age_at_application=40,
            institution_name=profile.institution_name,
            designation="Professor",
            subject_expertise="Algorithms",
            status="APPROVED",
            reviewed_by=admin.id,
            reviewed_at=datetime.now(timezone.utc),
            consent_at=datetime.now(timezone.utc),
        )
        self.db.add(app_rec)
        self.db.flush()

        doc = EducatorApplicationDocument(
            application_id=app_rec.id,
            document_type="AADHAAR_MASKED",
            storage_path="mock/path/id.jpg",
            original_filename="aadhaar.jpg",
            mime_type="image/jpeg",
            size_bytes=1024,
            sha256="abc123hash",
        )
        self.db.add(doc)
        self.db.commit()

        resp = self.client.get(f"/api/v1/admin/educators/{teacher.id}", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()

        self.assertEqual(data["teacher_id"], str(teacher.id))
        self.assertEqual(data["status"], "VERIFIED")
        self.assertEqual(data["approved_mentees_count"], 1)
        self.assertEqual(data["published_problems_count"], 1)
        self.assertEqual(data["published_quizzes_count"], 1)
        self.assertEqual(data["average_rating"], 5.0)
        self.assertEqual(len(data["applications"]), 1)
        self.assertEqual(len(data["documents"]), 1)
        self.assertFalse(data["documents"][0]["is_purged"])

    def test_faculty_document_url_and_purged_410(self):
        """GET signed URL for faculty document; purged document returns 410."""
        admin, admin_token = self._create_user("ADMIN", "admin_doc_test")
        headers = {"Authorization": f"Bearer {admin_token}"}

        teacher, profile, _ = self._create_faculty("prof_doc_test", is_verified=True, status="VERIFIED")

        app_rec = EducatorApplication(
            user_id=teacher.id,
            requested_role="PROFESSOR",
            date_of_birth_at_application=date(1985, 5, 20),
            age_at_application=40,
            institution_name="MIT",
            designation="Professor",
            subject_expertise="Algorithms",
            status="APPROVED",
            consent_at=datetime.now(timezone.utc),
        )
        self.db.add(app_rec)
        self.db.flush()

        # Active doc
        doc_active = EducatorApplicationDocument(
            application_id=app_rec.id,
            document_type="PASSPORT",
            storage_path="mock/passport.pdf",
            original_filename="passport.pdf",
            mime_type="application/pdf",
            size_bytes=2048,
            sha256="hash123",
        )
        # Purged doc
        doc_purged = EducatorApplicationDocument(
            application_id=app_rec.id,
            document_type="COLLEGE_ID",
            storage_path="mock/id.jpg",
            original_filename="id.jpg",
            mime_type="image/jpeg",
            size_bytes=1024,
            sha256="hash456",
            deleted_at=datetime.now(timezone.utc),
        )
        self.db.add_all([doc_active, doc_purged])
        self.db.commit()

        # Active doc -> 200 + signed URL + audit log entry
        resp_act = self.client.get(
            f"/api/v1/admin/educators/{teacher.id}/documents/{doc_active.id}/url",
            headers=headers,
        )
        self.assertEqual(resp_act.status_code, 200, resp_act.text)
        self.assertIn("https://storage.mock", resp_act.json()["signed_url"])

        # Check audit log entry was created
        audit_entry = self.db.scalar(
            select(AdminAuditLog).where(
                AdminAuditLog.target_id == str(doc_active.id),
                AdminAuditLog.action == "VIEW_DOCUMENT",
            )
        )
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.admin_id, admin.id)

        # Purged doc -> 410 Gone
        resp_purge = self.client.get(
            f"/api/v1/admin/educators/{teacher.id}/documents/{doc_purged.id}/url",
            headers=headers,
        )
        self.assertEqual(resp_purge.status_code, 410, resp_purge.text)
        self.assertIn("Document deleted after review", resp_purge.text)

    def test_remove_faculty_lifecycle(self):
        """Remove faculty: role switches to STUDENT, class code inactive, mentorships ENDED,
        content unpublished, submissions/XP kept, notification and audit log created."""
        admin, admin_token = self._create_user("ADMIN", "admin_rem")
        headers = {"Authorization": f"Bearer {admin_token}"}

        teacher, profile, _ = self._create_faculty("prof_rem", is_verified=True, status="VERIFIED")
        student, s_token = self._create_user("STUDENT", "student_rem")

        # 1. Active StudentTeacher link & approved MentorshipRequest
        m_req = MentorshipRequest(
            student_id=student.id,
            teacher_id=teacher.id,
            status="APPROVED",
        )
        self.db.add(m_req)
        self.db.flush()

        st = StudentTeacher(student_id=student.id, teacher_id=teacher.id, request_id=m_req.id)
        self.db.add(st)

        # 2. Pending mentorship request from another student
        student_pending, _ = self._create_user("STUDENT", "student_pend_rem")
        m_req_pending = MentorshipRequest(
            student_id=student_pending.id,
            teacher_id=teacher.id,
            status="PENDING",
        )
        self.db.add(m_req_pending)

        # 3. Custom problem + submission + XP
        prob = CustomProblem(
            teacher_id=teacher.id,
            title="Problem To Unpublish",
            description="desc",
            starter_code="",
            test_cases=[],
            is_published=True,
            visibility="CLASS_ONLY",
        )
        self.db.add(prob)
        self.db.flush()

        sub = Submission(
            student_id=student.id,
            problem_id=prob.id,
            language="python",
            code="print(1)",
            verdict="ACCEPTED",
            xp_awarded=50,
        )
        self.db.add(sub)

        # 4. Quiz
        quiz = Quiz(
            teacher_id=teacher.id,
            title="Quiz To Unpublish",
            is_published=True,
            visibility="CLASS_ONLY",
        )
        self.db.add(quiz)
        self.db.commit()

        # Execute removal
        remove_payload = {"reason": "Educator violated code of conduct and policy guidelines."}
        resp = self.client.post(
            f"/api/v1/admin/educators/{teacher.id}/remove",
            json=remove_payload,
            headers=headers,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["status"], "REMOVED")

        # Assertions on database state
        self.db.refresh(teacher)
        self.db.refresh(profile)

        # A. Role switched to STUDENT
        self.assertEqual(teacher.role.name, "STUDENT")

        # B. Teacher profile updated
        self.assertEqual(profile.status, "REMOVED")
        self.assertFalse(profile.is_verified)
        self.assertFalse(profile.is_class_active)

        # C. Class code deactivated (join attempt rejected with 400)
        s_headers = {"Authorization": f"Bearer {s_token}"}
        join_resp = self.client.post(
            "/api/v1/teachers/join-class",
            json={"class_code": profile.class_code},
            headers=s_headers,
        )
        self.assertEqual(join_resp.status_code, 400)
        self.assertIn("This classroom is no longer active", join_resp.text)

        # D. Mentorship requests: approved -> ENDED, pending -> REJECTED
        self.db.refresh(m_req)
        self.assertEqual(m_req.status, "ENDED")
        self.db.refresh(m_req_pending)
        self.assertEqual(m_req_pending.status, "REJECTED")

        # E. StudentTeacher link deleted
        st_link = self.db.scalar(
            select(StudentTeacher).where(StudentTeacher.teacher_id == teacher.id)
        )
        self.assertIsNone(st_link)

        # F. Problems & Quizzes unpublished
        self.db.refresh(prob)
        self.assertFalse(prob.is_published)
        self.db.refresh(quiz)
        self.assertFalse(quiz.is_published)

        # G. Past submission and XP kept intact
        self.db.refresh(sub)
        self.assertEqual(sub.verdict, "ACCEPTED")
        self.assertEqual(sub.xp_awarded, 50)

        # H. In-app notifications sent
        notifs = self.db.scalars(
            select(Notification).where(
                (Notification.user_id == teacher.id) | (Notification.user_id == student.id)
            )
        ).all()
        t_notifs = [n for n in notifs if n.user_id == teacher.id]
        s_notifs = [n for n in notifs if n.user_id == student.id]
        self.assertTrue(any("violated code of conduct" in n.message for n in t_notifs))
        self.assertTrue(any("is no longer active on AlgoVerse" in n.message for n in s_notifs))

        # I. Audit entry created
        audit = self.db.scalar(
            select(AdminAuditLog).where(
                AdminAuditLog.target_id == str(teacher.id),
                AdminAuditLog.action == "REMOVE_FACULTY",
            )
        )
        self.assertIsNotNone(audit)
        self.assertEqual(audit.admin_id, admin.id)

        # J. Removing already removed teacher -> 409
        resp_409 = self.client.post(
            f"/api/v1/admin/educators/{teacher.id}/remove",
            json=remove_payload,
            headers=headers,
        )
        self.assertEqual(resp_409.status_code, 409)

    def test_remove_guards_self_and_admin(self):
        """Admin cannot remove themselves or another admin -> 400."""
        admin1, token1 = self._create_user("ADMIN", "admin_g1")
        admin2, _ = self._create_user("ADMIN", "admin_g2")
        headers = {"Authorization": f"Bearer {token1}"}

        # 1. Remove self -> 400
        resp_self = self.client.post(
            f"/api/v1/admin/educators/{admin1.id}/remove",
            json={"reason": "Self removal test"},
            headers=headers,
        )
        self.assertEqual(resp_self.status_code, 400)
        self.assertIn("themselves", resp_self.text)

        # 2. Remove another admin -> 400
        resp_other_admin = self.client.post(
            f"/api/v1/admin/educators/{admin2.id}/remove",
            json={"reason": "Remove other admin test"},
            headers=headers,
        )
        self.assertEqual(resp_other_admin.status_code, 400)
        self.assertIn("administrator", resp_other_admin.text)

    def test_non_admin_forbidden_on_all_endpoints(self):
        """Non-admin users receive 403 on every admin endpoint."""
        student, student_token = self._create_user("STUDENT", "student_403")
        headers = {"Authorization": f"Bearer {student_token}"}
        fake_id = uuid4()

        endpoints = [
            ("GET", "/api/v1/admin/overview"),
            ("GET", "/api/v1/admin/me"),
            ("GET", "/api/v1/admin/educator-applications"),
            ("GET", "/api/v1/admin/educators"),
            ("GET", f"/api/v1/admin/educators/{fake_id}"),
            ("GET", f"/api/v1/admin/educators/{fake_id}/documents/{fake_id}/url"),
            ("POST", f"/api/v1/admin/educators/{fake_id}/remove"),
            ("GET", "/api/v1/admin/users"),
            ("GET", "/api/v1/admin/audit-log"),
        ]

        for method, path in endpoints:
            if method == "GET":
                resp = self.client.get(path, headers=headers)
            else:
                resp = self.client.post(path, json={"reason": "Test reason"}, headers=headers)
            self.assertEqual(
                resp.status_code,
                403,
                f"Expected 403 for {method} {path}, got {resp.status_code}: {resp.text}",
            )


if __name__ == "__main__":
    unittest.main()
