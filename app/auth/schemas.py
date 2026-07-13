from datetime import datetime

from pydantic import EmailStr, Field

from app.common.schema_utils import CamelModel, UUIDStr


class RegisterRequest(CamelModel):
    full_name: str = Field(min_length=1, max_length=255)
    studio_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(CamelModel):
    email: EmailStr
    password: str
    remember: bool = True


class RefreshRequest(CamelModel):
    refresh_token: str


class OAuthLoginRequest(CamelModel):
    provider: str = ""
    full_name: str
    email: EmailStr
    studio_name: str | None = None


class PasswordResetRequestSchema(CamelModel):
    email: EmailStr


class PasswordResetConfirmSchema(CamelModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class EmailVerifyConfirmSchema(CamelModel):
    token: str


class UserOut(CamelModel):
    id: UUIDStr
    email: str
    full_name: str
    avatar_seed: str
    is_active: bool
    is_verified: bool
    created_at: datetime


class TokenResponse(CamelModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
    studio_id: str
    role: str


class SwitchStudioRequest(CamelModel):
    studio_id: str


class MyStudioOut(CamelModel):
    studio_id: UUIDStr
    studio_name: str
    role: str


class MeOut(UserOut):
    studio_id: UUIDStr
    role: str
