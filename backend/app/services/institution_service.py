import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.admin_audit_log import AdminAuditLog
from app.models.department import Department
from app.models.institution import Institution
from app.models.institution_member import InstitutionMember
from app.models.role import Role
from app.models.teacher_profile import TeacherProfile
from app.models.team import Team
from app.models.university import University
from app.models.user import User
from app.schemas.institution import (
    ConfirmCollegeEmailOTPRequest,
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    InstitutionActionRequest,
    InstitutionAdminResponse,
    InstitutionCreateRequest,
    InstitutionMemberResponse,
    InstitutionPublicResponse,
    InstitutionUpdateRequest,
    MemberVerificationUpdateRequest,
    SetUserInstitutionRequest,
    UniversityCreate,
    UniversityResponse,
    UniversityUpdate,
    VerifyCollegeEmailRequest,
)
from app.core.config import settings
from app.services.email_otp_service import EmailOTPService
from app.services.email_service import EmailService


class InstitutionService:

    # ==========================================================================
    # Public & User Operations
    # ==========================================================================

    @staticmethod
    def get_universities(db: Session, query: Optional[str] = None) -> List[UniversityResponse]:
        stmt = select(University).where(University.status == "VERIFIED")
        if query and query.strip():
            stmt = stmt.where(
                or_(
                    University.name.ilike(f"%{query.strip()}%"),
                    University.short_name.ilike(f"%{query.strip()}%"),
                    University.city.ilike(f"%{query.strip()}%"),
                    University.state.ilike(f"%{query.strip()}%"),
                )
            )
        stmt = stmt.order_by(University.name.asc())
        universities = db.scalars(stmt).all()
        return [UniversityResponse.model_validate(u) for u in universities]

    @staticmethod
    def get_institutions(
        db: Session,
        query: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> List[InstitutionPublicResponse]:
        stmt = (
            select(Institution)
            .options(
                joinedload(Institution.university),
                joinedload(Institution.departments),
            )
            .where(Institution.status == "VERIFIED")
        )

        if query and query.strip():
            term = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    Institution.name.ilike(term),
                    Institution.city.ilike(term),
                    Institution.state.ilike(term),
                )
            )

        stmt = stmt.order_by(Institution.name.asc()).offset((page - 1) * page_size).limit(page_size)
        institutions = db.scalars(stmt).unique().all()

        results = []
        for inst in institutions:
            faculty_count = (
                db.scalar(
                    select(func.count(InstitutionMember.id)).where(
                        InstitutionMember.institution_id == inst.id,
                        InstitutionMember.role_in_institution == "FACULTY",
                        InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                        InstitutionMember.is_active.is_(True),
                    )
                )
                or 0
            )

            results.append(
                InstitutionPublicResponse(
                    id=inst.id,
                    name=inst.name,
                    university_id=inst.university_id,
                    university_name=inst.university.name if inst.university else None,
                    university_short_name=inst.university.short_name if inst.university else None,
                    city=inst.city,
                    state=inst.state,
                    address=inst.address,
                    website=inst.website,
                    official_email=inst.official_email,
                    email_domains=inst.email_domains or [],
                    status=inst.status,
                    departments=[DepartmentResponse.model_validate(d) for d in inst.departments],
                    verified_faculty_count=faculty_count,
                    public_teams_count=0,
                    created_at=inst.created_at,
                )
            )

        return results

    @staticmethod
    def get_institution_by_id(db: Session, institution_id: UUID) -> InstitutionPublicResponse:
        inst = db.scalar(
            select(Institution)
            .options(
                joinedload(Institution.university),
                joinedload(Institution.departments),
            )
            .where(Institution.id == institution_id)
        )
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        faculty_count = (
            db.scalar(
                select(func.count(InstitutionMember.id)).where(
                    InstitutionMember.institution_id == inst.id,
                    InstitutionMember.role_in_institution == "FACULTY",
                    InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                    InstitutionMember.is_active.is_(True),
                )
            )
            or 0
        )

        return InstitutionPublicResponse(
            id=inst.id,
            name=inst.name,
            university_id=inst.university_id,
            university_name=inst.university.name if inst.university else None,
            university_short_name=inst.university.short_name if inst.university else None,
            city=inst.city,
            state=inst.state,
            address=inst.address,
            website=inst.website,
            official_email=inst.official_email,
            email_domains=inst.email_domains or [],
            status=inst.status,
            departments=[DepartmentResponse.model_validate(d) for d in inst.departments],
            verified_faculty_count=faculty_count,
            public_teams_count=0,
            created_at=inst.created_at,
        )

    @staticmethod
    def submit_institution_request(
        db: Session,
        user: User,
        data: InstitutionCreateRequest,
    ) -> InstitutionPublicResponse:
        cleaned_domains = [
            d.strip().lower().lstrip("@") for d in data.email_domains if d and d.strip()
        ]

        resolved_univ_id = data.university_id
        if not resolved_univ_id and data.university_name and data.university_name.strip().lower() != "autonomous":
            matched_univ = db.scalar(
                select(University).where(University.name.ilike(data.university_name.strip()))
            )
            if matched_univ:
                resolved_univ_id = matched_univ.id

        new_inst = Institution(
            id=uuid.uuid4(),
            name=data.name.strip(),
            university_id=resolved_univ_id,
            city=data.city.strip(),
            state=data.state.strip(),
            address=data.address.strip() if data.address else None,
            website=data.website.strip() if data.website else None,
            official_email=data.official_email.strip() if data.official_email else None,
            email_domains=cleaned_domains,
            status="PENDING",
            submitted_by=user.id,
        )
        db.add(new_inst)

        audit = AdminAuditLog(
            admin_id=None,
            action="REQUEST_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(new_inst.id),
            details={
                "name": new_inst.name,
                "city": new_inst.city,
                "submitted_by": str(user.id),
                "submitter_email": user.email,
            },
        )
        db.add(audit)
        db.commit()
        db.refresh(new_inst)

        return InstitutionPublicResponse(
            id=new_inst.id,
            name=new_inst.name,
            university_id=new_inst.university_id,
            university_name=None,
            university_short_name=None,
            city=new_inst.city,
            state=new_inst.state,
            address=new_inst.address,
            website=new_inst.website,
            official_email=new_inst.official_email,
            email_domains=new_inst.email_domains or [],
            status=new_inst.status,
            departments=[],
            verified_faculty_count=0,
            public_teams_count=0,
            created_at=new_inst.created_at,
        )

    @staticmethod
    def get_user_institution_membership(
        db: Session,
        user_id: UUID,
    ) -> Optional[InstitutionMemberResponse]:
        member = db.scalar(
            select(InstitutionMember)
            .options(
                joinedload(InstitutionMember.user),
                joinedload(InstitutionMember.institution),
                joinedload(InstitutionMember.department),
            )
            .where(
                InstitutionMember.user_id == user_id,
                InstitutionMember.is_active.is_(True),
            )
        )
        if not member:
            return None

        u_name = f"{member.user.first_name or ''} {member.user.last_name or ''}".strip() or member.user.username
        return InstitutionMemberResponse(
            id=member.id,
            user_id=member.user_id,
            user_name=u_name,
            user_email=member.user.email,
            institution_id=member.institution_id,
            institution_name=member.institution.name if member.institution else None,
            department_id=member.department_id,
            department_name=member.department.name if member.department else None,
            department_code=member.department.code if member.department else None,
            role_in_institution=member.role_in_institution,
            verification=member.verification,
            college_email=member.college_email,
            is_active=member.is_active,
            joined_at=member.joined_at,
        )

    @staticmethod
    def set_user_institution(
        db: Session,
        user: User,
        data: SetUserInstitutionRequest,
    ) -> Optional[InstitutionMemberResponse]:
        # If user passes null -> clear institution (independent learner)
        if not data.institution_id:
            db.execute(
                delete(InstitutionMember).where(InstitutionMember.user_id == user.id)
            )
            db.commit()
            return None

        inst = db.scalar(
            select(Institution).where(Institution.id == data.institution_id)
        )
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        if inst.status != "VERIFIED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot join institution with status '{inst.status}'. Only verified institutions can be selected.",
            )

        if data.department_id:
            dept = db.scalar(
                select(Department).where(
                    Department.id == data.department_id,
                    Department.institution_id == inst.id,
                )
            )
            if not dept:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Selected department does not belong to this institution.",
                )

        # Check role in institution
        user_role = (user.role.name if user.role else "").upper()
        tp = db.scalar(select(TeacherProfile.id).where(TeacherProfile.user_id == user.id))
        is_faculty = user_role == "TEACHER" or tp is not None
        inst_role = "FACULTY" if is_faculty else "STUDENT"

        # Check domain verification
        user_email_domain = user.email.split("@")[-1].lower()
        inst_domains = [d.lower().lstrip("@") for d in (inst.email_domains or [])]

        if user.email_verified and user_email_domain in inst_domains:
            verification_status = "EMAIL_VERIFIED"
        else:
            verification_status = "UNVERIFIED"

        # Deactivate previous active memberships
        db.execute(
            delete(InstitutionMember).where(InstitutionMember.user_id == user.id)
        )

        member = InstitutionMember(
            id=uuid.uuid4(),
            user_id=user.id,
            institution_id=inst.id,
            department_id=data.department_id,
            role_in_institution=inst_role,
            verification=verification_status,
            college_email=user.email if verification_status == "EMAIL_VERIFIED" else None,
            is_active=True,
        )
        db.add(member)
        db.commit()
        db.refresh(member)

        return InstitutionService.get_user_institution_membership(db, user.id)

    @staticmethod
    def send_college_email_otp(
        db: Session,
        user: User,
        data: VerifyCollegeEmailRequest,
    ) -> dict:
        member = db.scalar(
            select(InstitutionMember)
            .options(joinedload(InstitutionMember.institution))
            .where(
                InstitutionMember.user_id == user.id,
                InstitutionMember.is_active.is_(True),
            )
        )
        if not member or not member.institution:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You must select an institution in your profile before verifying college email.",
            )

        college_email = data.email.strip().lower()
        email_domain = college_email.split("@")[-1]
        allowed_domains = [d.lower().lstrip("@") for d in (member.institution.email_domains or [])]

        if not allowed_domains or email_domain not in allowed_domains:
            domain_list = ", ".join(allowed_domains) if allowed_domains else "None registered"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email domain '@{email_domain}' does not match recognized domains for {member.institution.name}. Allowed: {domain_list}",
            )

        otp = EmailOTPService.create_otp(db=db, user_id=user.id)
        try:
            EmailService.send_email_otp(recipient=college_email, otp=otp)
        except Exception:
            # Fallback if email delivery is unconfigured in test/dev
            pass

        resp = {
            "success": True,
            "message": f"Verification code sent to {college_email}.",
        }
        if settings.DEBUG or getattr(settings, "TEST_DATABASE_URL", None):
            resp["dev_otp"] = otp
        return resp

    @staticmethod
    def confirm_college_email_otp(
        db: Session,
        user: User,
        data: ConfirmCollegeEmailOTPRequest,
    ) -> InstitutionMemberResponse:
        member = db.scalar(
            select(InstitutionMember)
            .options(
                joinedload(InstitutionMember.institution),
                joinedload(InstitutionMember.department),
            )
            .where(
                InstitutionMember.user_id == user.id,
                InstitutionMember.is_active.is_(True),
            )
        )
        if not member or not member.institution:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active institution membership found.",
            )

        college_email = data.email.strip().lower()
        email_domain = college_email.split("@")[-1]
        allowed_domains = [d.lower().lstrip("@") for d in (member.institution.email_domains or [])]

        if not allowed_domains or email_domain not in allowed_domains:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email domain '@{email_domain}' does not match institution's recognized domains.",
            )

        is_valid = EmailOTPService.verify_otp(
            db=db,
            user_id=user.id,
            otp=data.otp_code.strip(),
        )
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired verification code.",
            )

        member.verification = "EMAIL_VERIFIED"
        member.college_email = college_email
        db.commit()
        db.refresh(member)

        return InstitutionService.get_user_institution_membership(db, user.id)

    # ==========================================================================
    # Admin Operations
    # ==========================================================================

    @staticmethod
    def admin_list_universities(db: Session) -> List[UniversityResponse]:
        universities = db.scalars(
            select(University).order_by(University.name.asc())
        ).all()
        return [UniversityResponse.model_validate(u) for u in universities]

    @staticmethod
    def admin_create_university(
        db: Session,
        admin_user: User,
        data: UniversityCreate,
    ) -> UniversityResponse:
        existing = db.scalar(
            select(University).where(University.name.ilike(data.name.strip()))
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"University with name '{data.name}' already exists.",
            )

        univ = University(
            id=uuid.uuid4(),
            name=data.name.strip(),
            short_name=data.short_name.strip() if data.short_name else None,
            state=data.state.strip(),
            city=data.city.strip(),
            website=data.website.strip() if data.website else None,
            status=data.status.strip().upper(),
        )
        db.add(univ)

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="CREATE_UNIVERSITY",
            target_type="UNIVERSITY",
            target_id=str(univ.id),
            details={"name": univ.name, "city": univ.city, "status": univ.status},
        )
        db.add(audit)
        db.commit()
        db.refresh(univ)
        return UniversityResponse.model_validate(univ)

    @staticmethod
    def admin_update_university(
        db: Session,
        admin_user: User,
        university_id: UUID,
        data: UniversityUpdate,
    ) -> UniversityResponse:
        univ = db.scalar(select(University).where(University.id == university_id))
        if not univ:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="University not found.",
            )

        if data.name and data.name.strip():
            univ.name = data.name.strip()
        if data.short_name is not None:
            univ.short_name = data.short_name.strip() if data.short_name else None
        if data.state and data.state.strip():
            univ.state = data.state.strip()
        if data.city and data.city.strip():
            univ.city = data.city.strip()
        if data.website is not None:
            univ.website = data.website.strip() if data.website else None
        if data.status and data.status.strip():
            univ.status = data.status.strip().upper()

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="UPDATE_UNIVERSITY",
            target_type="UNIVERSITY",
            target_id=str(univ.id),
            details={"name": univ.name, "status": univ.status},
        )
        db.add(audit)
        db.commit()
        db.refresh(univ)
        return UniversityResponse.model_validate(univ)

    @staticmethod
    def admin_list_institutions(
        db: Session,
        status_filter: Optional[str] = None,
        q: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> List[InstitutionAdminResponse]:
        stmt = select(Institution).options(
            joinedload(Institution.university),
            joinedload(Institution.departments),
            joinedload(Institution.submitter),
        )

        if status_filter and status_filter.strip().upper() != "ALL":
            stmt = stmt.where(Institution.status == status_filter.strip().upper())

        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Institution.name.ilike(term),
                    Institution.city.ilike(term),
                    Institution.state.ilike(term),
                )
            )

        stmt = stmt.order_by(Institution.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        institutions = db.scalars(stmt).unique().all()

        results = []
        for inst in institutions:
            faculty_count = (
                db.scalar(
                    select(func.count(InstitutionMember.id)).where(
                        InstitutionMember.institution_id == inst.id,
                        InstitutionMember.role_in_institution == "FACULTY",
                        InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                        InstitutionMember.is_active.is_(True),
                    )
                )
                or 0
            )

            members_count = (
                db.scalar(
                    select(func.count(InstitutionMember.id)).where(
                        InstitutionMember.institution_id == inst.id,
                        InstitutionMember.is_active.is_(True),
                    )
                )
                or 0
            )

            submitter_name = None
            submitter_email = None
            if inst.submitter:
                submitter_name = f"{inst.submitter.first_name or ''} {inst.submitter.last_name or ''}".strip() or inst.submitter.username
                submitter_email = inst.submitter.email

            results.append(
                InstitutionAdminResponse(
                    id=inst.id,
                    name=inst.name,
                    university_id=inst.university_id,
                    university_name=inst.university.name if inst.university else None,
                    university_short_name=inst.university.short_name if inst.university else None,
                    city=inst.city,
                    state=inst.state,
                    address=inst.address,
                    website=inst.website,
                    official_email=inst.official_email,
                    email_domains=inst.email_domains or [],
                    status=inst.status,
                    departments=[DepartmentResponse.model_validate(d) for d in inst.departments],
                    verified_faculty_count=faculty_count,
                    public_teams_count=0,
                    created_at=inst.created_at,
                    submitted_by=inst.submitted_by,
                    submitter_name=submitter_name,
                    submitter_email=submitter_email,
                    verified_by=inst.verified_by,
                    verified_at=inst.verified_at,
                    members_count=members_count,
                )
            )

        return results

    @staticmethod
    def admin_approve_institution(
        db: Session,
        admin_user: User,
        institution_id: UUID,
    ) -> InstitutionPublicResponse:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        inst.status = "VERIFIED"
        inst.verified_by = admin_user.id
        inst.verified_at = datetime.now(timezone.utc)

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="APPROVE_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(inst.id),
            details={"name": inst.name, "status": "VERIFIED"},
        )
        db.add(audit)
        db.commit()
        db.refresh(inst)
        return InstitutionService.get_institution_by_id(db, inst.id)

    @staticmethod
    def admin_reject_institution(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        reason: Optional[str] = None,
    ) -> dict:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        inst.status = "REJECTED"

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="REJECT_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(inst.id),
            details={"name": inst.name, "reason": reason or "Rejected by administrator"},
        )
        db.add(audit)
        db.commit()
        return {"message": "Institution request rejected.", "reason": reason}

    @staticmethod
    def admin_suspend_institution(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        reason: Optional[str] = None,
    ) -> dict:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        inst.status = "SUSPENDED"

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="SUSPEND_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(inst.id),
            details={"name": inst.name, "reason": reason or "Suspended by administrator"},
        )
        db.add(audit)
        db.commit()
        return {"message": "Institution suspended successfully.", "status": "SUSPENDED"}

    @staticmethod
    def admin_reactivate_institution(
        db: Session,
        admin_user: User,
        institution_id: UUID,
    ) -> dict:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        inst.status = "VERIFIED"

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="REACTIVATE_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(inst.id),
            details={"name": inst.name, "status": "VERIFIED"},
        )
        db.add(audit)
        db.commit()
        return {"message": "Institution reactivated successfully.", "status": "VERIFIED"}

    @staticmethod
    def admin_update_institution(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        data: InstitutionUpdateRequest,
    ) -> InstitutionPublicResponse:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        if data.name and data.name.strip():
            inst.name = data.name.strip()
        if data.university_id is not None:
            inst.university_id = data.university_id
        if data.city and data.city.strip():
            inst.city = data.city.strip()
        if data.state and data.state.strip():
            inst.state = data.state.strip()
        if data.address is not None:
            inst.address = data.address.strip() if data.address else None
        if data.website is not None:
            inst.website = data.website.strip() if data.website else None
        if data.official_email is not None:
            inst.official_email = data.official_email.strip() if data.official_email else None
        if data.email_domains is not None:
            inst.email_domains = [d.strip().lower().lstrip("@") for d in data.email_domains if d and d.strip()]

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="UPDATE_INSTITUTION",
            target_type="INSTITUTION",
            target_id=str(inst.id),
            details={"name": inst.name, "university_id": str(inst.university_id) if inst.university_id else None},
        )
        db.add(audit)
        db.commit()
        db.refresh(inst)
        return InstitutionService.get_institution_by_id(db, inst.id)

    @staticmethod
    def admin_create_department(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        data: DepartmentCreate,
    ) -> DepartmentResponse:
        inst = db.scalar(select(Institution).where(Institution.id == institution_id))
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution not found.",
            )

        existing = db.scalar(
            select(Department).where(
                Department.institution_id == inst.id,
                Department.name.ilike(data.name.strip()),
            )
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Department with name '{data.name}' already exists in this institution.",
            )

        dept = Department(
            id=uuid.uuid4(),
            institution_id=inst.id,
            name=data.name.strip(),
            code=data.code.strip().upper(),
        )
        db.add(dept)

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="CREATE_DEPARTMENT",
            target_type="DEPARTMENT",
            target_id=str(dept.id),
            details={"institution_id": str(inst.id), "name": dept.name, "code": dept.code},
        )
        db.add(audit)
        db.commit()
        db.refresh(dept)
        return DepartmentResponse.model_validate(dept)

    @staticmethod
    def admin_update_department(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        dept_id: UUID,
        data: DepartmentUpdate,
    ) -> DepartmentResponse:
        dept = db.scalar(
            select(Department).where(
                Department.id == dept_id,
                Department.institution_id == institution_id,
            )
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Department not found in this institution.",
            )

        if data.name and data.name.strip():
            dept.name = data.name.strip()
        if data.code and data.code.strip():
            dept.code = data.code.strip().upper()

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="UPDATE_DEPARTMENT",
            target_type="DEPARTMENT",
            target_id=str(dept.id),
            details={"institution_id": str(institution_id), "name": dept.name, "code": dept.code},
        )
        db.add(audit)
        db.commit()
        db.refresh(dept)
        return DepartmentResponse.model_validate(dept)

    @staticmethod
    def admin_delete_department(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        dept_id: UUID,
    ) -> dict:
        dept = db.scalar(
            select(Department).where(
                Department.id == dept_id,
                Department.institution_id == institution_id,
            )
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Department not found in this institution.",
            )

        dept_name = dept.name
        db.delete(dept)

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="DELETE_DEPARTMENT",
            target_type="DEPARTMENT",
            target_id=str(dept_id),
            details={"institution_id": str(institution_id), "name": dept_name},
        )
        db.add(audit)
        db.commit()
        return {"success": True, "message": f"Department '{dept_name}' deleted successfully."}

    @staticmethod
    def admin_list_members(
        db: Session,
        institution_id: UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> List[InstitutionMemberResponse]:
        members = (
            db.scalars(
                select(InstitutionMember)
                .options(
                    joinedload(InstitutionMember.user),
                    joinedload(InstitutionMember.institution),
                    joinedload(InstitutionMember.department),
                )
                .where(
                    InstitutionMember.institution_id == institution_id,
                    InstitutionMember.is_active.is_(True),
                )
                .order_by(InstitutionMember.joined_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .unique()
            .all()
        )

        results = []
        for m in members:
            u_name = f"{m.user.first_name or ''} {m.user.last_name or ''}".strip() or m.user.username
            results.append(
                InstitutionMemberResponse(
                    id=m.id,
                    user_id=m.user_id,
                    user_name=u_name,
                    user_email=m.user.email,
                    institution_id=m.institution_id,
                    institution_name=m.institution.name if m.institution else None,
                    department_id=m.department_id,
                    department_name=m.department.name if m.department else None,
                    department_code=m.department.code if m.department else None,
                    role_in_institution=m.role_in_institution,
                    verification=m.verification,
                    college_email=m.college_email,
                    is_active=m.is_active,
                    joined_at=m.joined_at,
                )
            )
        return results

    @staticmethod
    def admin_update_member_verification(
        db: Session,
        admin_user: User,
        institution_id: UUID,
        user_id: UUID,
        data: MemberVerificationUpdateRequest,
    ) -> InstitutionMemberResponse:
        member = db.scalar(
            select(InstitutionMember)
            .options(
                joinedload(InstitutionMember.user),
                joinedload(InstitutionMember.institution),
                joinedload(InstitutionMember.department),
            )
            .where(
                InstitutionMember.institution_id == institution_id,
                InstitutionMember.user_id == user_id,
                InstitutionMember.is_active.is_(True),
            )
        )
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Institution member not found.",
            )

        old_verification = member.verification
        member.verification = data.verification

        audit = AdminAuditLog(
            admin_id=admin_user.id,
            action="MEMBER_VERIFIED_BY_ADMIN",
            target_type="INSTITUTION_MEMBER",
            target_id=str(user_id),
            details={
                "member_id": str(member.id),
                "institution_id": str(institution_id),
                "old_verification": old_verification,
                "new_verification": member.verification,
            },
        )
        db.add(audit)
        db.commit()
        db.refresh(member)

        u_name = f"{member.user.first_name or ''} {member.user.last_name or ''}".strip() or member.user.username
        return InstitutionMemberResponse(
            id=member.id,
            user_id=member.user_id,
            user_name=u_name,
            user_email=member.user.email,
            institution_id=member.institution_id,
            institution_name=member.institution.name if member.institution else None,
            department_id=member.department_id,
            department_name=member.department.name if member.department else None,
            department_code=member.department.code if member.department else None,
            role_in_institution=member.role_in_institution,
            verification=member.verification,
            college_email=member.college_email,
            is_active=member.is_active,
            joined_at=member.joined_at,
        )
