import uuid

from sqlalchemy.orm import Session

from app.notifications.models import AppNotification, NotificationKind


def create_notification_sync(session: Session, studio_id: uuid.UUID, kind: NotificationKind, title: str, body: str) -> None:
    """Plain-sync counterpart to NotificationService.notify, for use inside
    Celery tasks that already hold a sync_database session — mirrors why
    ai/tasks.py and exports/tasks.py can't use the async service directly."""
    session.add(AppNotification(studio_id=studio_id, kind=kind, title=title, body=body))
    session.commit()
