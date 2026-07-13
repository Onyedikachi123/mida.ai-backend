from datetime import datetime

from app.common.schema_utils import CamelModel, UUIDStr
from app.notifications.models import NotificationKind


class NotificationOut(CamelModel):
    id: UUIDStr
    kind: NotificationKind
    title: str
    body: str
    created_at: datetime
    read: bool
    archived: bool
