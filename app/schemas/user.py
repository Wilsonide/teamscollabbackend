from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str | None = None
    full_name: str | None = None
    user_name: str | None = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str | None = None
    user_name: str | None = None
    access_token: str
    role: str
    is_verified: bool

    model_config = ConfigDict(from_attributes=True)
