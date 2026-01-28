from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentUser, DBSession, TeamAdminUser
from app.models.teams import Team, TeamMember
from app.schemas.team import TeamCreate, TeamOut
from app.services.team_members import TeamMemberService
from app.services.teams import team_service

router = APIRouter(prefix="/teams", tags=["Teams"])
team_member_service = TeamMemberService()


@router.post("/", response_model=TeamOut)
async def create_team(
    payload: TeamCreate,
    session: DBSession,
    current_user: CurrentUser,
):
    """Create a new team. Creator automatically becomes admin."""
    team = await team_service.create_team(
        session, payload=payload, creator=current_user
    )

    # Add creator as admin
    await team_member_service.add_member_system(
        session=session,
        team_id=team.id,
        user_id=current_user.id,
        role="admin",
    )

    return team


@router.get("/", response_model=list[TeamOut])
async def list_teams(
    session: DBSession,
    current_user: CurrentUser,
):
    """List all teams the current user belongs to."""
    stmt = (
        select(Team)
        .join(TeamMember)
        .where(TeamMember.user_id == current_user.id)
        .options(selectinload(Team.members))
    )
    teams = (await session.execute(stmt)).scalars().all()
    return teams


@router.get("/{team_id}", response_model=TeamOut)
async def get_team(
    team_id: UUID,
    session: DBSession,
    current_user: CurrentUser,
):
    """Get team details if user is a member."""
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"
        )

    if current_user.id not in [m.user_id for m in team.members]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this team",
        )

    return team


@router.put("/{team_id}", response_model=TeamOut)
async def update_team(
    team_id: UUID,
    payload: TeamCreate,
    session: DBSession,
    _: TeamAdminUser,
):
    """Update team info. Admins only."""
    print("Updating team:", team_id, payload)
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"
        )

    team.name = payload.name or team.name
    team.description = payload.description or team.description
    await session.commit()
    await session.refresh(team)
    return team


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team(
    team_id: UUID,
    session: DBSession,
    _: TeamAdminUser,
):
    """Delete a team. Admins only."""
    team = await team_service.get_team(session, team_id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Team not found"
        )

    await session.delete(team)
    await session.commit()
