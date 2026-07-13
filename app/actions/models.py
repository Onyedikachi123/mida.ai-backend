import uuid

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class PhotoshopAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "photoshop_actions"
    __table_args__ = (Index("ix_photoshop_actions_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    steps: Mapped[int] = mapped_column(Integer, nullable=False)
    compatible_versions: Mapped[str] = mapped_column(String(64), default="Photoshop 2023–2026", nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    run_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
