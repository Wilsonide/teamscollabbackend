from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, status

from app.core.config import settings
from app.core.deps import CurrentUser, DBSession, TeamAdminUser
from app.schemas.team_invite import (
    TeamInviteAcceptExisting,
    TeamInviteCreate,
    TeamInviteOut,
    TeamInvitePreviewOut,
)
from app.services.team_invite import team_invite_service
from app.utils.mail import send_invite_email

router = APIRouter(prefix="/teams", tags=["Team invites"])


@router.post("/{team_id}/invites/", response_model=TeamInviteOut)
async def create_team_invite(
    team_id: UUID,
    payload: TeamInviteCreate,
    background_tasks: BackgroundTasks,
    session: DBSession,
    current_user: TeamAdminUser,  # already ensures admin
):
    """Admin-only: create a new invite and send email."""
    invite = await team_invite_service.create_invite(
        session=session,
        team_id=team_id,
        inviter=current_user.user,
        payload=payload,
    )

    # Send email asynchronously
    invite_link = f"{settings.frontend_url}/invite?token={invite.token}"

    background_tasks.add_task(
        send_invite_email,
        to_email=payload.invitee_email,
        invite_link=invite_link,
    )

    return invite


@router.get("/{team_id}/invites/", response_model=list[TeamInviteOut])
async def list_team_invites(
    team_id: UUID,
    session: DBSession,
    _: TeamAdminUser,  # ensures only admin can list
):
    """Admin-only: list all invites for a team."""
    invites = await team_invite_service.list_invites(session=session, team_id=team_id)
    return invites


@router.post("team/accept/existing", response_model=TeamInviteOut)
async def accept_invite_existing(
    payload: TeamInviteAcceptExisting,
    session: DBSession,
    current_user: CurrentUser,
):
    """Accept a team invite for an existing user."""
    invite = await team_invite_service.accept_invite_existing(
        session=session,
        token=payload.token,
        user=current_user,
    )

    return invite


@router.get("/team-invites/preview", response_model=TeamInvitePreviewOut)
async def preview_team_invite(
    token: str,
    session: DBSession,
):
    return await team_invite_service.preview_invite(
        session=session,
        raw_token=token,
    )


@router.delete(
    "/{team_id}/invites/{invite_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_invite(
    invite_id: UUID,
    team_id: UUID,
    session: DBSession,
    _: TeamAdminUser,
):
    """Admin-only: revoke an unused invite."""
    await team_invite_service.revoke_invite(
        session=session,
        invite_id=invite_id,
        team_id=team_id,
    )
