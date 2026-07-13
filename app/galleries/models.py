import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class GalleryStatus(StrEnum):
    DRAFT = "draft"
    SHARED = "shared"
    VIEWED = "viewed"
    FINALIZED = "finalized"


class Gallery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "galleries"
    __table_args__ = (Index("ix_galleries_project_id_created_at", "project_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=False, index=True)
    token: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    cover_image_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    status: Mapped[GalleryStatus] = mapped_column(SAEnum(GalleryStatus, name="gallery_status"), default=GalleryStatus.DRAFT, nullable=False)

    image_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    favorite_image_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    download_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
