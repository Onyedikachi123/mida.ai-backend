import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import Page
from app.notifications.exceptions import NotificationNotFoundError
from app.notifications.models import AppNotification, NotificationKind
from app.notifications.repositories import NotificationRepository


class NotificationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.notifications = NotificationRepository(session)

    async def list_notifications(
        self, studio_id: uuid.UUID, *, unread_only: bool, include_archived: bool, cursor: str | None, limit: int
    ) -> Page:
        return await self.notifications.list_notifications(
            studio_id, unread_only=unread_only, include_archived=include_archived, cursor=cursor, limit=limit
        )

    async def _get_owned(self, studio_id: uuid.UUID, notification_id: uuid.UUID) -> AppNotification:
        notification = await self.notifications.get_by_id(notification_id)
        if notification is None or notification.studio_id != studio_id:
            raise NotificationNotFoundError()
        return notification

    async def mark_read(self, studio_id: uuid.UUID, notification_id: uuid.UUID) -> AppNotification:
        notification = await self._get_owned(studio_id, notification_id)
        notification.read = True
        await self.session.commit()
        return notification

    async def mark_all_read(self, studio_id: uuid.UUID) -> None:
        await self.notifications.mark_all_read(studio_id)
        await self.session.commit()

    async def archive(self, studio_id: uuid.UUID, notification_id: uuid.UUID) -> AppNotification:
        notification = await self._get_owned(studio_id, notification_id)
        notification.archived = True
        await self.session.commit()
        return notification

    async def notify(self, studio_id: uuid.UUID, kind: NotificationKind, title: str, body: str) -> AppNotification:
        """Async entry point for domain services running inside a normal
        request's session. Celery tasks (sync, separate DB session) should
        use `create_notification_sync` instead."""
        notification = AppNotification(studio_id=studio_id, kind=kind, title=title, body=body)
        await self.notifications.add(notification)
        await self.session.commit()
        return notification
