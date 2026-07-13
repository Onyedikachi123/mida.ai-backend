import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Append-only accountability trail — no updated_at/soft-delete, mirroring
    RetouchLayer's minimal shape for immutable event rows."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    log_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
