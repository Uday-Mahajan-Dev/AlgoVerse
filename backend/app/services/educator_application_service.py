import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.constants import MIN_AGE_YEARS, MAX_AGE_YEARS, calculate_age, validate_dob_range
from app.core.enums import UserRole
from app.models.admin_audit_log import AdminAuditLog
from app.models.department import Department
from app.models.educator_application import EducatorApplication
from app.models.educator_application_document import EducatorApplicationDocument
from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.notification import Notification
from app.models.role import Role
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.schemas.educator_application import (
    DocumentSignedUrlResponse,
    EducatorApplicationCreate,
    EducatorApplicationDocumentResponse,
    EducatorApplicationResponse,
    VALID_DOCUMENT_TYPES,
)
from app.services.supabase_storage_service import SupabaseStorageService
from app.services.teacher_service import TeacherService

logger = logging.getLogger(__name__)


class EducatorApplicationService:
    @staticmethod
    def create_application_with_documents(
        db: Session,
        user_id: UUID,
        requested_role: str,
        date_of_birth: date,
        institution_name: str,
        designation: str,
        subject_expertise: str,
        bio: str | None = None,
        supervisor_email: str | None = None,
        consent: bool = False,
        document_type: str = "FACULTY_ID_CARD",
        raw_files: list[tuple[bytes, str]] | None = None,
        institution_id: UUID | None = None,
        department_id: UUID | None = None,
    ) -> EducatorApplicationResponse:
        user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        # 1. Enforce date-of-birth range [17, 80]
        try:
            validate_dob_range(date_of_birth)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )

        # 2. Recompute age from date of birth
        age = calculate_age(date_of_birth)

        # 3. Clean requested role
        clean_role = requested_role.strip().upper()
        if clean_role not in ["PROFESSOR", "ASSISTANT"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid requested role. Must be 'PROFESSOR' or 'ASSISTANT'.",
            )

        # 4. Age gate: age > 25 for Professor
        if age <= 25 and clean_role == "PROFESSOR":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Educators aged 25 and under are only eligible for the Assistant role.",
            )

        # 5. Check duplicate active application -> 409
        active_app = db.scalar(
            select(EducatorApplication).where(
                EducatorApplication.user_id == user.id,
                EducatorApplication.status.in_(["PENDING", "NEEDS_INFO"]),
            )
        )
        if active_app:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an active educator application under review.",
            )

        # 6. Enforce consent
        if not consent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Consent to view document is required to submit an educator application.",
            )

        # 7. Validate institution & department if provided
        final_inst_name = institution_name.strip()
        if institution_id:
            inst = db.scalar(select(Institution).where(Institution.id == institution_id))
            if inst:
                final_inst_name = inst.name
            if department_id:
                dept = db.scalar(
                    select(Department).where(
                        Department.id == department_id,
                        Department.institution_id == institution_id,
                    )
                )
                if not dept:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Selected department does not belong to the chosen institution.",
                    )

        # 8. Verification evidence: verified email OR at least 1 document
        files_list = raw_files or []
        has_verified_email = False
        if institution_id:
            member = db.scalar(
                select(InstitutionMember).where(
                    InstitutionMember.user_id == user.id,
                    InstitutionMember.institution_id == institution_id,
                    InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                )
            )
            if member:
                has_verified_email = True

        if not has_verified_email and len(files_list) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification evidence required: At least one government ID document is required (or verified institutional email).",
            )

        if len(files_list) > 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A maximum of 2 documents can be attached per application.",
            )

        # 9. Validate all uploaded files (magic bytes, size, EXIF stripping)
        clean_docs_data = []
        for file_bytes, filename in files_list:
            try:
                clean_bytes, mime_type, sha256 = SupabaseStorageService.validate_and_process_document(
                    file_bytes=file_bytes,
                    original_filename=filename,
                )
                clean_docs_data.append((clean_bytes, mime_type, sha256, filename))
            except ValueError as ve:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(ve),
                )

        clean_doc_type = document_type.strip().upper() if document_type else "FACULTY_ID_CARD"
        if clean_doc_type not in VALID_DOCUMENT_TYPES:
            clean_doc_type = "OTHER_GOVT_ID"

        # 10. If user profile missing DOB, save to profile
        if not user.date_of_birth:
            user.date_of_birth = date_of_birth
            user.dob_source = "MANUAL"

        # 11. Create PENDING application
        now_utc = datetime.now(timezone.utc)
        app_id = uuid.uuid4()
        application = EducatorApplication(
            id=app_id,
            user_id=user.id,
            requested_role=clean_role,
            date_of_birth_at_application=date_of_birth,
            age_at_application=age,
            institution_name=final_inst_name,
            institution_id=institution_id,
            department_id=department_id,
            designation=designation.strip(),
            subject_expertise=subject_expertise.strip(),
            bio=bio.strip() if bio else None,
            supervisor_email=supervisor_email.strip() if supervisor_email else None,
            status="PENDING",
            consent_at=now_utc,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(application)
        db.flush()

        # 11. Upload and attach documents
        doc_records = []
        for clean_bytes, mime_type, sha256, filename in clean_docs_data:
            doc_id = uuid.uuid4()
            ext = "jpg" if mime_type == "image/jpeg" else ("png" if mime_type == "image/png" else "pdf")
            storage_path = f"educator-applications/{application.id}/{doc_id}.{ext}"

            # Upload to Supabase Storage
            upload_ok = SupabaseStorageService.upload_file(
                storage_path=storage_path,
                file_bytes=clean_bytes,
                mime_type=mime_type,
            )
            if not upload_ok and SupabaseStorageService.is_configured():
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to upload document to secure storage.",
                )

            doc_model = EducatorApplicationDocument(
                id=doc_id,
                application_id=application.id,
                document_type=clean_doc_type,
                storage_path=storage_path,
                original_filename=filename,
                mime_type=mime_type,
                size_bytes=len(clean_bytes),
                sha256=sha256,
                uploaded_at=now_utc,
                created_at=now_utc,
                updated_at=now_utc,
            )
            db.add(doc_model)
            doc_records.append(doc_model)

        try:
            db.commit()
            db.refresh(application)
        except Exception as e:
            db.rollback()
            logger.error("Failed to commit educator application: %s", e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to submit educator application.",
            )

        application.user = user
        application.documents = doc_records
        return EducatorApplicationResponse.from_model(application)

    @staticmethod
    def add_document_to_application(
        db: Session,
        application_id: UUID,
        user_id: UUID,
        document_type: str,
        file_bytes: bytes,
        original_filename: str,
    ) -> EducatorApplicationDocumentResponse:
        app = db.scalar(
            select(EducatorApplication).where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to modify documents for this application.",
            )

        if app.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Documents can only be modified while the application is PENDING.",
            )

        # Count active documents
        active_docs = db.scalars(
            select(EducatorApplicationDocument).where(
                EducatorApplicationDocument.application_id == application_id,
                EducatorApplicationDocument.deleted_at.is_(None),
            )
        ).all()
        if len(active_docs) >= 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum of 2 documents allowed per application.",
            )

        # Validate document
        try:
            clean_bytes, mime_type, sha256 = SupabaseStorageService.validate_and_process_document(
                file_bytes=file_bytes,
                original_filename=original_filename,
            )
        except ValueError as ve:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(ve),
            )

        clean_doc_type = document_type.strip().upper() if document_type else "AADHAAR_MASKED"
        if clean_doc_type not in VALID_DOCUMENT_TYPES:
            clean_doc_type = "OTHER_GOVT_ID"

        doc_id = uuid.uuid4()
        ext = "jpg" if mime_type == "image/jpeg" else ("png" if mime_type == "image/png" else "pdf")
        storage_path = f"educator-applications/{application_id}/{doc_id}.{ext}"

        SupabaseStorageService.upload_file(
            storage_path=storage_path,
            file_bytes=clean_bytes,
            mime_type=mime_type,
        )

        doc_model = EducatorApplicationDocument(
            id=doc_id,
            application_id=application_id,
            document_type=clean_doc_type,
            storage_path=storage_path,
            original_filename=original_filename,
            mime_type=mime_type,
            size_bytes=len(clean_bytes),
            sha256=sha256,
        )
        db.add(doc_model)

        try:
            db.commit()
            db.refresh(doc_model)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save document record.",
            )

        return EducatorApplicationDocumentResponse.from_model(doc_model)

    @staticmethod
    def list_application_documents(
        db: Session,
        application_id: UUID,
        user_id: UUID,
    ) -> list[EducatorApplicationDocumentResponse]:
        app = db.scalar(
            select(EducatorApplication).where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view documents for this application.",
            )

        docs = db.scalars(
            select(EducatorApplicationDocument)
            .where(
                EducatorApplicationDocument.application_id == application_id,
                EducatorApplicationDocument.deleted_at.is_(None),
            )
            .order_by(EducatorApplicationDocument.uploaded_at.asc())
        ).all()

        return [EducatorApplicationDocumentResponse.from_model(d) for d in docs]

    @staticmethod
    def delete_application_document(
        db: Session,
        application_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> None:
        app = db.scalar(
            select(EducatorApplication).where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to delete documents for this application.",
            )

        if app.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Documents can only be deleted while the application is PENDING.",
            )

        doc = db.scalar(
            select(EducatorApplicationDocument).where(
                EducatorApplicationDocument.id == document_id,
                EducatorApplicationDocument.application_id == application_id,
                EducatorApplicationDocument.deleted_at.is_(None),
            )
        )
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )

        # Delete from Supabase Storage
        SupabaseStorageService.delete_file(doc.storage_path)

        doc.deleted_at = datetime.now(timezone.utc)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete document record.",
            )

    @staticmethod
    def get_document_signed_url(
        db: Session,
        application_id: UUID,
        document_id: UUID,
        admin_user: User,
    ) -> DocumentSignedUrlResponse:
        doc = db.scalar(
            select(EducatorApplicationDocument).where(
                EducatorApplicationDocument.id == document_id,
                EducatorApplicationDocument.application_id == application_id,
            )
        )
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            )

        if doc.deleted_at is not None:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Document deleted after review retention period.",
            )

        # Write audit log line
        logger.info(
            "AUDIT: Admin %s (email=%s) viewed document %s (type=%s, app=%s) at %s",
            admin_user.id,
            admin_user.email,
            doc.id,
            doc.document_type,
            application_id,
            datetime.now(timezone.utc).isoformat(),
        )

        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="VIEW_DOCUMENT",
            target_type="DOCUMENT",
            target_id=str(doc.id),
            details={
                "application_id": str(application_id),
                "document_type": doc.document_type,
                "filename": doc.original_filename,
            },
        )
        db.add(audit_entry)
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning("Failed to commit audit log for document view: %s", e)

        signed_url = SupabaseStorageService.create_signed_url(
            storage_path=doc.storage_path,
            expires_in=300,
        )

        return DocumentSignedUrlResponse(
            document_id=doc.id,
            signed_url=signed_url,
            expires_in=300,
        )

    @staticmethod
    def purge_expired_documents(db: Session) -> int:
        """Purge documents for applications approved/rejected more than 30 days ago."""
        now_utc = datetime.now(timezone.utc)
        # Find active documents where application.documents_purge_at <= now
        expired_docs = db.scalars(
            select(EducatorApplicationDocument)
            .join(EducatorApplication, EducatorApplicationDocument.application_id == EducatorApplication.id)
            .where(
                EducatorApplicationDocument.deleted_at.is_(None),
                EducatorApplication.status.in_(["APPROVED", "REJECTED"]),
                EducatorApplication.documents_purge_at <= now_utc,
            )
        ).all()

        purged_count = 0
        for doc in expired_docs:
            SupabaseStorageService.delete_file(doc.storage_path)
            doc.deleted_at = now_utc
            purged_count += 1

        if purged_count > 0:
            try:
                db.commit()
                logger.info("Purged %d expired educator documents.", purged_count)
            except Exception as e:
                db.rollback()
                logger.error("Failed to commit purged documents: %s", e)

        return purged_count

    @staticmethod
    def get_user_application(
        db: Session,
        user_id: UUID,
    ) -> EducatorApplicationResponse | None:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(EducatorApplication.user_id == user_id)
            .order_by(EducatorApplication.created_at.desc())
            .limit(1)
        )
        if not app:
            return None
        return EducatorApplicationResponse.from_model(app)

    @staticmethod
    def cancel_user_application(
        db: Session,
        user_id: UUID,
    ) -> EducatorApplicationResponse:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(
                EducatorApplication.user_id == user_id,
                EducatorApplication.status == "PENDING",
            )
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pending educator application found to cancel.",
            )

        app.status = "CANCELLED"

        # Immediate deletion of all documents when cancelled by applicant
        now_utc = datetime.now(timezone.utc)
        for doc in app.documents:
            if doc.deleted_at is None:
                SupabaseStorageService.delete_file(doc.storage_path)
                doc.deleted_at = now_utc

        try:
            db.commit()
            db.refresh(app)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to cancel educator application.",
            )

        return EducatorApplicationResponse.from_model(app)

    @staticmethod
    def list_applications(
        db: Session,
        status_filter: str | None = "PENDING",
    ) -> list[EducatorApplicationResponse]:
        # Opportunistic purge of documents older than 30 days after review
        try:
            EducatorApplicationService.purge_expired_documents(db)
        except Exception as e:
            logger.warning("Opportunistic document purge encountered error: %s", e)

        query = (
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .order_by(EducatorApplication.created_at.desc())
        )
        if status_filter and status_filter.upper() != "ALL":
            query = query.where(EducatorApplication.status == status_filter.upper())

        apps = db.scalars(query).all()
        return [EducatorApplicationResponse.from_model(a) for a in apps]

    @staticmethod
    def approve_application(
        db: Session,
        application_id: UUID,
        admin_user: User,
    ) -> EducatorApplicationResponse:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.status not in ("PENDING", "NEEDS_INFO"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot approve application with status '{app.status}'. Only PENDING or NEEDS_INFO applications can be approved.",
            )

        applicant = app.user
        if not applicant:
            applicant = db.scalar(select(User).where(User.id == app.user_id))

        teacher_role = db.scalar(
            select(Role).where(Role.name == UserRole.TEACHER.value)
        )
        if not teacher_role:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Teacher role not configured in database.",
            )

        now_utc = datetime.now(timezone.utc)
        # 1. Update application record & set 30-day retention purge date
        app.status = "APPROVED"
        app.reviewed_at = now_utc
        app.reviewed_by = admin_user.id
        app.documents_purge_at = now_utc + timedelta(days=30)

        # 2. Switch user role to TEACHER
        applicant.role_id = teacher_role.id
        applicant.role = teacher_role

        # 3. Create or activate teacher profile with is_verified = True
        profile = db.scalar(
            select(TeacherProfile).where(TeacherProfile.user_id == applicant.id)
        )
        desig = "Professor" if app.requested_role == "PROFESSOR" else "Teaching Assistant"
        if not profile:
            class_code = TeacherService._generate_unique_class_code(db, app.institution_name)
            profile = TeacherProfile(
                user_id=applicant.id,
                institution_name=app.institution_name,
                designation=desig,
                subject_expertise=app.subject_expertise,
                bio=app.bio,
                date_of_birth=app.date_of_birth_at_application,
                class_code=class_code,
                is_verified=True,
                status="VERIFIED",
                is_class_active=True,
                approved_at=now_utc,
                approved_by=admin_user.id,
            )
            db.add(profile)
        else:
            profile.institution_name = app.institution_name
            profile.designation = desig
            profile.subject_expertise = app.subject_expertise
            if app.bio:
                profile.bio = app.bio
            if not profile.class_code:
                profile.class_code = TeacherService._generate_unique_class_code(db, app.institution_name)
            profile.is_verified = True
            profile.status = "VERIFIED"
            profile.is_class_active = True
            profile.approved_at = now_utc
            profile.approved_by = admin_user.id

        # 3.5. Update or create institution membership: role FACULTY, verification ADMIN_VERIFIED
        if app.institution_id:
            member = db.scalar(
                select(InstitutionMember).where(
                    InstitutionMember.user_id == applicant.id,
                    InstitutionMember.institution_id == app.institution_id,
                )
            )
            if member:
                member.role_in_institution = "FACULTY"
                member.verification = "ADMIN_VERIFIED"
                if app.department_id:
                    member.department_id = app.department_id
            else:
                member = InstitutionMember(
                    user_id=applicant.id,
                    institution_id=app.institution_id,
                    department_id=app.department_id,
                    role_in_institution="FACULTY",
                    verification="ADMIN_VERIFIED",
                )
                db.add(member)

        # 4. In-app notification
        class_code_str = profile.class_code or ""
        notif = Notification(
            user_id=applicant.id,
            title="Educator Application Approved! 🎉",
            message=f"Congratulations! Your educator application for {app.requested_role.title()} has been approved. Your class code is {class_code_str}.",
            type="SYSTEM",
            is_read=False,
        )
        db.add(notif)

        # 5. Admin audit log
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="APPROVE_APPLICATION",
            target_type="EDUCATOR_APPLICATION",
            target_id=str(app.id),
            details={"applicant_id": str(applicant.id), "role": app.requested_role},
            created_at=now_utc,
        )
        db.add(audit_entry)

        try:
            db.commit()
            db.refresh(app)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to approve educator application.",
            )

        return EducatorApplicationResponse.from_model(app)

    @staticmethod
    def reject_application(
        db: Session,
        application_id: UUID,
        admin_user: User,
        admin_note: str | None = None,
    ) -> EducatorApplicationResponse:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.status not in ("PENDING", "NEEDS_INFO"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reject application with status '{app.status}'. Only PENDING or NEEDS_INFO applications can be rejected.",
            )

        now_utc = datetime.now(timezone.utc)
        app.status = "REJECTED"
        app.admin_note = admin_note.strip() if admin_note else None
        app.reviewed_at = now_utc
        app.reviewed_by = admin_user.id
        app.documents_purge_at = now_utc + timedelta(days=30)

        # Notification to student
        note_text = f" Reason: {app.admin_note}" if app.admin_note else ""
        notif = Notification(
            user_id=app.user_id,
            title="Educator Application Update",
            message=f"Your application for educator status was not approved.{note_text} You may review your qualifications and reapply.",
            type="SYSTEM",
            is_read=False,
        )
        db.add(notif)

        # Admin audit log
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="REJECT_APPLICATION",
            target_type="EDUCATOR_APPLICATION",
            target_id=str(app.id),
            details={"applicant_id": str(app.user_id), "admin_note": app.admin_note},
            created_at=now_utc,
        )
        db.add(audit_entry)

        try:
            db.commit()
            db.refresh(app)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to reject educator application.",
            )

        return EducatorApplicationResponse.from_model(app)

    @staticmethod
    def request_more_info(
        db: Session,
        application_id: UUID,
        admin_user: User,
        message: str,
    ) -> EducatorApplicationResponse:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.status not in ("PENDING", "NEEDS_INFO"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot request more info on application with status '{app.status}'.",
            )

        now_utc = datetime.now(timezone.utc)
        app.status = "NEEDS_INFO"
        app.admin_feedback = message.strip()
        app.admin_note = f"[Admin Request]: {message.strip()}"
        app.reviewed_at = now_utc
        app.reviewed_by = admin_user.id

        notif = Notification(
            user_id=app.user_id,
            title="Additional Information Needed: Educator Application",
            message=f"Admin review requested more information: {message.strip()}",
            type="SYSTEM",
            is_read=False,
        )
        db.add(notif)

        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="REQUEST_MORE_INFO",
            target_type="EDUCATOR_APPLICATION",
            target_id=str(app.id),
            details={"applicant_id": str(app.user_id), "message": message.strip()},
            created_at=now_utc,
        )
        db.add(audit_entry)

        try:
            db.commit()
            db.refresh(app)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update application status.",
            )

        return EducatorApplicationResponse.from_model(app)

    @staticmethod
    def provide_more_info(
        db: Session,
        application_id: UUID,
        user_id: UUID,
        message: str | None = None,
        raw_files: list[tuple[bytes, str]] | None = None,
        document_type: str = "FACULTY_ID_CARD",
    ) -> EducatorApplicationResponse:
        app = db.scalar(
            select(EducatorApplication)
            .options(
                selectinload(EducatorApplication.user),
                selectinload(EducatorApplication.documents),
            )
            .where(EducatorApplication.id == application_id)
        )
        if not app:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Educator application not found.",
            )

        if app.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to update this application.",
            )

        if app.status != "NEEDS_INFO":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Application is not awaiting additional information.",
            )

        now_utc = datetime.now(timezone.utc)
        # Upload any new files provided
        files_list = raw_files or []
        for file_bytes, filename in files_list:
            # Check max documents
            active_docs = [d for d in app.documents if d.deleted_at is None]
            if len(active_docs) >= 3:
                break
            try:
                clean_bytes, mime_type, sha256 = SupabaseStorageService.validate_and_process_document(
                    file_bytes=file_bytes,
                    original_filename=filename,
                )
            except ValueError as ve:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))

            clean_doc_type = document_type.strip().upper() if document_type else "FACULTY_ID_CARD"
            if clean_doc_type not in VALID_DOCUMENT_TYPES:
                clean_doc_type = "OTHER_GOVT_ID"

            doc_id = uuid.uuid4()
            ext = "jpg" if mime_type == "image/jpeg" else ("png" if mime_type == "image/png" else "pdf")
            storage_path = f"educator-applications/{application_id}/{doc_id}.{ext}"

            SupabaseStorageService.upload_file(
                storage_path=storage_path,
                file_bytes=clean_bytes,
                mime_type=mime_type,
            )

            doc_model = EducatorApplicationDocument(
                id=doc_id,
                application_id=application_id,
                document_type=clean_doc_type,
                storage_path=storage_path,
                original_filename=filename,
                mime_type=mime_type,
                size_bytes=len(clean_bytes),
                sha256=sha256,
                uploaded_at=now_utc,
                created_at=now_utc,
                updated_at=now_utc,
            )
            db.add(doc_model)

        if message:
            old_feedback = app.admin_feedback or ""
            app.admin_feedback = f"{old_feedback}\n[Applicant Response]: {message.strip()}".strip()

        # Set status back to PENDING
        app.status = "PENDING"
        app.updated_at = now_utc

        try:
            db.commit()
            db.refresh(app)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to submit additional information.",
            )

        return EducatorApplicationResponse.from_model(app)
