import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.institution_member import InstitutionMember
from app.models.student_teacher import StudentTeacher
from app.models.user import User


class ContentVisibilityService:

    @classmethod
    def check_access(
        cls,
        db: Session,
        user_id: uuid.UUID,
        author_id: uuid.UUID,
        visibility: str,
        institution_id: Optional[uuid.UUID] = None,
        is_hidden: bool = False,
        content_type: str = "content",
    ) -> None:
        """
        Validate if user_id can access this content item based on its visibility and hidden state.
        Raises HTTPException(404 or 403) if access is denied.
        """
        if user_id == author_id:
            return  # Author always has access

        user = db.scalar(select(User).where(User.id == user_id))
        is_admin = False
        if user:
            role_val = getattr(user.role, "name", None) or getattr(user, "role", None)
            if role_val == "ADMIN":
                is_admin = True
        if is_admin:
            return  # Admin always has access

        if is_hidden:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"This {content_type} is currently hidden for review.",
            )

        vis = (visibility or "CLASSROOM").upper()
        if vis == "CLASS_ONLY":
            vis = "CLASSROOM"

        if vis == "PUBLIC":
            return  # Public content is accessible to all authenticated users

        if vis == "CLASSROOM":
            st = db.scalar(
                select(StudentTeacher).where(
                    StudentTeacher.student_id == user_id,
                    StudentTeacher.teacher_id == author_id,
                )
            )
            if not st:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"This {content_type} is restricted to classroom students of the creator.",
                )
            return

        if vis == "INSTITUTION":
            target_inst_id = institution_id
            if not target_inst_id:
                target_inst_id = db.scalar(
                    select(InstitutionMember.institution_id).where(
                        InstitutionMember.user_id == author_id,
                        InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                    )
                )

            if not target_inst_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"This {content_type} is restricted to verified members of the author's institution.",
                )

            mem = db.scalar(
                select(InstitutionMember).where(
                    InstitutionMember.user_id == user_id,
                    InstitutionMember.institution_id == target_inst_id,
                    InstitutionMember.verification.in_(["EMAIL_VERIFIED", "ADMIN_VERIFIED"]),
                )
            )
            if not mem:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"This {content_type} is restricted to verified members of this institution.",
                )
            return
