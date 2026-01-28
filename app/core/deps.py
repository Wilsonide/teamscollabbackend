from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.teams import TeamMember
from app.models.users import User
from security import JWTBearer

from .config import settings
from .db import get_db

oauth2_scheme = JWTBearer()


async def get_current_user(
    session: Annotated[AsyncSession, Depends(get_db)],
    access_token: str = Depends(oauth2_scheme),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            access_token, key=settings.secret_key, algorithms=[settings.algorithm]
        )
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError as err:
        raise credentials_exception from err

    user = await session.get(User, UUID(user_id))
    if user.role == "system":
        raise HTTPException(
            status_code=403,
            detail="System users are not allowed to authenticate",
        )

    if user is None:
        raise credentials_exception
    return user


async def requires_verified_user(user: Annotated[User, Depends(get_current_user)]):
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required",
        )
    return user


DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
VerifiedUser = Annotated[User, Depends(requires_verified_user)]


async def requires_team_membership(
    team_id: UUID,
    user: VerifiedUser,
    db: DBSession,
) -> User:
    result = await db.execute(
        select(TeamMember).where(
            TeamMember.user_id == user.id,
            TeamMember.team_id == team_id,
        ),
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=403, detail="User not member of team")
    return membership


async def require_team_admin(
    team_id: UUID,
    session: DBSession,
    current_user: VerifiedUser,
) -> TeamMember:
    stmt = select(TeamMember).where(
        TeamMember.team_id == team_id,
        TeamMember.user_id == current_user.id,
        TeamMember.role == "admin",
    )

    member = (await session.execute(stmt)).scalar_one_or_none()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    return member


TeamMemberUser = Annotated[TeamMember, Depends(requires_team_membership)]
TeamAdminUser = Annotated[TeamMember, Depends(require_team_admin)]
