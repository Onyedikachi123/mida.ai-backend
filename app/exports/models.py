import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class ExportFormat(StrEnum):
    JPEG = "JPEG"
    TIFF = "TIFF"
    PNG = "PNG"


class ExportStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ExportJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "export_jobs"
    __table_args__ = (Index("ix_export_jobs_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=False, index=True)

    status: Mapped[ExportStatus] = mapped_column(SAEnum(ExportStatus, name="export_status"), default=ExportStatus.QUEUED, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_count: Mapped[int] = mapped_column(Integer, nullable=False)
    format: Mapped[ExportFormat] = mapped_column(SAEnum(ExportFormat, name="export_format"), nullable=False)

    image_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
