import uuid
from enum import StrEnum

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base

PRESET_ADJUSTMENT_DEFAULTS: dict[str, float] = {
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
}


class PresetCategory(StrEnum):
    SIGNATURE = "signature"
    WEDDING = "wedding"
    PORTRAIT = "portrait"
    EDITORIAL = "editorial"
    FILM = "film"


class Preset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "presets"
    __table_args__ = (Index("ix_presets_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[PresetCategory] = mapped_column(
        SAEnum(PresetCategory, name="preset_category"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    cover_seed: Mapped[str] = mapped_column(String(64), nullable=False)
    adjustments: Mapped[dict] = mapped_column(JSON, default=lambda: dict(PRESET_ADJUSTMENT_DEFAULTS), nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
