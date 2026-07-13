import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.services import AuditService
from app.common.pagination import Page
from app.luts.exceptions import LutNotFoundError
from app.luts.models import LutItem
from app.luts.repositories import LutRepository
from app.luts.schemas import CreateLutRequest, UpdateLutRequest


class LutService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.luts = LutRepository(session)

    async def list_luts(self, studio_id: uuid.UUID, *, cursor: str | None, limit: int) -> Page:
        return await self.luts.list_luts(studio_id, cursor=cursor, limit=limit)

    async def get_lut(self, studio_id: uuid.UUID, lut_id: uuid.UUID) -> LutItem:
        lut = await self.luts.get_by_id(lut_id)
        if lut is None or lut.studio_id != studio_id:
            raise LutNotFoundError()
        return lut

    async def create_lut(self, studio_id: uuid.UUID, payload: CreateLutRequest, actor_user_id: uuid.UUID | None = None) -> LutItem:
        lut = LutItem(
            studio_id=studio_id,
            name=payload.name,
            intensity=payload.intensity,
            mood=payload.mood,
            cover_seed=f"lut-cover-{uuid.uuid4().hex[:12]}",
            file_format=".cube",
            usage_count=0,
        )
        await self.luts.add(lut)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "lut.created", "lut", lut.id)
        return lut

    async def update_lut(
        self, studio_id: uuid.UUID, lut_id: uuid.UUID, payload: UpdateLutRequest, actor_user_id: uuid.UUID | None = None
    ) -> LutItem:
        lut = await self.get_lut(studio_id, lut_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(lut, field, value)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "lut.updated", "lut", lut.id)
        return lut

    async def delete_lut(self, studio_id: uuid.UUID, lut_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        lut = await self.get_lut(studio_id, lut_id)
        await self.luts.delete(lut)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "lut.deleted", "lut", lut_id)

    async def increment_usage(self, lut_id: uuid.UUID) -> None:
        lut = await self.luts.get_by_id(lut_id)
        if lut is not None:
            lut.usage_count += 1
            await self.session.commit()
