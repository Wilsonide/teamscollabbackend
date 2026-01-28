from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DBSession
from app.models.team_invite import TeamInvite
from app.models.users import User
from app.schemas.team_invite import (
    TeamInviteAcceptNew,
    TeamInviteCreate,
    TeamInvitePreviewOut,
)
from app.services.team_members import team_member_service
from security import generate_invite_token, hash_invite_token, hash_password


class TeamInviteService:
    async def accept_invite_existing(
        self,
        session: DBSession,
        *,
        token: str,
        user: User,
    ) -> TeamInvite:
        token_hash = hash_invite_token(token)

        stmt = (
            select(TeamInvite)
            .where(
                TeamInvite.token == token_hash,
                TeamInvite.used.is_(False),
                TeamInvite.expires_at > datetime.now(tz=UTC),
            )
            .with_for_update()
        )

        invite = (await session.execute(stmt)).scalar_one_or_none()
        if not invite:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired invite",
            )

        # ✅ SYSTEM-LEVEL membership creation (idempotent)
        await team_member_service.add_member_system(
            session,
            team_id=invite.team_id,
            user_id=user.id,
            role="member",
        )

        invite.used = True
        invite.accepted_user_id = user.id
        invite.accepted_at = datetime.now(tz=UTC)

        await session.commit()
        await session.refresh(invite)
        return invite

    async def accept_invite_new(
        self,
        session: DBSession,
        *,
        payload: TeamInviteAcceptNew,
    ) -> TeamInvite:
        token_hash = hash_invite_token(payload.token)

        stmt = (
            select(TeamInvite)
            .where(
                TeamInvite.token == token_hash,
                TeamInvite.used.is_(False),
                TeamInvite.expires_at > datetime.now(tz=UTC),
            )
            .with_for_update()
        )

        invite = (await session.execute(stmt)).scalar_one_or_none()
        if not invite:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired invite",
            )

        if payload.email.lower() != invite.invitee_email.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email mismatch with invite",
            )

        new_user = User(
            user_name=payload.user_name,
            email=payload.email.lower(),
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            is_verified=True,  # invite-trusted
        )
        session.add(new_user)
        await session.flush()

        # ✅ SYSTEM-LEVEL membership creation
        await team_member_service.add_member_system(
            session,
            team_id=invite.team_id,
            user_id=new_user.id,
            role="member",
        )

        invite.used = True
        invite.accepted_user_id = new_user.id
        invite.accepted_at = datetime.now(tz=UTC)

        await session.commit()
        await session.refresh(invite)
        return invite

    async def create_invite(
        self,
        session: DBSession,
        *,
        team_id: UUID,
        inviter: User,
        payload: TeamInviteCreate,
        expires_in_minutes: int = 60 * 24,
    ) -> TeamInvite:
        raw_token = generate_invite_token()
        token_hash = hash_invite_token(raw_token)

        invite = TeamInvite(
            id=uuid4(),
            team_id=team_id,
            inviter_id=inviter.id,
            invitee_email=payload.invitee_email.lower(),
            token=token_hash,
            expires_at=datetime.now(tz=UTC) + timedelta(minutes=expires_in_minutes),
            used=False,
        )

        session.add(invite)
        await session.commit()
        await session.refresh(invite)

        # Attach raw token ONLY for email sending
        invite.token = raw_token
        return invite

    async def list_invites(
        self,
        session: DBSession,
        *,
        team_id: UUID,
    ) -> list[TeamInvite]:
        stmt = (
            select(TeamInvite)
            .where(TeamInvite.team_id == team_id)
            .options(
                selectinload(TeamInvite.inviter),
                selectinload(TeamInvite.accepted_user),
            )
            .order_by(TeamInvite.created_at.desc())
        )
        return (await session.execute(stmt)).scalars().all()

    async def revoke_invite(
        self,
        session: DBSession,
        *,
        invite_id: UUID,
        team_id: UUID,
    ) -> None:
        stmt = select(TeamInvite).where(
            TeamInvite.id == invite_id,
            TeamInvite.team_id == team_id,
            TeamInvite.used.is_(False),
        )

        invite = (await session.execute(stmt)).scalar_one_or_none()
        if not invite:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invite not found or already used",
            )

        await session.delete(invite)
        await session.commit()

    async def preview_invite(
        self,
        session: DBSession,
        *,
        raw_token: str,
    ) -> TeamInvitePreviewOut:
        token_hash = hash_invite_token(raw_token)

        stmt = (
            select(TeamInvite)
            .where(TeamInvite.token == token_hash)
            .options(selectinload(TeamInvite.team))
        )

        invite = (await session.execute(stmt)).scalar_one_or_none()
        if not invite:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invite not found",
            )

        is_expired = invite.expires_at < datetime.now(tz=UTC)

        user_stmt = select(User).where(User.email == invite.invitee_email)
        existing_user = (await session.execute(user_stmt)).scalar_one_or_none()

        return TeamInvitePreviewOut(
            team_id=invite.team_id,
            team_name=invite.team.name,
            invitee_email=invite.invitee_email,
            expires_at=invite.expires_at,
            is_expired=is_expired,
            is_used=invite.used,
            requires_signup=existing_user is None,
        )


team_invite_service = TeamInviteService()
