import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class FileType(StrEnum):
    RAW = "RAW"
    JPEG = "JPEG"


class CullFlag(StrEnum):
    UNFLAGGED = "unflagged"
    PICK = "pick"
    REJECT = "reject"


class Image(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "images"
    __table_args__ = (Index("ix_images_project_id_taken_at", "project_id", "taken_at"),)

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=False, index=True)
    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)

    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exif: Mapped[dict] = mapped_column(JSON, nullable=False)

    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_key_original: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key_preview: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key_thumbnail: Mapped[str] = mapped_column(String(500), nullable=False)

    sharpness: Mapped[float] = mapped_column(Float, nullable=False)
    is_blurry: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    eyes_open: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    # "dup-<project uuid>-<image uuid>" = 4 + 36 + 1 + 36 = 77 chars; sized with headroom.
    duplicate_group_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    ai_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    cull_flag: Mapped[CullFlag] = mapped_column(
        SAEnum(CullFlag, name="cull_flag"), default=CullFlag.UNFLAGGED, nullable=False, index=True
    )
    edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Face(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "image_faces"

    image_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), nullable=False, index=True)
    person_label: Mapped[str] = mapped_column(String(64), nullable=False)
    eyes_open: Mapped[bool] = mapped_column(Boolean, nullable=False)
    smiling: Mapped[bool] = mapped_column(Boolean, nullable=False)
    box_x: Mapped[float] = mapped_column(Float, nullable=False)
    box_y: Mapped[float] = mapped_column(Float, nullable=False)
    box_w: Mapped[float] = mapped_column(Float, nullable=False)
    box_h: Mapped[float] = mapped_column(Float, nullable=False)


class ImportSessionStatus(StrEnum):
    OPEN = "open"
    FINALIZING = "finalizing"
    COMPLETED = "completed"
    FAILED = "failed"


class ImportFileStatus(StrEnum):
    UPLOADED = "uploaded"
    REGISTERED = "registered"
    DUPLICATE = "duplicate"
    FAILED = "failed"


class ImportSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_sessions"

    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("projects.id"), nullable=False)
    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False)
    status: Mapped[ImportSessionStatus] = mapped_column(
        SAEnum(ImportSessionStatus, name="import_session_status"), default=ImportSessionStatus.OPEN, nullable=False
    )


class ImportFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_files"

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("import_sessions.id"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ImportFileStatus] = mapped_column(
        SAEnum(ImportFileStatus, name="import_file_status"), default=ImportFileStatus.UPLOADED, nullable=False
    )
    image_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("images.id"), nullable=True)
