from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Cookie,
    HTTPException,
    Query,
    Response,
    status,
)

from app.core.config import settings
from app.core.deps import CurrentUser, DBSession
from app.schemas.team_invite import TeamInviteAcceptNew
from app.schemas.user import UserCreate, UserLogin, UserOut
from app.services.team_invite import team_invite_service
from app.services.users import UserService
from app.services.verification import email_verification_service
from app.utils.mail import send_verification_email
from security import (
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
    verify_password,
)

router = APIRouter(tags=["Authentication"], prefix="/auth")

user_service = UserService()


@router.post("/signup", response_model=dict)
async def signup(
    payload: UserCreate,
    session: DBSession,
    background_tasks: BackgroundTasks,
    invite_token: str | None = None,  # optional invite token
):
    """
    Signup a new user.

    If an invite_token is provided, automatically join the team.
    """
    # Check if user already exists
    existing_user = await user_service.get_user(session, payload.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists",
        )

    # If invite_token is provided, use TeamInviteService to create user + membership
    if invite_token:
        invite_payload = TeamInviteAcceptNew(
            token=invite_token,
            email=payload.email,
            user_name=payload.user_name,
            full_name=payload.full_name,
            password=payload.password,
        )
        invite = await team_invite_service.accept_invite_new(
            session=session,
            payload=invite_payload,
        )
        return {
            "message": "Signup successful. Added to team via invite.",
            "team_id": invite.team_id,
            "user_id": invite.accepted_user_id,
        }

    # Otherwise, create a regular user
    new_user = await user_service.create_user(session, data=payload)
    # Generate a new verification token and send it via email.
    raw_token = await email_verification_service.create(
        session,
        current_user_id=new_user.id,
    )

    # Send email asynchronously
    verification_link = f"{settings.frontend_url}/verify-email?token={raw_token}"

    background_tasks.add_task(
        send_verification_email,
        to_email=new_user.email,
        verification_link=verification_link,
    )

    return {
        "message": "Signup successful, check your email for verification.",
        "user_id": new_user.id,
    }


@router.post("/login", response_model=UserOut)
async def login(
    credentials: UserLogin,
    response: Response,
    session: DBSession,
    invite_token: Annotated[
        str | None, Query(description="Optional team invite token")
    ] = None,
):
    """
    Authenticate user and return access + refresh tokens.

    Sets HTTP-only refresh token cookie.
    Accepts optional invite_token from query to join a team automatically.
    """
    # Fetch user by email
    user = await user_service.get_user(session, credentials.email.lower())
    if not user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid credentials",
        )

    # Verify password
    if not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid credentials",
        )

    # Handle invite token from query
    if invite_token:
        try:
            await team_invite_service.accept_invite_existing(
                session=session,
                token=invite_token,
                user=user,
            )
        except HTTPException as e:
            # Optional: log the failure but do not block login
            print(f"Invite acceptance failed: {e.detail}")

    # Create access + refresh tokens
    access_token = create_access_token(
        data={"sub": str(user.id)}, expires_delta=timedelta(minutes=7)
    )
    refresh_token = create_refresh_token()
    refresh_token_hash = hash_refresh_token(refresh_token)

    # Save hashed refresh token in DB
    await user_service.set_user_refresh_token(
        session=session,
        user=user,
        refresh_token_hash=refresh_token_hash,
    )

    # Set refresh token cookie (HTTP-only)
    refresh_token_expire_seconds = 7 * 24 * 60 * 60  # 7 days
    response.set_cookie(
        key="refreshToken",
        value=refresh_token,
        httponly=True,
        max_age=refresh_token_expire_seconds,
        expires=refresh_token_expire_seconds,
        samesite="lax",
    )

    # Return structured user + access token
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.user_name,
        fullname=user.full_name,
        role=user.role,
        is_verified=user.is_verified,
        access_token=access_token,
    )


@router.post("/refresh")
async def refresh_token(
    response: Response,
    session: DBSession,
    refresh_token_cookie: Annotated[str | None, Cookie(alias="refreshToken")] = None,
):
    if not refresh_token_cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token",
        )

    # Hash incoming token
    token_hash = hash_refresh_token(refresh_token_cookie)

    # Look up user by hashed refresh token
    user = await user_service.get_user_by_refresh(session=session, token=token_hash)

    if not user or not user.refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Check expiry if you store expires_at in RefreshToken
    if user.refresh_token.expires_at and user.refresh_token.expires_at < datetime.now(
        UTC,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )

    # ✅ Rotate refresh token
    new_refresh_token = create_refresh_token()
    user.refresh_token.token = hash_refresh_token(new_refresh_token)
    user.refresh_token.expires_at = datetime.now(UTC) + timedelta(
        days=7,
    )

    # Commit new token
    await session.commit()

    # Create new access token
    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(minutes=7),
    )

    # Set new refresh token in cookie
    response.set_cookie(
        key="refreshToken",
        value=new_refresh_token,
        httponly=True,
        max_age=7 * 24 * 60 * 60,
        expires=7 * 24 * 60 * 60,
        samesite="lax",
    )

    return {"accessToken": access_token}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session: DBSession,
    current_user: CurrentUser,
):
    """Logout user by clearing refresh token cookie and DB entry."""
    # Clear refresh token in DB
    user = await user_service.get_user(session, current_user.email)
    if user and user.refresh_token:
        user.refresh_token.token = None
        await session.commit()

    # Clear refresh token cookie
    response.delete_cookie(key="refreshToken", samesite="lax")
