from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.educator_application import (
    EducatorApplicationDocumentResponse,
    EducatorApplicationResponse,
)
from app.services.educator_application_service import EducatorApplicationService

router = APIRouter(
    prefix="/educator-applications",
    tags=["Educator Applications"],
)


@router.post(
    "",
    response_model=EducatorApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit educator application with government ID document",
)
async def create_educator_application(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content_type = request.headers.get("content-type", "")
    raw_files = []

    institution_id = None
    department_id = None

    if "application/json" in content_type:
        body = await request.json()
        requested_role = body.get("requested_role")
        date_of_birth_str = body.get("date_of_birth")
        institution_name = body.get("institution_name")
        inst_id_val = body.get("institution_id")
        if inst_id_val:
            try:
                institution_id = UUID(str(inst_id_val))
            except ValueError:
                pass
        dept_id_val = body.get("department_id")
        if dept_id_val:
            try:
                department_id = UUID(str(dept_id_val))
            except ValueError:
                pass
        designation = body.get("designation")
        subject_expertise = body.get("subject_expertise")
        bio = body.get("bio")
        supervisor_email = body.get("supervisor_email")
        consent = bool(body.get("consent", False))
        document_type = body.get("document_type") or "FACULTY_ID_CARD"
    elif "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        requested_role = form.get("requested_role")
        date_of_birth_str = form.get("date_of_birth")
        institution_name = form.get("institution_name")
        inst_id_val = form.get("institution_id")
        if inst_id_val:
            try:
                institution_id = UUID(str(inst_id_val))
            except ValueError:
                pass
        dept_id_val = form.get("department_id")
        if dept_id_val:
            try:
                department_id = UUID(str(dept_id_val))
            except ValueError:
                pass
        designation = form.get("designation")
        subject_expertise = form.get("subject_expertise")
        bio = form.get("bio")
        supervisor_email = form.get("supervisor_email")
        consent_val = form.get("consent")
        consent = consent_val in (True, "true", "True", "1", 1)
        document_type = form.get("document_type") or "FACULTY_ID_CARD"

        form_files = form.getlist("files") or []
        single_file = form.get("file")
        if single_file and single_file not in form_files:
            form_files.append(single_file)

        for f in form_files:
            if hasattr(f, "read"):
                content = await f.read()
                if len(content) > 0:
                    raw_files.append((content, f.filename or "document.jpg"))
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported Content-Type. Expected multipart/form-data or application/json.",
        )

    if not requested_role or not date_of_birth_str or not institution_name or not designation or not subject_expertise:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required application fields.",
        )

    try:
        dob = date.fromisoformat(str(date_of_birth_str))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Expected YYYY-MM-DD.",
        )

    return EducatorApplicationService.create_application_with_documents(
        db=db,
        user_id=current_user.id,
        requested_role=str(requested_role),
        date_of_birth=dob,
        institution_name=str(institution_name),
        designation=str(designation),
        subject_expertise=str(subject_expertise),
        bio=str(bio) if bio else None,
        supervisor_email=str(supervisor_email) if supervisor_email else None,
        consent=consent,
        document_type=str(document_type),
        raw_files=raw_files,
        institution_id=institution_id,
        department_id=department_id,
    )


@router.post(
    "/{application_id}/provide-info",
    response_model=EducatorApplicationResponse,
    summary="Provide additional info / document in response to NEEDS_INFO",
)
async def provide_more_info_on_application(
    application_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content_type = request.headers.get("content-type", "")
    message = None
    raw_files = []
    document_type = "FACULTY_ID_CARD"

    if "application/json" in content_type:
        body = await request.json()
        message = body.get("message")
        document_type = body.get("document_type") or "FACULTY_ID_CARD"
    elif "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        message = form.get("message")
        document_type = form.get("document_type") or "FACULTY_ID_CARD"
        form_files = form.getlist("files") or []
        single_file = form.get("file")
        if single_file and single_file not in form_files:
            form_files.append(single_file)
        for f in form_files:
            if hasattr(f, "read"):
                content = await f.read()
                if len(content) > 0:
                    raw_files.append((content, f.filename or "document.jpg"))

    return EducatorApplicationService.provide_more_info(
        db=db,
        application_id=application_id,
        user_id=current_user.id,
        message=message,
        raw_files=raw_files,
        document_type=document_type,
    )


@router.post(
    "/{application_id}/documents",
    response_model=EducatorApplicationDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload additional/replacement document to pending educator application",
)
async def upload_application_document(
    application_id: UUID,
    file: UploadFile = File(...),
    document_type: str = Form("AADHAAR_MASKED"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return EducatorApplicationService.add_document_to_application(
        db=db,
        application_id=application_id,
        user_id=current_user.id,
        document_type=document_type,
        file_bytes=content,
        original_filename=file.filename or "document.jpg",
    )


@router.get(
    "/{application_id}/documents",
    response_model=list[EducatorApplicationDocumentResponse],
    summary="List uploaded documents for applicant's own application",
)
def list_application_documents(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.list_application_documents(
        db=db,
        application_id=application_id,
        user_id=current_user.id,
    )


@router.delete(
    "/{application_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete uploaded document while application is pending",
)
def delete_application_document(
    application_id: UUID,
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    EducatorApplicationService.delete_application_document(
        db=db,
        application_id=application_id,
        document_id=document_id,
        user_id=current_user.id,
    )


@router.get(
    "/me",
    response_model=EducatorApplicationResponse | None,
    summary="Get current user's latest educator application and status",
)
def get_my_educator_application(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.get_user_application(
        db=db,
        user_id=current_user.id,
    )


@router.post(
    "/me/cancel",
    response_model=EducatorApplicationResponse,
    summary="Cancel current pending educator application",
)
def cancel_my_educator_application(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return EducatorApplicationService.cancel_user_application(
        db=db,
        user_id=current_user.id,
    )
