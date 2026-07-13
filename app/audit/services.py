import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditLog
from app.audit.repositories import AuditLogRepository
from app.audit.schemas import AuditLogOut
from app.auth.repositories import UserRepository
from app.common.pagination import Page


class AuditService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.logs = AuditLogRepository(session)
        self.users = UserRepository(session)

    async def log(
        self,
        studio_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLog:
        """Fire-and-forget accountability entry — commits its own row so
        callers can drop it in after their own domain mutation without
        restructuring their existing commit flow."""
        entry = AuditLog(
            studio_id=studio_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            log_metadata=metadata,
        )
        await self.logs.add(entry)
        await self.session.commit()
        return entry

    async def list_logs(
        self,
        studio_id: uuid.UUID,
        *,
        entity_type: str | None,
        action: str | None,
        cursor: str | None,
        limit: int,
    ) -> Page:
        return await self.logs.list_logs(studio_id, entity_type=entity_type, action=action, cursor=cursor, limit=limit)

    async def to_out(self, entry: AuditLog) -> AuditLogOut:
        actor_name = None
        if entry.actor_user_id is not None:
            user = await self.users.get_by_id(entry.actor_user_id)
            actor_name = user.full_name if user else None
        return AuditLogOut(
            id=str(entry.id),
            actor_user_id=str(entry.actor_user_id) if entry.actor_user_id else None,
            actor_name=actor_name,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_id=str(entry.entity_id) if entry.entity_id else None,
            metadata=entry.log_metadata,
            created_at=entry.created_at,
        )
