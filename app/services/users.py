from datetime import UTC, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.deps import DBSession
from app.models.refresh_token import RefreshToken
from app.models.users import User
from app.schemas.user import UserCreate
from security import hash_password


class UserService:
    async def get_all_users(self, session: DBSession) -> list[User]:
        """Fetch all users ordered by creation date descending, preload relations."""
        stmt = (
            select(User)
            .options(
                selectinload(User.refresh_token),
                selectinload(User.email_verification),
                selectinload(User.team_memberships),
            )
            .order_by(desc(User.created_at))
        )
        result = await session.execute(stmt)
        return result.scalars().all()

    async def get_user_by_id(self, session: DBSession, user_id) -> User:
        """Fetch a single user by ID, including auth relationships."""
        stmt = (
            select(User)
            .options(
                selectinload(User.refresh_token),
                selectinload(User.email_verification),
                selectinload(User.team_memberships),
            )
            .where(User.id == user_id)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user(self, session: DBSession, user_email: str) -> User | None:
        """Fetch a single user by email, including auth relationships."""
        stmt = (
            select(User)
            .options(
                selectinload(User.refresh_token),
                selectinload(User.email_verification),
                selectinload(User.team_memberships),
            )
            .where(User.email == user_email)
        )
        res = await session.execute(stmt)
        cur_user = res.scalar_one_or_none()
        return cur_user

    async def get_user_by_refresh(
        self,
        session: DBSession,
        token: str,
    ) -> User | None:
        """
        Fetch a single user by refresh token.

        Uses join because refresh_token is a separate 1-to-1 table.
        """
        stmt = (
            select(User)
            .join(User.refresh_token)
            .options(selectinload(User.refresh_token))
            .where(RefreshToken.token == token)
            .with_for_update()
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def create_user(
        self,
        session: DBSession,
        *,
        data: UserCreate,
    ) -> User:
        email = data.email.lower()

        user = User(
            email=email,
            user_name=data.user_name,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
            is_verified=False,
        )

        session.add(user)

        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already exists",
            ) from None

        await session.refresh(user)
        return user

    async def set_user_refresh_token(
        self,
        session: DBSession,
        user: User,
        refresh_token_hash: str,
    ):
        """Set or update a user's refresh token."""
        expires_at = datetime.now(UTC) + timedelta(
            days=settings.refresh_token_expire_days,
        )
        if user.refresh_token:
            user.refresh_token.token = refresh_token_hash
            user.refresh_token.expires_at = expires_at
        else:
            user.refresh_token = RefreshToken(
                token=refresh_token_hash,
                user_id=user.id,
                expires_at=expires_at,
            )

        await session.flush()

    async def update_user(
        self,
        session: DBSession,
        *,
        user_email: str,
        update_data: dict,
    ) -> User | None:
        """Update fields of a user by email."""
        stmt = select(User).where(User.email == user_email).with_for_update()
        user = (await session.execute(stmt)).scalar_one_or_none()
        if not user:
            return None

        for key, value in update_data.items():
            setattr(user, key, value)

        await session.commit()
        await session.refresh(user)
        return user

    async def delete_user(self, session: DBSession, *, user_email: str) -> None:
        """Delete a user by email."""
        stmt = select(User).where(User.email == user_email).with_for_update()
        user = (await session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        await session.delete(user)
        await session.commit()


user_service = UserService()
