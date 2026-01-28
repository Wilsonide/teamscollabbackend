from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class TeamInviteCreate(BaseModel):
    invitee_email: EmailStr


class TeamInviteOut(BaseModel):
    id: UUID
    team_id: UUID
    invitee_email: EmailStr
    expires_at: datetime
    used: bool

    model_config = ConfigDict(from_attributes=True)


class TeamInviteAcceptExisting(BaseModel):
    token: str


class TeamInviteAcceptNew(BaseModel):
    token: str
    user_name: str
    email: EmailStr
    password: str
    full_name: str | None = None


class TeamInviteRevoke(BaseModel):
    invite_id: UUID
    team_id: UUID


class TeamInvitePreviewOut(BaseModel):
    team_id: UUID
    team_name: str
    invitee_email: str
    expires_at: datetime
    is_expired: bool
    is_used: bool
    requires_signup: bool
