from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import UUID, delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import DBSession
from app.models.email_verification import EmailVerification
from app.services.users import user_service
from security import (
    generate_verification_token,
    hash_verification_token,
    verification_token_expiry,
)


class EmailVerificationService:
    async def create(
        self,
        session: DBSession,
        current_user_id: UUID,
    ) -> str:
        """
        Create or replace an email verification token for the current user.

        Returns the raw token (for sending via email).
        Uses row-level locking to prevent race conditions.
        """
        current_user = await user_service.get_user_by_id(session, current_user_id)
        raw_token = generate_verification_token()
        token_hash = hash_verification_token(raw_token)
        expires_at = verification_token_expiry()

        # Lock existing verification row if exists
        if current_user.email_verification:
            stmt = (
                select(EmailVerification)
                .where(EmailVerification.user_id == current_user.id)
                .options(selectinload(EmailVerification.user))
                .with_for_update()
            )
            existing_verification = (await session.execute(stmt)).scalar_one_or_none()
            if existing_verification:
                existing_verification.token_hash = token_hash
                existing_verification.expires_at = expires_at
                existing_verification.used = False
        else:
            verification = EmailVerification(
                user_id=current_user.id,
                token_hash=token_hash,
                expires_at=expires_at,
            )
            session.add(verification)

        await session.commit()
        return raw_token

    async def get_by_token(
        self,
        session: AsyncSession,
        raw_token: str,
    ) -> EmailVerification:
        """
        Fetch a verification record by token.

        Raises HTTPException if invalid, expired, or already used.
        """
        token_hash = hash_verification_token(raw_token)

        stmt = (
            select(EmailVerification)
            .where(EmailVerification.token_hash == token_hash)
            .options(selectinload(EmailVerification.user))
        )

        result = await session.execute(stmt)
        verification = result.scalar_one_or_none()

        if (
            not verification
            or verification.used
            or verification.expires_at < datetime.now(UTC)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired token",
            )

        return verification

    async def verify(
        self,
        session: AsyncSession,
        raw_token: str,
    ) -> None:
        """
        Mark a verification token as used and set the user as verified.

        Uses row-level locking to prevent concurrent verification.
        """
        token_hash = hash_verification_token(raw_token)

        # Fetch verification record with row-level locking
        stmt = (
            select(EmailVerification)
            .where(EmailVerification.token_hash == token_hash)
            .options(selectinload(EmailVerification.user))
            .with_for_update()
        )
        result = await session.execute(stmt)
        verification = result.scalar_one_or_none()

        if (
            not verification
            or verification.used
            or verification.expires_at < datetime.now(UTC)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired token",
            )

        # Mark as used and set user verified
        verification.used = True
        verification.user.is_verified = True
        await session.commit()

    async def cleanup(self, session: AsyncSession) -> int:
        """
        Delete all expired or already-used verification records.

        Returns the number of rows deleted.
        """
        stmt = delete(EmailVerification).where(
            (EmailVerification.expires_at < datetime.now(UTC))
            | (EmailVerification.used.is_(True)),
        )
        result = await session.execute(stmt)
        await session.commit()
        return result.rowcount


# Singleton instance to use in routes/services
email_verification_service = EmailVerificationService()
