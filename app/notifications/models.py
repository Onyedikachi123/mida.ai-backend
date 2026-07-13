import uuid
from enum import StrEnum

from sqlalchemy import Boolean, ForeignKey, Index, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class NotificationKind(StrEnum):
    AI_COMPLETE = "ai-complete"
    GALLERY_VIEWED = "gallery-viewed"
    EXPORT_COMPLETE = "export-complete"
    TEAM_INVITE = "team-invite"
    BILLING = "billing"


class AppNotification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    kind: Mapped[NotificationKind] = mapped_column(SAEnum(NotificationKind, name="notification_kind"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(String(1000), nullable=False)
    read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
