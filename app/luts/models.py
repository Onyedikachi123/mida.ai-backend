import uuid
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class LutIntensity(StrEnum):
    SUBTLE = "subtle"
    MEDIUM = "medium"
    STRONG = "strong"


class LutItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "luts"
    __table_args__ = (Index("ix_luts_studio_id_created_at", "studio_id", "created_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    intensity: Mapped[LutIntensity] = mapped_column(SAEnum(LutIntensity, name="lut_intensity"), nullable=False)
    mood: Mapped[str] = mapped_column(String(255), nullable=False)
    cover_seed: Mapped[str] = mapped_column(String(64), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), default=".cube", nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
