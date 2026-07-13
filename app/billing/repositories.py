import uuid

from sqlalchemy import or_, select

from app.billing.models import Invoice
from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor


class InvoiceRepository(BaseRepository[Invoice]):
    model = Invoice

    async def list_invoices(self, studio_id: uuid.UUID, *, cursor: str | None = None, limit: int = 50) -> Page:
        stmt = select(Invoice).where(Invoice.studio_id == studio_id)

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Invoice.created_at < cursor_value,
                    (Invoice.created_at == cursor_value) & (Invoice.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(Invoice.created_at.desc(), Invoice.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].created_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)
