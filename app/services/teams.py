from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DBSession
from app.models.teams import Team, TeamMember
from app.models.users import User
from app.schemas.team import TeamCreate


class TeamService:
    async def create_team(
        self,
        session: DBSession,
        *,
        payload: TeamCreate,
        creator: User,
    ) -> Team:
        # Prevent race conditions on team name
        stmt = select(Team).where(Team.name == payload.name).with_for_update()
        if (await session.execute(stmt)).scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Team name already exists",
            )

        team = Team(name=payload.name, description=payload.description)
        session.add(team)
        await session.flush()  # assign team.id

        membership = TeamMember(
            user_id=creator.id,
            team_id=team.id,
            role="admin",
        )
        session.add(membership)

        await session.commit()
        await session.refresh(team)
        return team

    async def get_team(
        self,
        session: DBSession,
        *,
        team_id,
    ) -> Team | None:
        stmt = (
            select(Team)
            .options(selectinload(Team.members).selectinload(TeamMember.user))
            .where(Team.id == team_id)
        )
        return (await session.execute(stmt)).scalar_one_or_none()


team_service = TeamService()
