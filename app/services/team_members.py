from fastapi import HTTPException, status
from sqlalchemy import UUID, select
from sqlalchemy.orm import selectinload

from app.core.deps import DBSession
from app.models.teams import Team, TeamMember
from app.models.users import User
from app.schemas.team_member import TeamMemberAdd, TeamMemberRoleUpdate


class TeamMemberService:
    async def get_team_members(self, session: DBSession, team_id: UUID):
        stmt = (
            select(TeamMember)
            .where(TeamMember.team_id == team_id)
            .options(selectinload(TeamMember.user))
        )
        return (await session.execute(stmt)).scalars().all()

    async def add_member(
        self,
        session: DBSession,
        *,
        team_id: UUID,
        payload: TeamMemberAdd,
    ) -> TeamMember:
        stmt = (
            select(TeamMember)
            .where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == payload.user_id,
            )
            .with_for_update()
        )

        if (await session.execute(stmt)).scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already in team",
            )

        member = TeamMember(
            team_id=team_id,
            user_id=payload.user_id,
            role=payload.role,
        )

        session.add(member)
        await session.commit()
        await session.refresh(member)
        return member

    async def change_role(
        self,
        session: DBSession,
        *,
        team_id: UUID,
        user_id: UUID,
        payload: TeamMemberRoleUpdate,
    ) -> TeamMember:
        stmt = (
            select(TeamMember)
            .options(selectinload(TeamMember.user))
            .where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == user_id,
            )
            .with_for_update()
        )

        member = (await session.execute(stmt)).scalar_one_or_none()
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership not found",
            )

        member.role = payload.role
        await session.commit()
        await session.refresh(member)
        return member

    async def remove_member(
        self,
        session: DBSession,
        *,
        team_id: Team,
        user_id: User,
    ) -> None:
        stmt = (
            select(TeamMember)
            .where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == user_id,
            )
            .with_for_update()
        )

        member = (await session.execute(stmt)).scalar_one_or_none()
        if not member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not in team",
            )

        await session.delete(member)
        await session.commit()

    async def add_member_system(
        self,
        session: DBSession,
        *,
        team_id: UUID,
        user_id: UUID,
        role: str = "member",
    ) -> TeamMember:
        """
        SYSTEM-LEVEL membership creation.

        - Idempotent
        - No permission checks
        - Used by invites, signup, login flows
        """
        stmt = (
            select(TeamMember)
            .where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == user_id,
            )
            .with_for_update()
        )

        member = (await session.execute(stmt)).scalar_one_or_none()
        if member:
            return member

        member = TeamMember(
            team_id=team_id,
            user_id=user_id,
            role=role,
        )

        session.add(member)
        await session.flush()
        return member


team_member_service = TeamMemberService()
