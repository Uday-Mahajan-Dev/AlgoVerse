import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_verified_teacher
from app.models.user import User
from app.schemas.team import (
    TeamAnnouncementCreate,
    TeamAnnouncementResponse,
    TeamCreateRequest,
    TeamDetailResponse,
    TeamDiscoverItemResponse,
    TeamJoinByCodeRequest,
    TeamJoinedItemResponse,
    TeamListItemResponse,
    TeamUpdateRequest,
)
from app.services.team_service import TeamService

router = APIRouter()


# ---------------------------------------------------------------------------
# Static paths first (before /{id})
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=TeamDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new team (verified faculty only)",
)
def create_team(
    req: TeamCreateRequest,
    current_teacher: User = Depends(get_verified_teacher),
    db: Session = Depends(get_db),
):
    return TeamService.create_team(db=db, teacher_id=current_teacher.id, req=req)


@router.get(
    "",
    response_model=List[TeamListItemResponse],
    summary="List faculty's owned teams (faculty CRUD /teams)",
)
def list_teams_root(
    current_teacher: User = Depends(get_verified_teacher),
    db: Session = Depends(get_db),
):
    return TeamService.get_my_teams(db=db, teacher_id=current_teacher.id)


@router.get(
    "/mine",
    response_model=List[TeamListItemResponse],
    summary="List faculty's owned teams with member and request counts",
)
def get_my_teams(
    current_teacher: User = Depends(get_verified_teacher),
    db: Session = Depends(get_db),
):
    return TeamService.get_my_teams(db=db, teacher_id=current_teacher.id)


@router.get(
    "/discover",
    response_model=List[TeamDiscoverItemResponse],
    summary="Discover public teams",
)
def discover_public_teams(
    q: Optional[str] = Query(None, description="Search term for team name or faculty"),
    subject: Optional[str] = Query(None, description="Filter by subject"),
    institution_id: Optional[uuid.UUID] = Query(None, description="Filter by institution ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.discover_public_teams(
        db=db, student_id=current_user.id, q=q, subject=subject, institution_id=institution_id
    )


@router.get(
    "/joined",
    response_model=List[TeamJoinedItemResponse],
    summary="List teams the current student is an active member of",
)
def get_my_joined_teams(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.get_my_joined_teams(db=db, student_id=current_user.id)


@router.post(
    "/join-by-code",
    status_code=status.HTTP_200_OK,
    summary="Submit a join request for a private team using class code",
)
def join_by_code(
    req: TeamJoinByCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.join_by_code(
        db=db, student_id=current_user.id, code=req.code, message=req.message
    )


# ---------------------------------------------------------------------------
# Dynamic /{id} routes
# ---------------------------------------------------------------------------

@router.get(
    "/{id}",
    response_model=TeamDetailResponse,
    summary="Get full team details (faculty owner only)",
)
def get_team_detail(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.get_team_detail(db=db, team_id=id, user_id=current_user.id)


@router.patch(
    "/{id}",
    response_model=TeamDetailResponse,
    summary="Update team settings (faculty owner only)",
)
def update_team(
    id: uuid.UUID,
    req: TeamUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.update_team(
        db=db, team_id=id, user_id=current_user.id, req=req
    )


@router.post(
    "/{id}/regenerate-code",
    response_model=TeamDetailResponse,
    summary="Regenerate class code for a private team (faculty owner only)",
)
def regenerate_class_code(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.regenerate_class_code(
        db=db, team_id=id, user_id=current_user.id
    )


@router.post(
    "/{id}/archive",
    response_model=TeamDetailResponse,
    summary="Archive team (sets is_active to false, faculty owner only)",
)
def archive_team(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.archive_team(db=db, team_id=id, user_id=current_user.id)


@router.post(
    "/{id}/requests/{request_id}/approve",
    summary="Approve join request for a private team (faculty owner only)",
)
def approve_join_request(
    id: uuid.UUID,
    request_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.approve_join_request(
        db=db, team_id=id, request_id=request_id, teacher_id=current_user.id
    )


@router.post(
    "/{id}/requests/{request_id}/reject",
    summary="Reject join request for a private team (faculty owner only)",
)
def reject_join_request(
    id: uuid.UUID,
    request_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.reject_join_request(
        db=db, team_id=id, request_id=request_id, teacher_id=current_user.id
    )


@router.delete(
    "/{id}/members/{student_id}",
    summary="Remove a member from the team (faculty owner only)",
)
def remove_member(
    id: uuid.UUID,
    student_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.remove_member(
        db=db, team_id=id, student_id=student_id, teacher_id=current_user.id
    )


@router.post(
    "/{id}/announcements",
    response_model=TeamAnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Post an announcement to the team (faculty owner only, max 20/day)",
)
def post_announcement(
    id: uuid.UUID,
    req: TeamAnnouncementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.post_announcement(
        db=db, team_id=id, user_id=current_user.id, req=req
    )


@router.get(
    "/{id}/announcements",
    response_model=List[TeamAnnouncementResponse],
    summary="List team announcements (faculty owner or active member)",
)
def list_announcements(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.list_announcements(
        db=db, team_id=id, user_id=current_user.id
    )


@router.post(
    "/{id}/join",
    summary="Instantly join a public team (active student)",
)
def join_public_team(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.join_public_team(
        db=db, team_id=id, student_id=current_user.id
    )


@router.post(
    "/{id}/leave",
    summary="Leave a team (active student member)",
)
def leave_team(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return TeamService.leave_team(
        db=db, team_id=id, student_id=current_user.id
    )

