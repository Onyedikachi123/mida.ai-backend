import uuid
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.exceptions import InvalidTokenError, UserNotFoundError
from app.auth.models import User
from app.auth.repositories import UserRepository
from app.common.exceptions import ForbiddenError
from app.common.security import TokenType, decode_token
from app.infrastructure.database import get_db_session
from app.teams.roles import ROLE_RANK, Role

_bearer_scheme = HTTPBearer(auto_error=True)


@dataclass(frozen=True)
class AuthContext:
    user: User
    studio_id: uuid.UUID
    role: Role


async def get_current_auth_context(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> AuthContext:
    try:
        claims = decode_token(credentials.credentials)
    except ValueError as exc:
        raise InvalidTokenError() from exc

    if claims.get("type") != TokenType.ACCESS.value:
        raise InvalidTokenError()

    user = await UserRepository(session).get_by_id(uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        raise UserNotFoundError()

    studio_id = claims.get("studio_id")
    role = claims.get("role")
    if studio_id is None or role is None:
        raise InvalidTokenError("Token is missing tenant context")

    return AuthContext(user=user, studio_id=uuid.UUID(studio_id), role=Role(role))


async def get_current_user(context: AuthContext = Depends(get_current_auth_context)) -> User:
    return context.user


def require_role(minimum_role: Role):
    async def _dependency(context: AuthContext = Depends(get_current_auth_context)) -> AuthContext:
        if ROLE_RANK[context.role] < ROLE_RANK[minimum_role]:
            raise ForbiddenError(
                f"This action requires at least '{minimum_role.value}' role",
                code="INSUFFICIENT_PERMISSIONS",
            )
        return context

    return _dependency
