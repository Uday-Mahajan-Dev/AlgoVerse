import tests
from tests import cleanup_test_user
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.admin_audit_log import AdminAuditLog
from app.models.department import Department
from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.role import Role
from app.models.university import University
from app.models.user import User
from app.services.institution_seed_service import InstitutionSeedService


class TestUniversityNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.db = SessionLocal()

        cls.student_role = cls.db.scalar(select(Role).where(Role.name == "STUDENT"))
        if not cls.student_role:
            cls.student_role = Role(name="STUDENT")
            cls.db.add(cls.student_role)
            cls.db.commit()

        cls.admin_role = cls.db.scalar(select(Role).where(Role.name == "ADMIN"))
        if not cls.admin_role:
            cls.admin_role = Role(name="ADMIN")
            cls.db.add(cls.admin_role)
            cls.db.commit()

        # Run seed service once
        InstitutionSeedService.seed_university_network(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def setUp(self):
        self.created_user_ids = []
        self.created_institution_ids = []
        self.created_university_ids = []

    def tearDown(self):
        # Clean up test memberships
        for uid in self.created_user_ids:
            self.db.query(InstitutionMember).filter(InstitutionMember.user_id == uid).delete()
            cleanup_test_user(self.db, uid)

        for inst_id in self.created_institution_ids:
            self.db.query(InstitutionMember).filter(InstitutionMember.institution_id == inst_id).delete()
            self.db.query(Department).filter(Department.institution_id == inst_id).delete()
            self.db.query(Institution).filter(Institution.id == inst_id).delete()
            self.db.commit()

        for u_id in self.created_university_ids:
            self.db.query(University).filter(University.id == u_id).delete()
            self.db.commit()

    def _create_user(self, email: str, role_name: str = "STUDENT") -> User:
        role = self.student_role if role_name == "STUDENT" else self.admin_role
        user = User(
            username=f"u_{uuid4().hex[:10]}",
            email=email,
            hashed_password="test_hash_password",
            first_name="Test",
            last_name="User",
            is_active=True,
            email_verified=True,
            role_id=role.id,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        self.created_user_ids.append(user.id)
        return user

    def _auth_header(self, user: User) -> dict:
        token = create_access_token(subject=str(user.id))
        return {"Authorization": f"Bearer {token}"}

    def test_idempotent_seed(self):
        """Seed can be run multiple times safely and ensures Mumbai University & VIT exist."""
        InstitutionSeedService.seed_university_network(self.db)
        InstitutionSeedService.seed_university_network(self.db)

        mu = self.db.scalar(select(University).where(University.name == "University of Mumbai"))
        self.assertIsNotNone(mu)
        self.assertEqual(mu.short_name, "MU")
        self.assertEqual(mu.status, "VERIFIED")

        vit = self.db.scalar(select(Institution).where(Institution.name == "Vidyalankar Institute of Technology"))
        self.assertIsNotNone(vit)
        self.assertEqual(vit.status, "VERIFIED")
        self.assertEqual(vit.email_domains, ["vit.edu.in"])
        self.assertEqual(vit.university_id, mu.id)

        depts = self.db.scalars(select(Department).where(Department.institution_id == vit.id)).all()
        dept_codes = {d.code for d in depts}
        self.assertIn("IT", dept_codes)
        self.assertIn("CS", dept_codes)
        self.assertIn("EXTC", dept_codes)
        self.assertIn("MECH", dept_codes)

    def test_request_new_institution_pending_and_not_in_public_list(self):
        """User requesting a new institution leaves it PENDING, excluded from public GET /institutions."""
        user = self._create_user(f"req_{uuid4().hex[:6]}@example.com")
        headers = self._auth_header(user)

        resp = self.client.post(
            "/api/v1/institutions/requests",
            headers=headers,
            json={
                "name": f"Test New College {uuid4().hex[:4]}",
                "city": "Mumbai",
                "state": "Maharashtra",
                "country": "India",
                "email_domains": ["testcollege.edu"],
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        inst_id = data["id"]
        self.created_institution_ids.append(inst_id)
        self.assertEqual(data["status"], "PENDING")

        # Public list shouldn't show it
        pub_resp = self.client.get("/api/v1/institutions")
        self.assertEqual(pub_resp.status_code, 200)
        items = pub_resp.json()
        ids = [i["id"] for i in items]
        self.assertNotIn(inst_id, ids)

    def test_domain_auto_verification(self):
        """User with login email matching institution email_domains gets EMAIL_VERIFIED immediately."""
        user = self._create_user(f"student_{uuid4().hex[:6]}@vit.edu.in")
        headers = self._auth_header(user)

        vit = self.db.scalar(select(Institution).where(Institution.name == "Vidyalankar Institute of Technology"))
        dept = self.db.scalar(select(Department).where(Department.institution_id == vit.id, Department.code == "IT"))

        resp = self.client.put(
            "/api/v1/users/me/institution",
            headers=headers,
            json={
                "institution_id": str(vit.id),
                "department_id": str(dept.id),
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["verification"], "EMAIL_VERIFIED")
        self.assertEqual(data["institution_id"], str(vit.id))
        self.assertEqual(data["institution_name"], vit.name)
        self.assertEqual(data["department_name"], dept.name)

    def test_external_domain_unverified_and_otp_flow(self):
        """User with external email (@example.com) is UNVERIFIED until completing college email OTP."""
        user = self._create_user(f"student_{uuid4().hex[:6]}@example.com")
        headers = self._auth_header(user)

        vit = self.db.scalar(select(Institution).where(Institution.name == "Vidyalankar Institute of Technology"))

        resp = self.client.put(
            "/api/v1/users/me/institution",
            headers=headers,
            json={
                "institution_id": str(vit.id),
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["verification"], "UNVERIFIED")

        # Try invalid domain for verify-email -> 400
        invalid_resp = self.client.post(
            "/api/v1/users/me/institution/verify-email",
            headers=headers,
            json={"email": "bad@gmail.com"},
        )
        self.assertEqual(invalid_resp.status_code, 400)
        self.assertIn("does not match recognized domains", invalid_resp.json()["detail"])

        # Send OTP to valid college email domain
        college_email = f"mycollegemail_{uuid4().hex[:4]}@vit.edu.in"
        otp_resp = self.client.post(
            "/api/v1/users/me/institution/verify-email",
            headers=headers,
            json={"email": college_email},
        )
        self.assertEqual(otp_resp.status_code, 200)
        otp_data = otp_resp.json()
        self.assertTrue(otp_data["success"])
        # In test/dev environment, dev_otp is provided
        otp = otp_data.get("dev_otp")
        self.assertIsNotNone(otp)

        # Confirm with wrong OTP -> 400
        wrong_resp = self.client.post(
            "/api/v1/users/me/institution/confirm-otp",
            headers=headers,
            json={"email": college_email, "otp_code": "000000"},
        )
        self.assertEqual(wrong_resp.status_code, 400)

        # Confirm with correct OTP -> 200 & EMAIL_VERIFIED
        confirm_resp = self.client.post(
            "/api/v1/users/me/institution/confirm-otp",
            headers=headers,
            json={"email": college_email, "otp_code": otp},
        )
        self.assertEqual(confirm_resp.status_code, 200)
        confirmed_data = confirm_resp.json()
        self.assertEqual(confirmed_data["verification"], "EMAIL_VERIFIED")
        self.assertEqual(confirmed_data["college_email"], college_email)

    def test_admin_approve_and_suspend_institution(self):
        """Admin approves pending institution (becomes VERIFIED) and can suspend/reactivate it."""
        user = self._create_user(f"stud_{uuid4().hex[:6]}@example.com")
        admin = self._create_user(f"admin_{uuid4().hex[:6]}@example.com", role_name="ADMIN")
        user_headers = self._auth_header(user)
        admin_headers = self._auth_header(admin)

        # User submits request
        req_resp = self.client.post(
            "/api/v1/institutions/requests",
            headers=user_headers,
            json={
                "name": f"Approvable College {uuid4().hex[:4]}",
                "city": "Pune",
                "state": "Maharashtra",
            },
        )
        self.assertEqual(req_resp.status_code, 201)
        inst_id = req_resp.json()["id"]
        self.created_institution_ids.append(inst_id)

        # Admin approves
        approve_resp = self.client.post(
            f"/api/v1/admin/institutions/{inst_id}/approve",
            headers=admin_headers,
            json={"reason": "Verified against state records"},
        )
        self.assertEqual(approve_resp.status_code, 200)
        self.assertEqual(approve_resp.json()["status"], "VERIFIED")

        # Now shows in public list
        pub_resp = self.client.get(f"/api/v1/institutions?q={approve_resp.json()['name']}")
        self.assertEqual(pub_resp.status_code, 200)
        found = any(i["id"] == inst_id for i in pub_resp.json())
        self.assertTrue(found)

        # Admin suspends
        suspend_resp = self.client.post(
            f"/api/v1/admin/institutions/{inst_id}/suspend",
            headers=admin_headers,
            json={"reason": "Suspended for review"},
        )
        self.assertEqual(suspend_resp.status_code, 200)
        self.assertEqual(suspend_resp.json()["status"], "SUSPENDED")

        # Public list no longer shows it
        pub_resp2 = self.client.get(f"/api/v1/institutions?q={approve_resp.json()['name']}")
        found2 = any(i["id"] == inst_id for i in pub_resp2.json())
        self.assertFalse(found2)

        # Check audit log entries
        logs = self.db.scalars(
            select(AdminAuditLog).where(AdminAuditLog.target_id == inst_id)
        ).all()
        actions = [l.action for l in logs]
        self.assertIn("APPROVE_INSTITUTION", actions)
        self.assertIn("SUSPEND_INSTITUTION", actions)

    def test_admin_crud_departments(self):
        """Admin can add, update, and delete departments on an institution."""
        admin = self._create_user(f"admin_{uuid4().hex[:6]}@example.com", role_name="ADMIN")
        admin_headers = self._auth_header(admin)

        vit = self.db.scalar(select(Institution).where(Institution.name == "Vidyalankar Institute of Technology"))

        # Add dept
        dept_name = f"Data Science {uuid4().hex[:4]}"
        add_resp = self.client.post(
            f"/api/v1/admin/institutions/{vit.id}/departments",
            headers=admin_headers,
            json={"name": dept_name, "code": "DS"},
        )
        self.assertEqual(add_resp.status_code, 201)
        dept_id = add_resp.json()["id"]

        # Update dept
        up_resp = self.client.patch(
            f"/api/v1/admin/institutions/{vit.id}/departments/{dept_id}",
            headers=admin_headers,
            json={"name": dept_name + " Updated"},
        )
        self.assertEqual(up_resp.status_code, 200)
        self.assertEqual(up_resp.json()["name"], dept_name + " Updated")

        # Delete dept
        del_resp = self.client.delete(
            f"/api/v1/admin/institutions/{vit.id}/departments/{dept_id}",
            headers=admin_headers,
        )
        self.assertEqual(del_resp.status_code, 200)
        self.assertTrue(del_resp.json()["success"])

    def test_admin_patch_member_verification(self):
        """Admin can promote an UNVERIFIED member to ADMIN_VERIFIED."""
        user = self._create_user(f"user_{uuid4().hex[:6]}@example.com")
        admin = self._create_user(f"admin_{uuid4().hex[:6]}@example.com", role_name="ADMIN")
        user_headers = self._auth_header(user)
        admin_headers = self._auth_header(admin)

        vit = self.db.scalar(select(Institution).where(Institution.name == "Vidyalankar Institute of Technology"))

        # Join institution
        self.client.put(
            "/api/v1/users/me/institution",
            headers=user_headers,
            json={"institution_id": str(vit.id)},
        )

        # Admin overrides verification
        patch_resp = self.client.patch(
            f"/api/v1/admin/institutions/{vit.id}/members/{user.id}",
            headers=admin_headers,
            json={
                "verification": "ADMIN_VERIFIED",
            },
        )
        self.assertEqual(patch_resp.status_code, 200)
        member_data = patch_resp.json()
        self.assertEqual(member_data["verification"], "ADMIN_VERIFIED")

        # Verify audit log
        logs = self.db.scalars(
            select(AdminAuditLog).where(
                AdminAuditLog.target_id == str(user.id),
                AdminAuditLog.action == "MEMBER_VERIFIED_BY_ADMIN",
            )
        ).all()
        self.assertGreater(len(logs), 0)

    def test_non_admin_forbidden_on_admin_endpoints(self):
        """Non-admin user receives 403 on admin endpoints."""
        user = self._create_user(f"user_{uuid4().hex[:6]}@example.com")
        headers = self._auth_header(user)

        resp = self.client.get("/api/v1/admin/institutions", headers=headers)
        self.assertEqual(resp.status_code, 403)

        resp2 = self.client.get("/api/v1/admin/universities", headers=headers)
        self.assertEqual(resp2.status_code, 403)
