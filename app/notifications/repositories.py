import uuid

from sqlalchemy import or_, select, update

from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor
from app.notifications.models import AppNotification


class NotificationRepository(BaseRepository[AppNotification]):
    model = AppNotification

    async def list_notifications(
        self,
        studio_id: uuid.UUID,
        *,
        unread_only: bool = False,
        include_archived: bool = False,
        cursor: str | None = None,
        limit: int = 50,
    ) -> Page:
        stmt = select(AppNotification).where(AppNotification.studio_id == studio_id)
        if not include_archived:
            stmt = stmt.where(AppNotification.archived.is_(False))
        if unread_only:
            stmt = stmt.where(AppNotification.read.is_(False))

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    AppNotification.created_at < cursor_value,
                    (AppNotification.created_at == cursor_value) & (AppNotification.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(AppNotification.created_at.desc(), AppNotification.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].created_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)

    async def mark_all_read(self, studio_id: uuid.UUID) -> None:
        await self.session.execute(
            update(AppNotification)
            .where(AppNotification.studio_id == studio_id, AppNotification.read.is_(False))
            .values(read=True)
        )
