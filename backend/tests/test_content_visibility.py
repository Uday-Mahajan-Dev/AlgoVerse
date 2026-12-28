import os
import unittest
import uuid
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token, get_password_hash
from app.db.session import SessionLocal
from app.main import app
from app.models.custom_problem import CustomProblem
from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.quiz import Quiz
from app.models.quiz_question import QuizQuestion
from app.models.role import Role
from app.models.student_teacher import StudentTeacher
from app.models.submission import Submission
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from tests import cleanup_test_user, enforce_test_db


class TestContentVisibility(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        enforce_test_db()
        cls.client = TestClient(app)

    def setUp(self):
        self.db = SessionLocal()
        self.created_user_ids = []
        self.created_inst_ids = []
        self.student_role = self.db.scalar(select(Role).where(Role.name == "STUDENT"))
        self.teacher_role = self.db.scalar(select(Role).where(Role.name == "TEACHER"))
        self.admin_role = self.db.scalar(select(Role).where(Role.name == "ADMIN"))

    def tearDown(self):
        for uid in self.created_user_ids:
            try:
                cleanup_test_user(self.db, uid)
            except Exception:
                self.db.rollback()

        for iid in self.created_inst_ids:
            try:
                from sqlalchemy import delete
                from app.models.department import Department
                self.db.execute(delete(Department).where(Department.institution_id == iid))
                self.db.execute(delete(Institution).where(Institution.id == iid))
                self.db.commit()
            except Exception:
                self.db.rollback()

        self.db.close()

    def _create_user(self, role_name: str, email_prefix: str) -> tuple[User, str]:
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
            hashed_password=get_password_hash("Pass123!"),
            first_name="Test",
            last_name="User",
            role_id=role.id,
            is_active=True,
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
            institution_name="Tech University",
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

    def _create_institution(self, name: str) -> Institution:
        inst = Institution(
            name=name,
            city="Tech City",
            state="State",
            address="Campus 1",
            status="VERIFIED",
        )
        self.db.add(inst)
        self.db.commit()
        self.db.refresh(inst)
        self.created_inst_ids.append(inst.id)
        return inst

    def _add_member(self, user_id: uuid.UUID, inst_id: uuid.UUID, role: str, verif: str):
        im = InstitutionMember(
            user_id=user_id,
            institution_id=inst_id,
            role_in_institution=role,
            verification=verif,
            joined_at=datetime.now(timezone.utc),
        )
        self.db.add(im)
        self.db.commit()
        return im

    def test_visibility_matrix_custom_problem(self):
        # 1. Setup Faculty and Institution
        fac_user, fac_token = self._create_faculty("vis_fac")
        inst = self._create_institution("Visibility College")
        self._add_member(fac_user.id, inst.id, "FACULTY", "ADMIN_VERIFIED")

        # 2. Setup Students:
        # stu_mentee: approved classroom mentee
        stu_mentee, token_mentee = self._create_user("STUDENT", "stu_mentee")
        self.db.add(StudentTeacher(student_id=stu_mentee.id, teacher_id=fac_user.id))
        self.db.commit()

        # stu_inst_ver: same institution, EMAIL_VERIFIED, NOT mentee
        stu_inst_ver, token_inst_ver = self._create_user("STUDENT", "stu_inst_ver")
        self._add_member(stu_inst_ver.id, inst.id, "STUDENT", "EMAIL_VERIFIED")

        # stu_inst_unver: same institution, UNVERIFIED
        stu_inst_unver, token_inst_unver = self._create_user("STUDENT", "stu_inst_unver")
        self._add_member(stu_inst_unver.id, inst.id, "STUDENT", "UNVERIFIED")

        # stu_outsider: independent learner, no institution, NOT mentee
        stu_outsider, token_outsider = self._create_user("STUDENT", "stu_outsider")

        # --- A. PUBLIC PROBLEM ---
        res_pub = self.client.post(
            "/api/v1/problems/custom",
            json={
                "title": "Public Sorting Challenge",
                "description": "Sort numbers in ascending order.",
                "visibility": "PUBLIC",
                "test_cases": [{"input": "1 2", "expected": "1 2", "is_hidden": False, "explanation": "Simple sort"}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(res_pub.status_code, 201)
        prob_pub_id = res_pub.json()["id"]

        # All students can access public problem
        for tok in [token_mentee, token_inst_ver, token_inst_unver, token_outsider]:
            r = self.client.get(f"/api/v1/problems/custom/{prob_pub_id}", headers={"Authorization": f"Bearer {tok}"})
            self.assertEqual(r.status_code, 200)

        # --- B. INSTITUTION PROBLEM ---
        res_inst = self.client.post(
            "/api/v1/problems/custom",
            json={
                "title": "College Internal Challenge",
                "description": "Internal test for college students.",
                "visibility": "INSTITUTION",
                "institution_id": str(inst.id),
                "test_cases": [{"input": "2 3", "expected": "2 3", "is_hidden": False, "explanation": "Internal case"}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(res_inst.status_code, 201)
        prob_inst_id = res_inst.json()["id"]

        # Verified college member has access
        r_ver = self.client.get(f"/api/v1/problems/custom/{prob_inst_id}", headers={"Authorization": f"Bearer {token_inst_ver}"})
        self.assertEqual(r_ver.status_code, 200)

        # Unverified college member blocked (403)
        r_unver = self.client.get(f"/api/v1/problems/custom/{prob_inst_id}", headers={"Authorization": f"Bearer {token_inst_unver}"})
        self.assertEqual(r_unver.status_code, 403)

        # Outsider blocked (403)
        r_out = self.client.get(f"/api/v1/problems/custom/{prob_inst_id}", headers={"Authorization": f"Bearer {token_outsider}"})
        self.assertEqual(r_out.status_code, 403)

        # --- C. CLASSROOM PROBLEM ---
        res_class = self.client.post(
            "/api/v1/problems/custom",
            json={
                "title": "Classroom Only Challenge",
                "description": "Restricted strictly to my classroom mentees.",
                "visibility": "CLASSROOM",
                "test_cases": [{"input": "3 4", "expected": "3 4", "is_hidden": False, "explanation": "Classroom test"}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(res_class.status_code, 201)
        prob_class_id = res_class.json()["id"]

        # Approved mentee has access
        r_mentee = self.client.get(f"/api/v1/problems/custom/{prob_class_id}", headers={"Authorization": f"Bearer {token_mentee}"})
        self.assertEqual(r_mentee.status_code, 200)

        # Non-mentee (even verified from same college) blocked (403)
        r_non_mentee = self.client.get(f"/api/v1/problems/custom/{prob_class_id}", headers={"Authorization": f"Bearer {token_inst_ver}"})
        self.assertEqual(r_non_mentee.status_code, 403)

        # Outsider blocked (403)
        r_outsider_class = self.client.get(f"/api/v1/problems/custom/{prob_class_id}", headers={"Authorization": f"Bearer {token_outsider}"})
        self.assertEqual(r_outsider_class.status_code, 403)

    def test_visibility_matrix_quiz(self):
        fac_user, fac_token = self._create_faculty("vis_quiz_fac")
        inst = self._create_institution("Quiz College")
        self._add_member(fac_user.id, inst.id, "FACULTY", "ADMIN_VERIFIED")

        stu_mentee, token_mentee = self._create_user("STUDENT", "q_mentee")
        self.db.add(StudentTeacher(student_id=stu_mentee.id, teacher_id=fac_user.id))
        self.db.commit()

        stu_inst_ver, token_inst_ver = self._create_user("STUDENT", "q_inst_ver")
        self._add_member(stu_inst_ver.id, inst.id, "STUDENT", "EMAIL_VERIFIED")

        stu_outsider, token_outsider = self._create_user("STUDENT", "q_outsider")

        # 1. Public Quiz
        q_pub_res = self.client.post(
            "/api/v1/quizzes",
            json={
                "title": "Public Data Structures Quiz",
                "description": "Open to all students",
                "visibility": "PUBLIC",
                "questions": [{"question_text": "Time complexity of binary search?", "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"], "correct_option_index": 1}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(q_pub_res.status_code, 201)
        q_pub_id = q_pub_res.json()["id"]

        r_pub = self.client.get(f"/api/v1/quizzes/{q_pub_id}", headers={"Authorization": f"Bearer {token_outsider}"})
        self.assertEqual(r_pub.status_code, 200)

        # 2. Institution Quiz
        q_inst_res = self.client.post(
            "/api/v1/quizzes",
            json={
                "title": "College Midterm Quiz",
                "description": "Restricted to college",
                "visibility": "INSTITUTION",
                "institution_id": str(inst.id),
                "questions": [{"question_text": "What is a queue?", "options": ["FIFO", "LIFO", "None", "Both"], "correct_option_index": 0}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(q_inst_res.status_code, 201)
        q_inst_id = q_inst_res.json()["id"]

        # Verified college student: allowed
        self.assertEqual(self.client.get(f"/api/v1/quizzes/{q_inst_id}", headers={"Authorization": f"Bearer {token_inst_ver}"}).status_code, 200)
        # Outsider: blocked
        self.assertEqual(self.client.get(f"/api/v1/quizzes/{q_inst_id}", headers={"Authorization": f"Bearer {token_outsider}"}).status_code, 403)

        # 3. Classroom Quiz
        q_class_res = self.client.post(
            "/api/v1/quizzes",
            json={
                "title": "Mentee Homework Quiz",
                "description": "For my mentees only",
                "visibility": "CLASSROOM",
                "questions": [{"question_text": "What is a stack?", "options": ["LIFO", "FIFO", "Random", "Tree"], "correct_option_index": 0}],
            },
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(q_class_res.status_code, 201)
        q_class_id = q_class_res.json()["id"]

        # Mentee: allowed
        self.assertEqual(self.client.get(f"/api/v1/quizzes/{q_class_id}", headers={"Authorization": f"Bearer {token_mentee}"}).status_code, 200)
        # Non-mentee: blocked
        self.assertEqual(self.client.get(f"/api/v1/quizzes/{q_class_id}", headers={"Authorization": f"Bearer {token_inst_ver}"}).status_code, 403)

    def test_explore_public_content(self):
        fac_user, fac_token = self._create_faculty("vis_exp_fac")
        stu_user, stu_token = self._create_user("STUDENT", "vis_exp_stu")

        # Create 1 public problem and 1 classroom problem
        self.client.post(
            "/api/v1/problems/custom",
            json={"title": "Explore Unique Searchable Problem", "description": "This is a detailed description of searchable problem", "visibility": "PUBLIC", "test_cases": [{"input": "a", "expected": "a", "is_hidden": False, "explanation": "test explanation"}]},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.client.post(
            "/api/v1/problems/custom",
            json={"title": "Private Secret Problem", "description": "This is a detailed description of secret problem", "visibility": "CLASSROOM", "test_cases": [{"input": "b", "expected": "b", "is_hidden": False, "explanation": "test explanation"}]},
            headers={"Authorization": f"Bearer {fac_token}"},
        )

        # Call explore endpoint
        res = self.client.get("/api/v1/explore/public-content?q=Searchable", headers={"Authorization": f"Bearer {stu_token}"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        titles = [p["title"] for p in data["problems"]]
        self.assertIn("Explore Unique Searchable Problem", titles)
        self.assertNotIn("Private Secret Problem", titles)

    def test_public_reach_analytics_separation(self):
        fac_user, fac_token = self._create_faculty("vis_reach_fac")
        stu_mentee, token_mentee = self._create_user("STUDENT", "reach_mentee")
        self.db.add(StudentTeacher(student_id=stu_mentee.id, teacher_id=fac_user.id))
        self.db.commit()

        stu_public, token_public = self._create_user("STUDENT", "reach_public")

        # Create public problem
        prob_res = self.client.post(
            "/api/v1/problems/custom",
            json={"title": "Public Reach Target", "description": "Solve me please and pass all test cases", "visibility": "PUBLIC", "test_cases": [{"input": "x", "expected": "x", "is_hidden": False, "explanation": "detailed explanation"}]},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(prob_res.status_code, 201)
        prob_id = uuid.UUID(prob_res.json()["id"])

        # Mentee submits AC
        self.db.add(Submission(student_id=stu_mentee.id, problem_id=prob_id, language="python", code="pass", verdict="AC", execution_time_ms=10, memory_used_kb=5000))
        # Public learner submits AC
        self.db.add(Submission(student_id=stu_public.id, problem_id=prob_id, language="python", code="pass", verdict="AC", execution_time_ms=10, memory_used_kb=5000))
        self.db.commit()

        # Query public reach endpoint
        reach_res = self.client.get("/api/v1/teachers/analytics/public-reach", headers={"Authorization": f"Bearer {fac_token}"})
        self.assertEqual(reach_res.status_code, 200)
        reach_data = reach_res.json()

        # Mentee MUST BE EXCLUDED: total_solves should be exactly 1 (the public learner)
        self.assertEqual(reach_data["total_solves"], 1)
        self.assertEqual(reach_data["unique_learners"], 1)


if __name__ == "__main__":
    unittest.main()
