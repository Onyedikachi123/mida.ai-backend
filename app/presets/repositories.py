import uuid

from sqlalchemy import or_, select

from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor
from app.presets.models import Preset, PresetCategory


class PresetRepository(BaseRepository[Preset]):
    model = Preset

    async def list_presets(
        self,
        studio_id: uuid.UUID,
        *,
        category: PresetCategory | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> Page:
        stmt = select(Preset).where(Preset.studio_id == studio_id)
        if category is not None:
            stmt = stmt.where(Preset.category == category)

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Preset.created_at < cursor_value,
                    (Preset.created_at == cursor_value) & (Preset.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(Preset.created_at.desc(), Preset.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].created_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)
