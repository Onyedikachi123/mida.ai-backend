import uuid

from sqlalchemy import or_, select

from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor
from app.luts.models import LutItem


class LutRepository(BaseRepository[LutItem]):
    model = LutItem

    async def list_luts(self, studio_id: uuid.UUID, *, cursor: str | None = None, limit: int = 50) -> Page:
        stmt = select(LutItem).where(LutItem.studio_id == studio_id)

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    LutItem.created_at < cursor_value,
                    (LutItem.created_at == cursor_value) & (LutItem.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(LutItem.created_at.desc(), LutItem.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].created_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)
