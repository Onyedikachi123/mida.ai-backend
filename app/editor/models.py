import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base

ADJUSTMENT_DEFAULTS: dict[str, float] = {
    "exposure": 0,
    "contrast": 0,
    "highlights": 0,
    "shadows": 0,
    "whites": 0,
    "blacks": 0,
    "temperature": 0,
    "tint": 0,
    "vibrance": 0,
    "saturation": 0,
    "clarity": 0,
    "grain": 0,
    "sharpening": 25,
    "noiseReduction": 10,
}


class ImageAdjustments(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "image_adjustments"

    image_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), unique=True, nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    values: Mapped[dict] = mapped_column(JSON, default=lambda: dict(ADJUSTMENT_DEFAULTS), nullable=False)


class ImageAdjustmentHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "image_adjustment_history"

    image_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    values: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RetouchLayer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "retouch_layers"

    image_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), nullable=False, index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("ai_jobs.id"), nullable=False)
    tool: Mapped[str] = mapped_column(String(64), nullable=False)
    intensity: Mapped[float] = mapped_column(Float, nullable=False)
    applied: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
