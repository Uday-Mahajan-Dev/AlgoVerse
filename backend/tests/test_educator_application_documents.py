import io
import unittest
import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.api.deps import get_current_admin, get_current_user, get_db
from app.models.educator_application import EducatorApplication
from app.models.educator_application_document import EducatorApplicationDocument
from app.models.role import Role
from app.models.user import User
from app.schemas.educator_application import (
    EducatorApplicationDocumentResponse,
    EducatorApplicationResponse,
)
from app.services.supabase_storage_service import SupabaseStorageService


class TestEducatorApplicationDocuments(unittest.TestCase):
    def setUp(self):
        self.db_mock = MagicMock()

        self.student_role = Role(id=uuid.uuid4(), name="STUDENT")
        self.admin_role = Role(id=uuid.uuid4(), name="ADMIN")

        self.student_a = User(
            id=uuid.uuid4(),
            email="student_a@example.com",
            username="student_a",
            role_id=self.student_role.id,
            is_active=True,
            role=self.student_role,
        )

        self.student_b = User(
            id=uuid.uuid4(),
            email="student_b@example.com",
            username="student_b",
            role_id=self.student_role.id,
            is_active=True,
            role=self.student_role,
        )

        self.admin_user = User(
            id=uuid.uuid4(),
            email="admin@example.com",
            username="admin_user",
            role_id=self.admin_role.id,
            is_active=True,
            role=self.admin_role,
        )

        # Default dependency overrides
        app.dependency_overrides[get_current_user] = lambda: self.student_a
        app.dependency_overrides[get_current_admin] = lambda: self.admin_user
        app.dependency_overrides[get_db] = lambda: self.db_mock

        self.client = TestClient(app)

        def default_scalar(stmt):
            stmt_str = str(stmt)
            if "users" in stmt_str:
                return self.student_a
            return None

        self.db_mock.scalar.side_effect = default_scalar

        # Sample valid bytes
        self.valid_jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + b"\x00" * 500
        self.valid_pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
        self.fake_exe_jpg_bytes = b"MZ\x90\x00\x03\x00\x00\x00ThisIsAnExecutableFileContent"

    def tearDown(self):
        app.dependency_overrides.clear()

    @patch.object(SupabaseStorageService, "upload_file", return_value=True)
    def test_submit_without_document_returns_400(self, mock_upload):
        """Submit without document -> HTTP 400 with clear message."""
        # Submit via JSON without files
        res_json = self.client.post(
            "/api/v1/educator-applications",
            json={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": True,
            },
        )
        self.assertEqual(res_json.status_code, 400)
        self.assertIn("At least one government ID document is required", res_json.json()["detail"])

        # Submit via multipart without files
        res_form = self.client.post(
            "/api/v1/educator-applications",
            data={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": "true",
            },
        )
        self.assertEqual(res_form.status_code, 400)
        self.assertIn("At least one government ID document is required", res_form.json()["detail"])

    @patch.object(SupabaseStorageService, "upload_file", return_value=True)
    def test_submit_without_consent_returns_400(self, mock_upload):
        """Submit with valid file but without ticking consent -> HTTP 400."""
        res = self.client.post(
            "/api/v1/educator-applications",
            data={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": "false",
            },
            files=[("files", ("aadhaar_front.jpg", io.BytesIO(self.valid_jpeg_bytes), "image/jpeg"))],
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("Consent", res.json()["detail"])

    @patch.object(SupabaseStorageService, "upload_file", return_value=True)
    def test_submit_with_valid_jpeg_pdf_creates_pending_and_document_row(self, mock_upload):
        """Submit with valid JPEG / PDF -> HTTP 201 + PENDING application + document row created."""
        res = self.client.post(
            "/api/v1/educator-applications",
            data={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": "true",
                "document_type": "AADHAAR_MASKED",
            },
            files=[
                ("files", ("aadhaar_masked.jpg", io.BytesIO(self.valid_jpeg_bytes), "image/jpeg")),
                ("files", ("passport_back.pdf", io.BytesIO(self.valid_pdf_bytes), "application/pdf")),
            ],
        )
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()
        self.assertEqual(data["status"], "PENDING")
        self.assertIsNotNone(data["consent_at"])
        self.assertEqual(len(data["documents"]), 2)
        self.assertEqual(data["documents"][0]["document_type"], "AADHAAR_MASKED")
        self.assertTrue(mock_upload.called)

    def test_file_larger_than_5mb_rejected_with_400(self):
        """6 MB file -> HTTP 400."""
        oversized_bytes = b"\xff\xd8\xff" + b"X" * (6 * 1024 * 1024)
        res = self.client.post(
            "/api/v1/educator-applications",
            data={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": "true",
            },
            files=[("files", ("big_file.jpg", io.BytesIO(oversized_bytes), "image/jpeg"))],
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("exceeds the 5 MB limit", res.json()["detail"])

    def test_exe_renamed_to_jpg_rejected_by_magic_bytes_with_400(self):
        """.exe renamed to .jpg -> HTTP 400 rejected by magic bytes."""
        res = self.client.post(
            "/api/v1/educator-applications",
            data={
                "requested_role": "ASSISTANT",
                "date_of_birth": "1998-05-15",
                "institution_name": "MIT",
                "designation": "Researcher",
                "subject_expertise": "Algorithms",
                "consent": "true",
            },
            files=[("files", ("malicious.jpg", io.BytesIO(self.fake_exe_jpg_bytes), "image/jpeg"))],
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("magic bytes", res.json()["detail"].lower())

    def test_non_admin_requesting_signed_url_returns_403(self):
        """Non-admin student requesting admin signed URL endpoint -> 403 Forbidden."""
        app.dependency_overrides[get_current_admin] = lambda: (_ for _ in ()).throw(
            Exception("Simulated non-admin")
        )

        # Client without admin override
        app.dependency_overrides.pop(get_current_admin)
        app.dependency_overrides[get_current_user] = lambda: self.student_a

        app_id = uuid.uuid4()
        doc_id = uuid.uuid4()
        res = self.client.get(
            f"/api/v1/admin/educator-applications/{app_id}/documents/{doc_id}/url"
        )
        # Should be blocked by get_current_admin (401 or 403)
        self.assertIn(res.status_code, (401, 403))

    @patch.object(SupabaseStorageService, "create_signed_url")
    def test_admin_requesting_signed_url_returns_200_expiring_in_300s(self, mock_sign):
        """Admin requesting document signed URL -> 200 + URL with 300s expiry + audit log."""
        mock_sign.return_value = "https://supabase.internal/storage/v1/object/sign/educator-documents/sample.jpg?token=abc"

        app_id = uuid.uuid4()
        doc_id = uuid.uuid4()

        doc = EducatorApplicationDocument(
            id=doc_id,
            application_id=app_id,
            document_type="PAN",
            storage_path=f"educator-applications/{app_id}/{doc_id}.jpg",
            original_filename="pan_card.jpg",
            mime_type="image/jpeg",
            size_bytes=1024,
            sha256="abcd1234",
            deleted_at=None,
        )
        self.db_mock.scalar.side_effect = None
        self.db_mock.scalar.return_value = doc

        app.dependency_overrides[get_current_admin] = lambda: self.admin_user

        with patch("app.services.educator_application_service.logger.info") as mock_audit:
            res = self.client.get(
                f"/api/v1/admin/educator-applications/{app_id}/documents/{doc_id}/url"
            )
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["expires_in"], 300)
            self.assertEqual(data["signed_url"], mock_sign.return_value)
            # Verify audit log was recorded
            self.assertTrue(mock_audit.called)
            audit_msg = mock_audit.call_args[0][0]
            self.assertIn("AUDIT", audit_msg)

    def test_student_a_cannot_list_or_delete_student_b_documents(self):
        """Student A cannot list or delete Student B's documents -> 403 or 404."""
        app_b_id = uuid.uuid4()
        doc_b_id = uuid.uuid4()

        # Application owned by student B
        app_b = EducatorApplication(
            id=app_b_id,
            user_id=self.student_b.id,
            status="PENDING",
            requested_role="PROFESSOR",
            date_of_birth_at_application=date(1990, 1, 1),
            age_at_application=34,
            institution_name="Stanford",
            designation="Prof",
            subject_expertise="DSA",
        )
        self.db_mock.scalar.side_effect = None
        self.db_mock.scalar.return_value = app_b

        # Logged in as Student A
        app.dependency_overrides[get_current_user] = lambda: self.student_a

        # Attempt to list student B's documents
        res_list = self.client.get(f"/api/v1/educator-applications/{app_b_id}/documents")
        self.assertIn(res_list.status_code, (403, 404))

        # Attempt to delete student B's document
        res_del = self.client.delete(f"/api/v1/educator-applications/{app_b_id}/documents/{doc_b_id}")
        self.assertIn(res_del.status_code, (403, 404))

    @patch.object(SupabaseStorageService, "delete_file", return_value=True)
    def test_cancel_application_deletes_documents_immediately(self, mock_delete):
        """Cancel application by applicant immediately deletes Storage objects and sets deleted_at."""
        app_id = uuid.uuid4()
        doc_id = uuid.uuid4()

        doc = EducatorApplicationDocument(
            id=doc_id,
            application_id=app_id,
            document_type="PASSPORT",
            storage_path=f"educator-applications/{app_id}/{doc_id}.jpg",
            original_filename="passport.jpg",
            mime_type="image/jpeg",
            size_bytes=2048,
            sha256="1234",
            uploaded_at=datetime.now(timezone.utc),
            deleted_at=None,
        )

        app_obj = EducatorApplication(
            id=app_id,
            user_id=self.student_a.id,
            status="PENDING",
            requested_role="ASSISTANT",
            date_of_birth_at_application=date(1995, 2, 2),
            age_at_application=29,
            institution_name="Oxford",
            designation="Fellow",
            subject_expertise="Math",
            documents=[doc],
        )

        self.db_mock.scalar.side_effect = None
        self.db_mock.scalar.return_value = app_obj
        app.dependency_overrides[get_current_user] = lambda: self.student_a

        res = self.client.post("/api/v1/educator-applications/me/cancel")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(app_obj.status, "CANCELLED")
        self.assertIsNotNone(doc.deleted_at)
        self.assertTrue(mock_delete.called)

    @patch.object(SupabaseStorageService, "delete_file", return_value=True)
    def test_retention_purge_deletes_documents_older_than_30_days_after_review(self, mock_delete):
        """Purge maintenance deletes documents for applications reviewed > 30 days ago."""
        app_id = uuid.uuid4()
        doc_id = uuid.uuid4()

        doc = EducatorApplicationDocument(
            id=doc_id,
            application_id=app_id,
            document_type="PAN",
            storage_path=f"educator-applications/{app_id}/{doc_id}.jpg",
            original_filename="pan.jpg",
            mime_type="image/jpeg",
            size_bytes=1000,
            sha256="hash",
            deleted_at=None,
        )

        app_obj = EducatorApplication(
            id=app_id,
            user_id=self.student_a.id,
            status="APPROVED",
            reviewed_at=datetime.now(timezone.utc) - timedelta(days=31),
            documents_purge_at=datetime.now(timezone.utc) - timedelta(days=1),
            requested_role="PROFESSOR",
            date_of_birth_at_application=date(1985, 1, 1),
            age_at_application=39,
            institution_name="IIT",
            designation="Prof",
            subject_expertise="CS",
        )

        # Mock query in purge_expired_documents
        self.db_mock.scalars.return_value.all.return_value = [doc]

        app.dependency_overrides[get_current_admin] = lambda: self.admin_user

        res = self.client.post("/api/v1/admin/maintenance/purge-documents")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["purged_count"], 1)
        self.assertIsNotNone(doc.deleted_at)
        self.assertTrue(mock_delete.called)

    def test_no_id_number_column_or_field_exists_in_schemas_or_model(self):
        """Rule: Never store, log, or include an ID number column in schema or model."""
        # 1. Model columns
        doc_columns = {c.name for c in EducatorApplicationDocument.__table__.columns}
        self.assertNotIn("id_number", doc_columns)
        self.assertNotIn("aadhaar_number", doc_columns)
        self.assertNotIn("pan_number", doc_columns)
        self.assertNotIn("document_number", doc_columns)

        # 2. Schemas
        doc_schema_fields = set(EducatorApplicationDocumentResponse.model_fields.keys())
        self.assertNotIn("id_number", doc_schema_fields)
        self.assertNotIn("aadhaar_number", doc_schema_fields)
        self.assertNotIn("pan_number", doc_schema_fields)
        self.assertNotIn("document_number", doc_schema_fields)

        app_schema_fields = set(EducatorApplicationResponse.model_fields.keys())
        self.assertNotIn("id_number", app_schema_fields)
        self.assertNotIn("aadhaar_number", app_schema_fields)


if __name__ == "__main__":
    unittest.main()
