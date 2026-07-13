import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context
from app.auth.schemas import (
    EmailVerifyConfirmSchema,
    LoginRequest,
    MeOut,
    MyStudioOut,
    OAuthLoginRequest,
    PasswordResetConfirmSchema,
    PasswordResetRequestSchema,
    RefreshRequest,
    RegisterRequest,
    SwitchStudioRequest,
    TokenResponse,
    UserOut,
)
from app.auth.services import AuthService
from app.common.envelope import SuccessEnvelope, success
from app.infrastructure.database import get_db_session

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope[TokenResponse],
    summary="Register a new account and studio",
)
async def register(payload: RegisterRequest, session: AsyncSession = Depends(get_db_session)):
    tokens = await AuthService(session).register(payload)
    return success(tokens.dump(), message="Account created — your free trial is active")


@router.post("/login", response_model=SuccessEnvelope[TokenResponse], summary="Log in with email and password")
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db_session)):
    tokens = await AuthService(session).login(payload)
    return success(tokens.dump(), message="Welcome back")


@router.post(
    "/oauth/{provider}", response_model=SuccessEnvelope[TokenResponse], summary="Mock OAuth sign-in (Google/Apple)"
)
async def oauth_login(
    provider: str, payload: OAuthLoginRequest, session: AsyncSession = Depends(get_db_session)
):
    payload = payload.model_copy(update={"provider": provider})
    tokens = await AuthService(session).oauth_login(payload)
    return success(tokens.dump(), message="Signed in")


@router.post("/refresh", response_model=SuccessEnvelope[TokenResponse], summary="Exchange a refresh token for a new token pair")
async def refresh(payload: RefreshRequest, session: AsyncSession = Depends(get_db_session)):
    tokens = await AuthService(session).refresh(payload.refresh_token)
    return success(tokens.dump(), message="Token refreshed")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke a refresh token")
async def logout(payload: RefreshRequest, session: AsyncSession = Depends(get_db_session)):
    await AuthService(session).logout(payload.refresh_token)


@router.get("/me", response_model=SuccessEnvelope[MeOut], summary="Get the current authenticated user")
async def me(context: AuthContext = Depends(get_current_auth_context)):
    user_fields = UserOut.model_validate(context.user).model_dump()
    data = MeOut(**user_fields, studio_id=str(context.studio_id), role=context.role.value)
    return success(data.dump())


@router.post("/password-reset/request", response_model=SuccessEnvelope[None], summary="Request a password reset email")
async def request_password_reset(
    payload: PasswordResetRequestSchema, session: AsyncSession = Depends(get_db_session)
):
    await AuthService(session).request_password_reset(payload.email)
    return success(None, message="If that email exists, a reset link has been sent")


@router.post("/password-reset/confirm", response_model=SuccessEnvelope[None], summary="Confirm a password reset with its token")
async def confirm_password_reset(
    payload: PasswordResetConfirmSchema, session: AsyncSession = Depends(get_db_session)
):
    await AuthService(session).confirm_password_reset(payload.token, payload.new_password)
    return success(None, message="Password updated")


@router.post("/verify-email/confirm", response_model=SuccessEnvelope[None], summary="Confirm an email verification token")
async def confirm_email_verification(
    payload: EmailVerifyConfirmSchema, session: AsyncSession = Depends(get_db_session)
):
    await AuthService(session).confirm_email_verification(payload.token)
    return success(None, message="Email verified")


@router.get("/studios", response_model=SuccessEnvelope[list[MyStudioOut]], summary="List studios the current user belongs to")
async def list_my_studios(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    memberships = await AuthService(session).list_my_studios(context.user.id)
    return success(
        [
            MyStudioOut(studio_id=str(membership.studio_id), studio_name=studio.name, role=membership.role.value).dump()
            for membership, studio in memberships
        ]
    )


@router.post(
    "/switch-studio",
    response_model=SuccessEnvelope[TokenResponse],
    summary="Re-issue tokens scoped to a different studio you're an active member of",
)
async def switch_studio(
    payload: SwitchStudioRequest,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    tokens = await AuthService(session).switch_studio(context.user, uuid.UUID(payload.studio_id))
    return success(tokens.dump(), message="Switched studio")
