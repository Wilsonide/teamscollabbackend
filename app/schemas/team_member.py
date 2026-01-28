from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TeamMemberAdd(BaseModel):
    user_id: UUID
    role: str = Field(default="member", pattern="^(admin|member)$")


class TeamMemberRoleUpdate(BaseModel):
    role: str = Field(pattern="^(admin|member)$")


class TeamMemberOut(BaseModel):
    id: UUID
    user_id: UUID
    team_id: UUID
    role: str
    joined_at: datetime

    model_config = ConfigDict(from_attributes=True)
