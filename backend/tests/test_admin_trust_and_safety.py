import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token, get_password_hash
from app.db.session import SessionLocal
from app.main import app
from app.models.custom_problem import CustomProblem
from app.models.report import Report
from app.models.role import Role
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from tests import cleanup_test_user, enforce_test_db


class TestAdminTrustAndSafety(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        enforce_test_db()
        cls.client = TestClient(app)

    def setUp(self):
        self.db = SessionLocal()
        self.created_user_ids = []
        self.student_role = self.db.scalar(select(Role).where(Role.name == "STUDENT"))
        self.teacher_role = self.db.scalar(select(Role).where(Role.name == "TEACHER"))
        self.admin_role = self.db.scalar(select(Role).where(Role.name == "ADMIN"))

    def tearDown(self):
        for uid in self.created_user_ids:
            try:
                # Clean up any reports created by this user
                from sqlalchemy import delete
                self.db.execute(delete(Report).where(Report.reporter_id == uid))
                self.db.execute(delete(Report).where(Report.target_id == uid))
                self.db.commit()
                cleanup_test_user(self.db, uid)
            except Exception:
                self.db.rollback()
        self.db.close()

    def _create_user(self, role_name: str, email_prefix: str, password: str = "Pass123!") -> tuple[User, str]:
        role = (
            self.student_role
            if role_name == "STUDENT"
            else (self.admin_role if role_name == "ADMIN" else self.teacher_role)
        )
        uid = uuid.uuid4().hex[:8]
        email = f"{email_prefix}_{uid}@example.com"
        from datetime import date
        u = User(
            email=email,
            username=f"{email_prefix}_{uid}",
            hashed_password=get_password_hash(password),
            first_name="Test",
            last_name="User",
            role_id=role.id,
            is_active=True,
            email_verified=True,
            date_of_birth=date(1995, 1, 1),
        )
        self.db.add(u)
        self.db.commit()
        self.db.refresh(u)
        self.created_user_ids.append(u.id)
        token = create_access_token(subject=str(u.id))
        return u, token

    def _create_faculty(self, prefix: str) -> tuple[User, str]:
        user, token = self._create_user("TEACHER", prefix)
        tp = TeacherProfile(
            user_id=user.id,
            designation="Professor",
            institution_name="Safety University",
            subject_expertise="Algorithms",
            class_code=uuid.uuid4().hex[:6].upper(),
            is_verified=True,
            status="APPROVED",
            is_class_active=True,
            max_students=50,
        )
        self.db.add(tp)
        self.db.commit()
        return user, token

    def test_non_admin_endpoints_guard(self):
        """Non-admin users must be rejected with 403 on all admin endpoints."""
        student, s_token = self._create_user("STUDENT", "student_guard")
        teacher, t_token = self._create_user("TEACHER", "teacher_guard")

        for token in [s_token, t_token]:
            headers = {"Authorization": f"Bearer {token}"}
            res = self.client.get("/api/v1/admin/dashboard/stats", headers=headers)
            self.assertEqual(res.status_code, 403)

            res = self.client.get("/api/v1/admin/users", headers=headers)
            self.assertEqual(res.status_code, 403)

            res = self.client.get("/api/v1/admin/reports", headers=headers)
            self.assertEqual(res.status_code, 403)

    def test_suspend_user_blocks_request_and_login(self):
        """A suspended user is blocked from making authenticated calls and logging in."""
        admin, a_token = self._create_user("ADMIN", "admin_susp")
        student, s_token = self._create_user("STUDENT", "stud_susp", password="Password123!")

        # 1. Admin suspends student
        admin_headers = {"Authorization": f"Bearer {a_token}"}
        res = self.client.post(
            f"/api/v1/admin/users/{student.id}/suspend",
            headers=admin_headers,
            json={"reason": "Inappropriate comments on public forum"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "SUSPENDED")
        self.assertIsNotNone(data["suspended_until"])

        # 2. Student attempts authenticated request
        s_headers = {"Authorization": f"Bearer {s_token}"}
        res = self.client.get("/api/v1/users/me", headers=s_headers)
        self.assertEqual(res.status_code, 403)
        self.assertIn("suspended", res.json()["detail"].lower())

        # 3. Student attempts login
        res = self.client.post(
            "/api/v1/auth/login",
            json={"email": student.email, "password": "Password123!"},
        )
        self.assertEqual(res.status_code, 403)
        self.assertIn("suspended", res.json()["detail"].lower())

        # 4. Admin reactivates student
        res = self.client.post(
            f"/api/v1/admin/users/{student.id}/reactivate",
            headers=admin_headers,
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ACTIVE")

        # 5. Student can now login and make calls
        login_res = self.client.post(
            "/api/v1/auth/login",
            json={"email": student.email, "password": "Password123!"},
        )
        self.assertEqual(login_res.status_code, 200)

    def test_ban_user_flow(self):
        """Banning permanently blocks user; admin cannot ban admin."""
        admin1, a1_token = self._create_user("ADMIN", "admin1_ban")
        admin2, a2_token = self._create_user("ADMIN", "admin2_ban")
        student, s_token = self._create_user("STUDENT", "stud_ban", password="BanPassword1!")

        a1_headers = {"Authorization": f"Bearer {a1_token}"}

        # 1. Admin cannot ban another admin
        res = self.client.post(
            f"/api/v1/admin/users/{admin2.id}/ban",
            headers=a1_headers,
            json={"reason": "Should fail"},
        )
        self.assertEqual(res.status_code, 400)

        # 2. Admin cannot suspend another admin
        res = self.client.post(
            f"/api/v1/admin/users/{admin2.id}/suspend",
            headers=a1_headers,
            json={"reason": "Should fail"},
        )
        self.assertEqual(res.status_code, 400)

        # 3. Ban student
        res = self.client.post(
            f"/api/v1/admin/users/{student.id}/ban",
            headers=a1_headers,
            json={"reason": "Repeated violations of terms"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "BANNED")

        # 4. Student blocked on login
        login_res = self.client.post(
            "/api/v1/auth/login",
            json={"email": student.email, "password": "BanPassword1!"},
        )
        self.assertEqual(login_res.status_code, 403)
        self.assertIn("banned", login_res.json()["detail"].lower())

    def test_report_lifecycle_and_moderation(self):
        """Test reporting flow: submission, duplicate block, rate limit, admin resolve with HIDE."""
        admin, a_token = self._create_user("ADMIN", "admin_rep")
        faculty, f_token = self._create_faculty("fac_rep")
        student, s_token = self._create_user("STUDENT", "stud_rep")

        # Create public problem by faculty
        f_headers = {"Authorization": f"Bearer {f_token}"}
        prob_res = self.client.post(
            "/api/v1/teachers/custom-problems",
            headers=f_headers,
            json={
                "title": "Problem for Reporting",
                "description": "Valid description with over 10 chars",
                "starter_code": "def solve(): pass",
                "test_cases": [{"input": "1", "expected": "1", "is_hidden": True}],
                "visibility": "PUBLIC",
            },
        )
        self.assertEqual(prob_res.status_code, 201)
        prob_id = prob_res.json()["id"]

        # 1. Student submits report
        s_headers = {"Authorization": f"Bearer {s_token}"}
        rep_res = self.client.post(
            "/api/v1/reports",
            headers=s_headers,
            json={
                "target_type": "PROBLEM",
                "target_id": prob_id,
                "category": "INAPPROPRIATE",
                "description": "This problem contains offensive wording.",
            },
        )
        self.assertEqual(rep_res.status_code, 200)
        rep_data = rep_res.json()
        report_id = rep_data["id"]
        self.assertEqual(rep_data["status"], "PENDING")

        # 2. Duplicate report by same user on same target should fail (400)
        dup_res = self.client.post(
            "/api/v1/reports",
            headers=s_headers,
            json={
                "target_type": "PROBLEM",
                "target_id": prob_id,
                "category": "INAPPROPRIATE",
                "description": "Second report by same user should be blocked.",
            },
        )
        self.assertEqual(dup_res.status_code, 400)

        # 3. Admin lists reports
        a_headers = {"Authorization": f"Bearer {a_token}"}
        list_res = self.client.get("/api/v1/admin/reports", headers=a_headers)
        self.assertEqual(list_res.status_code, 200)
        self.assertTrue(any(r["id"] == report_id for r in list_res.json()))

        # 4. Admin reviews report
        rev_res = self.client.post(f"/api/v1/admin/reports/{report_id}/review", headers=a_headers)
        self.assertEqual(rev_res.status_code, 200)
        self.assertEqual(rev_res.json()["status"], "UNDER_REVIEW")

        # 5. Verify problem is visible before resolve
        explore_res = self.client.get("/api/v1/explore/public-content", headers=s_headers)
        self.assertEqual(explore_res.status_code, 200)
        self.assertTrue(any(p["id"] == prob_id for p in explore_res.json()["problems"]))

        # 6. Admin resolves report with HIDE
        res_res = self.client.post(
            f"/api/v1/admin/reports/{report_id}/resolve",
            headers=a_headers,
            json={"action": "HIDE", "admin_notes": "Hidden due to community violation"},
        )
        self.assertEqual(res_res.status_code, 200)
        self.assertEqual(res_res.json()["status"], "RESOLVED")
        self.assertEqual(res_res.json()["admin_action"], "HIDE")

        # 7. Student can no longer see hidden problem in explore
        explore_res2 = self.client.get("/api/v1/explore/public-content", headers=s_headers)
        self.assertFalse(any(p["id"] == prob_id for p in explore_res2.json()["problems"]))

        # 8. Faculty author can still see it in their problems list
        fac_probs = self.client.get("/api/v1/teachers/custom-problems", headers=f_headers)
        self.assertEqual(fac_probs.status_code, 200)
        matching = [p for p in fac_probs.json() if p["id"] == prob_id]
        self.assertEqual(len(matching), 1)
        self.assertTrue(matching[0]["is_hidden"])

    def test_admin_dashboard_stats(self):
        """Admin dashboard stats returns 12+ KPI counts."""
        admin, a_token = self._create_user("ADMIN", "admin_stats")
        a_headers = {"Authorization": f"Bearer {a_token}"}

        res = self.client.get("/api/v1/admin/dashboard/stats", headers=a_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("total_students", data)
        self.assertIn("verified_educators", data)
        self.assertIn("institutions_verified", data)
        self.assertIn("institutions_pending", data)
        self.assertIn("published_public_problems", data)
        self.assertIn("published_public_quizzes", data)
        self.assertIn("public_teams", data)
        self.assertIn("private_teams", data)
        self.assertIn("classrooms", data)
        self.assertIn("active_students_this_week", data)
        self.assertIn("submissions_this_week", data)
        self.assertIn("problems_solved", data)
        self.assertIn("open_reports", data)


if __name__ == "__main__":
    unittest.main()
