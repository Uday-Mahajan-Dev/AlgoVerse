import tests
from tests import cleanup_test_user
import unittest
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.mentorship_request import MentorshipRequest
from app.models.notification import Notification
from app.models.professor_rating import ProfessorRating
from app.models.role import Role
from app.models.student_teacher import StudentTeacher
from app.models.teacher_profile import TeacherProfile
from app.models.team import Team
from app.models.team_announcement import TeamAnnouncement
from app.models.team_member import TeamMember
from app.models.user import User
from app.services.admin_dashboard_service import AdminDashboardService


class TestTeamsSystem(unittest.TestCase):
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

    def tearDown(self):
        for uid in getattr(self, "created_user_ids", []):
            cleanup_test_user(self.db, uid)

    def _create_user(self, role_name: str, prefix: str) -> tuple[User, str]:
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
            date_of_birth=date(1995, 1, 1),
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
        institution: str = "Algo Academy",
        class_code: str | None = None,
    ) -> tuple[User, TeacherProfile, str]:
        user, token = self._create_user("TEACHER", prefix)
        code = class_code or f"CLS_{uuid4().hex[:4].upper()}"
        profile = TeacherProfile(
            user_id=user.id,
            institution_name=institution,
            designation="Professor",
            subject_expertise="Algorithms & DS",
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

    # -------------------------------------------------------------------------
    # 1. Team Creation & Verification Gates
    # -------------------------------------------------------------------------

    def test_verified_faculty_can_create_public_and_private_teams(self):
        fac_user, _, token = self._create_faculty("fac_create", is_verified=True)
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Create Public team
        pub_res = self.client.post(
            "/api/v1/teams",
            json={
                "name": "Public Graph Theory",
                "description": "Open group for graph algorithms",
                "subject": "Graphs",
                "visibility": "PUBLIC",
            },
            headers=headers,
        )
        self.assertEqual(pub_res.status_code, 201)
        pub_data = pub_res.json()
        self.assertEqual(pub_data["name"], "Public Graph Theory")
        self.assertEqual(pub_data["visibility"], "PUBLIC")
        self.assertIsNone(pub_data["class_code"])
        self.assertIsNone(pub_data["capacity"])
        self.assertTrue(pub_data["is_active"])

        # 2. Create Private team
        priv_res = self.client.post(
            "/api/v1/teams",
            json={
                "name": "Advanced Trees Lab",
                "description": "Invite-only lab section",
                "subject": "Trees",
                "visibility": "PRIVATE",
                "capacity": 30,
            },
            headers=headers,
        )
        self.assertEqual(priv_res.status_code, 201)
        priv_data = priv_res.json()
        self.assertEqual(priv_data["name"], "Advanced Trees Lab")
        self.assertEqual(priv_data["visibility"], "PRIVATE")
        self.assertIsNotNone(priv_data["class_code"])
        self.assertEqual(len(priv_data["class_code"]), 6)
        self.assertEqual(priv_data["capacity"], 30)

    def test_unverified_faculty_and_students_cannot_create_teams(self):
        # Unverified teacher
        unv_user, _, unv_token = self._create_faculty("unv_create", is_verified=False, status="PENDING")
        unv_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Pending Team", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {unv_token}"},
        )
        self.assertEqual(unv_res.status_code, 403)

        # Student
        _, stu_token = self._create_user("STUDENT", "stu_create")
        stu_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Student Team", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(stu_res.status_code, 403)

    def test_max_ten_active_teams_limit(self):
        fac_user, _, token = self._create_faculty("fac_limit", is_verified=True)
        headers = {"Authorization": f"Bearer {token}"}

        # Create 10 teams
        for i in range(10):
            res = self.client.post(
                "/api/v1/teams",
                json={"name": f"Batch Team {i + 1}", "visibility": "PUBLIC"},
                headers=headers,
            )
            self.assertEqual(res.status_code, 201)

        # 11th team fails
        eleventh_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Eleventh Team", "visibility": "PUBLIC"},
            headers=headers,
        )
        self.assertEqual(eleventh_res.status_code, 400)
        self.assertIn("Maximum limit of 10 active teams", eleventh_res.json()["detail"])

    # -------------------------------------------------------------------------
    # 2. Public Team Flow: Instant Join, Announcements, No Mentee Link, No Rating
    # -------------------------------------------------------------------------

    def test_public_team_join_leave_and_rating_restriction(self):
        fac_user, _, fac_token = self._create_faculty("fac_pub", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_pub")

        # Faculty creates public team
        create_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Public Algorithms", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = create_res.json()["id"]

        # Student discovers public team
        disc_res = self.client.get(
            "/api/v1/teams/discover?q=Public",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(disc_res.status_code, 200)
        found = any(t["id"] == team_id for t in disc_res.json())
        self.assertTrue(found)

        # Student joins public team instantly
        join_res = self.client.post(
            f"/api/v1/teams/{team_id}/join",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(join_res.status_code, 200)

        # Assert TeamMember is ACTIVE
        member = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == stu_user.id,
                TeamMember.status == "ACTIVE",
            )
        )
        self.assertIsNotNone(member)

        # Assert NO StudentTeacher link exists
        st_link = self.db.scalar(
            select(StudentTeacher).where(
                StudentTeacher.teacher_id == fac_user.id,
                StudentTeacher.student_id == stu_user.id,
            )
        )
        self.assertIsNone(st_link)

        # Assert NO mentorship request exists
        m_req = self.db.scalar(
            select(MentorshipRequest).where(
                MentorshipRequest.team_id == team_id,
                MentorshipRequest.student_id == stu_user.id,
            )
        )
        self.assertIsNone(m_req)

        # Assert student CANNOT rate professor (only approved classroom mentees can rate)
        rate_res = self.client.post(
            f"/api/v1/professors/{fac_user.id}/ratings",
            json={"rating": 5, "comment": "Great public class!"},
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(rate_res.status_code, 403)

        # Student leaves team
        leave_res = self.client.post(
            f"/api/v1/teams/{team_id}/leave",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(leave_res.status_code, 200)

        self.db.refresh(member)
        self.assertEqual(member.status, "LEFT")

    def test_announcements_posting_and_rate_limit(self):
        fac_user, _, fac_token = self._create_faculty("fac_ann", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_ann")

        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Announcement Team", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = team_res.json()["id"]

        # Student joins
        self.client.post(
            f"/api/v1/teams/{team_id}/join",
            headers={"Authorization": f"Bearer {stu_token}"},
        )

        # Faculty posts announcement
        ann_res = self.client.post(
            f"/api/v1/teams/{team_id}/announcements",
            json={"title": "Midterm Update", "message": "Exam will be next Tuesday at 10 AM."},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(ann_res.status_code, 201)
        self.assertEqual(ann_res.json()["title"], "Midterm Update")

        # Verify student received notification
        notif = self.db.scalar(
            select(Notification).where(
                Notification.user_id == stu_user.id,
                Notification.type == "ANNOUNCEMENT",
            )
        )
        self.assertIsNotNone(notif)
        self.assertIn("[Announcement Team] Midterm Update", notif.title)

        # Active student views announcements
        list_res = self.client.get(
            f"/api/v1/teams/{team_id}/announcements",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()), 1)

        # Non-member cannot view announcements
        _, other_stu_token = self._create_user("STUDENT", "other_stu")
        forbidden_res = self.client.get(
            f"/api/v1/teams/{team_id}/announcements",
            headers={"Authorization": f"Bearer {other_stu_token}"},
        )
        self.assertEqual(forbidden_res.status_code, 403)

    # -------------------------------------------------------------------------
    # 3. Private Team Flow: Code Join, Approval, Mentee Link, Capacity
    # -------------------------------------------------------------------------

    def test_private_team_code_join_and_approval_flow(self):
        fac_user, _, fac_token = self._create_faculty("fac_priv", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_priv")

        # Faculty creates private team
        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Honors Seminar", "visibility": "PRIVATE", "capacity": 20},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_data = team_res.json()
        team_id = team_data["id"]
        code = team_data["class_code"]

        # Student submits join request with code
        join_req_res = self.client.post(
            "/api/v1/teams/join-by-code",
            json={"code": code, "message": "I would love to participate."},
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(join_req_res.status_code, 200)
        req_id = join_req_res.json()["request_id"]

        # Check team details as faculty
        detail_res = self.client.get(
            f"/api/v1/teams/{team_id}",
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(detail_res.status_code, 200)
        pending = detail_res.json()["pending_requests"]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["request_id"], req_id)

        # Faculty approves request
        appr_res = self.client.post(
            f"/api/v1/teams/{team_id}/requests/{req_id}/approve",
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(appr_res.status_code, 200)

        # Verify active membership and that NO StudentTeacher mentee link was created (Phase 3 spec)
        member = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == stu_user.id,
            )
        )
        self.assertIsNotNone(member)
        self.assertEqual(member.status, "ACTIVE")

        st_link = self.db.scalar(
            select(StudentTeacher).where(
                StudentTeacher.teacher_id == fac_user.id,
                StudentTeacher.student_id == stu_user.id,
            )
        )
        self.assertIsNone(st_link)

    def test_private_team_capacity_enforcement(self):
        fac_user, _, fac_token = self._create_faculty("fac_cap", is_verified=True)
        stu1_user, stu1_token = self._create_user("STUDENT", "stu1_cap")
        stu2_user, stu2_token = self._create_user("STUDENT", "stu2_cap")

        # Capacity of 10 (minimum valid capacity is 10)
        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Small Lab", "visibility": "PRIVATE", "capacity": 10},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = team_res.json()["id"]
        code = team_res.json()["class_code"]

        # Manually fill 10 active members into the team
        for i in range(10):
            dummy_stu, _ = self._create_user("STUDENT", f"dummy_{i}")
            self.db.add(
                TeamMember(team_id=team_id, student_id=dummy_stu.id, status="ACTIVE")
            )
        self.db.commit()

        # Student requests to join full team -> blocked by capacity check
        join_res = self.client.post(
            "/api/v1/teams/join-by-code",
            json={"code": code},
            headers={"Authorization": f"Bearer {stu1_token}"},
        )
        self.assertEqual(join_res.status_code, 400)
        self.assertIn("maximum capacity", join_res.json()["detail"].lower())

    def test_code_regeneration(self):
        fac_user, _, fac_token = self._create_faculty("fac_regen", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_regen")

        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Regen Team", "visibility": "PRIVATE"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = team_res.json()["id"]
        old_code = team_res.json()["class_code"]

        # Regenerate code
        regen_res = self.client.post(
            f"/api/v1/teams/{team_id}/regenerate-code",
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(regen_res.status_code, 200)
        new_code = regen_res.json()["class_code"]
        self.assertNotEqual(old_code, new_code)

        # Old code fails
        old_res = self.client.post(
            "/api/v1/teams/join-by-code",
            json={"code": old_code},
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(old_res.status_code, 404)

        # New code works
        new_res = self.client.post(
            "/api/v1/teams/join-by-code",
            json={"code": new_code},
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(new_res.status_code, 200)

    # -------------------------------------------------------------------------
    # 4. Member Management & Security
    # -------------------------------------------------------------------------

    def test_faculty_removes_member(self):
        fac_user, _, fac_token = self._create_faculty("fac_rem", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_rem")

        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Removal Team", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = team_res.json()["id"]

        # Student joins
        self.client.post(
            f"/api/v1/teams/{team_id}/join",
            headers={"Authorization": f"Bearer {stu_token}"},
        )

        # Faculty removes member
        rem_res = self.client.delete(
            f"/api/v1/teams/{team_id}/members/{stu_user.id}",
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(rem_res.status_code, 200)

        member = self.db.scalar(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.student_id == stu_user.id,
            )
        )
        self.assertEqual(member.status, "REMOVED")

    def test_non_owner_faculty_forbidden(self):
        fac1, _, token1 = self._create_faculty("fac_owner", is_verified=True)
        fac2, _, token2 = self._create_faculty("fac_other", is_verified=True)

        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Owner Only Team", "visibility": "PRIVATE"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        team_id = team_res.json()["id"]

        # Other faculty tries to view details
        res = self.client.get(
            f"/api/v1/teams/{team_id}",
            headers={"Authorization": f"Bearer {token2}"},
        )
        self.assertEqual(res.status_code, 403)

    def test_archive_team(self):
        fac_user, _, fac_token = self._create_faculty("fac_arch", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_arch")

        team_res = self.client.post(
            "/api/v1/teams",
            json={"name": "To Archive", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        team_id = team_res.json()["id"]

        # Archive team
        arch_res = self.client.post(
            f"/api/v1/teams/{team_id}/archive",
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        self.assertEqual(arch_res.status_code, 200)
        self.assertFalse(arch_res.json()["is_active"])

        # Join attempt fails
        join_res = self.client.post(
            f"/api/v1/teams/{team_id}/join",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        self.assertEqual(join_res.status_code, 400)

    # -------------------------------------------------------------------------
    # 5. Admin Faculty Removal Cascading Deactivation
    # -------------------------------------------------------------------------

    def test_admin_faculty_removal_deactivates_all_teams(self):
        admin_user, admin_token = self._create_user("ADMIN", "admin_del")
        fac_user, fac_profile, fac_token = self._create_faculty("fac_todel", is_verified=True)
        stu_user, stu_token = self._create_user("STUDENT", "stu_todel")

        # Create two teams
        t1_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Team 1", "visibility": "PUBLIC"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        t1_id = t1_res.json()["id"]

        t2_res = self.client.post(
            "/api/v1/teams",
            json={"name": "Team 2", "visibility": "PRIVATE"},
            headers={"Authorization": f"Bearer {fac_token}"},
        )
        t2_id = t2_res.json()["id"]

        # Student joins Team 1
        self.client.post(
            f"/api/v1/teams/{t1_id}/join",
            headers={"Authorization": f"Bearer {stu_token}"},
        )

        # Admin removes faculty
        del_res = self.client.delete(
            f"/api/v1/admin/educators/{fac_user.id}?reason=Policy+violation",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(del_res.status_code, 200)

        # Verify both teams are deactivated
        team1 = self.db.scalar(select(Team).where(Team.id == t1_id))
        team2 = self.db.scalar(select(Team).where(Team.id == t2_id))
        self.assertFalse(team1.is_active)
        self.assertFalse(team2.is_active)

        # Verify active member received notification
        notif = self.db.scalar(
            select(Notification).where(
                Notification.user_id == stu_user.id,
                Notification.title == "Team Deactivated",
            )
        )
        self.assertIsNotNone(notif)
