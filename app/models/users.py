import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from .email_verification import EmailVerification
    from .messages import Message
    from .refresh_token import RefreshToken
    from .team_invite import TeamInvite
    from .teams import TeamMember


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    user_name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, index=True)

    full_name: Mapped[str] = mapped_column(String(200))
    hashed_password: Mapped[str] = mapped_column(String(255))

    role: Mapped[str] = mapped_column(String(50), default="user")
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)

    # 🔐 AUTH RELATIONSHIPS
    email_verification: Mapped["EmailVerification"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    refresh_token: Mapped["RefreshToken"] = relationship(
        back_populates="user",
        uselist=False,  # 🔐 1-to-1
        cascade="all, delete-orphan",
    )
    # 👥 TEAM RELATIONSHIPS
    team_memberships: Mapped[list["TeamMember"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    sent_invites: Mapped[list["TeamInvite"]] = relationship(
        "TeamInvite",
        foreign_keys="TeamInvite.inviter_id",
        back_populates="inviter",
    )
    # 💬 CHAT
    messages: Mapped[list["Message"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
