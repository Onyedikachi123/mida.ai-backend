import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(StrEnum):
    CULL = "cull"
    RETOUCH_SKIN = "retouch:skin-retouch"
    RETOUCH_TEETH = "retouch:teeth-whiten"
    RETOUCH_EYES = "retouch:eye-enhance"
    RETOUCH_HAIR = "retouch:hair-enhance"
    RETOUCH_OUTFIT = "retouch:outfit-smooth"
    RETOUCH_BACKGROUND = "retouch:background-clean"
    RETOUCH_GLOW = "retouch:glow"
    RETOUCH_SHARPEN = "retouch:sharpen"
    PRESET_GENERATE = "preset:generate"
    BATCH_APPLY = "batch:apply"


class AIJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (Index("ix_ai_jobs_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=True, index=True)
    image_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), nullable=True, index=True)

    type: Mapped[JobType] = mapped_column(SAEnum(JobType, name="ai_job_type"), nullable=False)
    status: Mapped[JobStatus] = mapped_column(SAEnum(JobStatus, name="ai_job_status"), default=JobStatus.QUEUED, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    input_image_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    worker_info: Mapped[str | None] = mapped_column(String(255), nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_completion_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
