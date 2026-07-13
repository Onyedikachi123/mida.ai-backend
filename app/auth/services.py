import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.exceptions import EmailAlreadyRegisteredError, InvalidCredentialsError, InvalidTokenError, NotAMemberError
from app.auth.models import EmailVerificationToken, PasswordResetToken, RefreshToken, User
from app.auth.repositories import (
    EmailVerificationTokenRepository,
    PasswordResetTokenRepository,
    RefreshTokenRepository,
    UserRepository,
)
from app.auth.schemas import LoginRequest, OAuthLoginRequest, RegisterRequest, TokenResponse, UserOut
from app.common.model_mixins import ensure_aware
from app.common.security import TokenType, create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.infrastructure.settings import get_settings
from app.studios.models import Studio
from app.studios.repositories import StudioRepository
from app.teams.models import StudioMember
from app.teams.repositories import StudioMemberRepository
from app.teams.roles import MemberStatus, Role

settings = get_settings()


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)
        self.password_resets = PasswordResetTokenRepository(session)
        self.email_verifications = EmailVerificationTokenRepository(session)
        self.studios = StudioRepository(session)
        self.members = StudioMemberRepository(session)

    async def register(self, payload: RegisterRequest) -> TokenResponse:
        existing = await self.users.get_by_email(payload.email)
        if existing is not None:
            raise EmailAlreadyRegisteredError()

        user = User(
            email=payload.email.lower(),
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name,
            avatar_seed=f"avatar-{uuid.uuid4().hex[:12]}",
            is_active=True,
            is_verified=False,
        )
        await self.users.add(user)

        studio = Studio(
            name=payload.studio_name,
            owner_user_id=user.id,
            plan="free",
            image_credits_remaining=settings.free_trial_image_credits,
        )
        await self.studios.add(studio)

        membership = StudioMember(
            studio_id=studio.id,
            user_id=user.id,
            role=Role.OWNER,
            status=MemberStatus.ACTIVE,
            last_active_at=datetime.now(timezone.utc),
        )
        await self.members.add(membership)

        await self._issue_email_verification_token(user.id)
        tokens = await self._issue_tokens(user, studio.id, Role.OWNER)
        await self.session.commit()
        return tokens

    async def login(self, payload: LoginRequest) -> TokenResponse:
        user = await self.users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.hashed_password):
            raise InvalidCredentialsError()
        if not user.is_active:
            raise InvalidCredentialsError()

        membership = await self.members.get_primary_membership_for_user(user.id)
        studio_id = membership.studio_id if membership else user.id
        role = membership.role if membership else Role.OWNER
        if membership:
            membership.last_active_at = datetime.now(timezone.utc)

        tokens = await self._issue_tokens(user, studio_id, role)
        await self.session.commit()
        return tokens

    async def oauth_login(self, payload: OAuthLoginRequest) -> TokenResponse:
        """Mock OAuth exchange: trusts the client-supplied profile (no real
        Google/Apple token verification), issues the same JWTs as password auth."""
        user = await self.users.get_by_email(payload.email)
        if user is None:
            register_payload = RegisterRequest(
                full_name=payload.full_name,
                studio_name=payload.studio_name or f"{payload.full_name}'s Studio",
                email=payload.email,
                password=secrets.token_urlsafe(24),
            )
            return await self.register(register_payload)

        membership = await self.members.get_primary_membership_for_user(user.id)
        studio_id = membership.studio_id if membership else user.id
        role = membership.role if membership else Role.OWNER
        tokens = await self._issue_tokens(user, studio_id, role)
        await self.session.commit()
        return tokens

    async def refresh(self, refresh_token: str) -> TokenResponse:
        try:
            claims = decode_token(refresh_token)
        except ValueError as exc:
            raise InvalidTokenError() from exc

        if claims.get("type") != TokenType.REFRESH.value:
            raise InvalidTokenError()

        stored = await self.refresh_tokens.get_by_jti(claims["jti"])
        if stored is None or stored.revoked_at is not None:
            raise InvalidTokenError("Refresh token has been revoked")
        if ensure_aware(stored.expires_at) < datetime.now(timezone.utc):
            raise InvalidTokenError("Refresh token has expired")

        user = await self.users.get_by_id(uuid.UUID(claims["sub"]))
        if user is None or not user.is_active:
            raise InvalidTokenError()

        stored.revoked_at = datetime.now(timezone.utc)

        membership = await self.members.get_primary_membership_for_user(user.id)
        studio_id = membership.studio_id if membership else user.id
        role = membership.role if membership else Role.OWNER

        tokens = await self._issue_tokens(user, studio_id, role)
        await self.session.commit()
        return tokens

    async def logout(self, refresh_token: str) -> None:
        try:
            claims = decode_token(refresh_token)
        except ValueError:
            return
        stored = await self.refresh_tokens.get_by_jti(claims.get("jti", ""))
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()

    async def request_password_reset(self, email: str) -> str | None:
        user = await self.users.get_by_email(email)
        if user is None:
            return None
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        record = PasswordResetToken(
            user_id=user.id, token=token, created_at=now, expires_at=now + timedelta(hours=2)
        )
        await self.password_resets.add(record)
        await self.session.commit()
        return token

    async def confirm_password_reset(self, token: str, new_password: str) -> None:
        record = await self.password_resets.get_by_token(token)
        if record is None or record.used_at is not None or ensure_aware(record.expires_at) < datetime.now(timezone.utc):
            raise InvalidTokenError("Invalid or expired password reset token")
        user = await self.users.get_by_id(record.user_id)
        if user is None:
            raise InvalidTokenError()
        user.hashed_password = hash_password(new_password)
        record.used_at = datetime.now(timezone.utc)
        await self.session.commit()

    async def confirm_email_verification(self, token: str) -> None:
        record = await self.email_verifications.get_by_token(token)
        if record is None or record.used_at is not None or ensure_aware(record.expires_at) < datetime.now(timezone.utc):
            raise InvalidTokenError("Invalid or expired verification token")
        user = await self.users.get_by_id(record.user_id)
        if user is None:
            raise InvalidTokenError()
        user.is_verified = True
        record.used_at = datetime.now(timezone.utc)
        await self.session.commit()

    async def list_my_studios(self, user_id: uuid.UUID) -> list[tuple[StudioMember, Studio]]:
        memberships = await self.members.list_active_memberships_for_user(user_id)
        results: list[tuple[StudioMember, Studio]] = []
        for membership in memberships:
            studio = await self.studios.get_by_id(membership.studio_id)
            if studio is not None:
                results.append((membership, studio))
        return results

    async def switch_studio(self, user: User, target_studio_id: uuid.UUID) -> TokenResponse:
        """Re-issues tokens scoped to a different studio the user is an
        active member of — the only way an invited editor/viewer can ever
        actually act within the studio that invited them, since register()
        always creates a brand-new studio and login()/refresh() otherwise
        always fall back to the user's earliest ('primary') membership."""
        membership = await self.members.get_membership(target_studio_id, user.id)
        if membership is None or membership.status != MemberStatus.ACTIVE:
            raise NotAMemberError()
        membership.last_active_at = datetime.now(timezone.utc)
        tokens = await self._issue_tokens(user, target_studio_id, membership.role)
        await self.session.commit()
        return tokens

    async def _issue_email_verification_token(self, user_id: uuid.UUID) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        record = EmailVerificationToken(
            user_id=user_id, token=token, created_at=now, expires_at=now + timedelta(days=3)
        )
        await self.email_verifications.add(record)
        return token

    async def _issue_tokens(self, user: User, studio_id: uuid.UUID, role: Role) -> TokenResponse:
        access_token = create_access_token(str(user.id), studio_id=str(studio_id), role=role.value)
        refresh_token, jti = create_refresh_token(str(user.id))
        now = datetime.now(timezone.utc)
        record = RefreshToken(
            user_id=user.id,
            jti=jti,
            created_at=now,
            expires_at=now + timedelta(days=settings.jwt_refresh_token_expire_days),
        )
        await self.refresh_tokens.add(record)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=UserOut.model_validate(user),
            studio_id=str(studio_id),
            role=role.value,
        )
