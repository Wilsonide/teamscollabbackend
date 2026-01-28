from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.core.deps import CurrentUser, DBSession, TeamAdminUser
from app.schemas.team_member import TeamMemberAdd, TeamMemberOut, TeamMemberRoleUpdate
from app.services.team_members import TeamMemberService
from app.services.teams import team_service
from app.services.users import user_service

router = APIRouter(prefix="/teams/{team_id}/members", tags=["Team Members"])
team_member_service = TeamMemberService()


@router.get("/", response_model=list[TeamMemberOut])
async def list_members(
    team_id: UUID,
    session: DBSession,
    current_user: CurrentUser,
):
    """List all members of a team if user belongs to it."""
    members = await team_member_service.get_team_members(session, team_id=team_id)
    if current_user.id not in [m.user_id for m in members]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this team",
        )
    return members


@router.post("/", response_model=TeamMemberOut)
async def add_member(
    team_id: UUID,
    payload: TeamMemberAdd,
    session: DBSession,
    _: TeamAdminUser,
):
    """Add a new member to the team. Admins only."""
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"
        )

    member = await team_member_service.add_member(
        session=session,
        team_id=team_id,
        payload=payload,
    )
    return member


@router.put("/{user_id}", response_model=TeamMemberOut)
async def update_role(
    team_id: UUID,
    user_id: UUID,
    payload: TeamMemberRoleUpdate,
    session: DBSession,
    _: TeamAdminUser,
):
    """Update a member's role. Admins only."""
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found",
        )

    user = await user_service.get_user_by_id(session, user_id=user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    member = await team_member_service.change_role(
        session=session, team=team, user=user, payload=payload
    )
    return member


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    team_id: UUID,
    user_id: UUID,
    session: DBSession,
    _: TeamAdminUser,
):
    """Remove a member from the team. Admins only."""
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"
        )

    user = await user_service.get_user_by_id(session, user_id=user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    await team_member_service.remove_member(session=session, team=team, user=user)
