import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime, Uuid

from app.common.model_mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class ProjectType(StrEnum):
    WEDDING = "wedding"
    PORTRAIT = "portrait"
    FASHION = "fashion"
    EVENT = "event"
    CONTENT = "content"


class ProjectStatus(StrEnum):
    IMPORTING = "importing"
    CULLING = "culling"
    EDITING = "editing"
    DELIVERED = "delivered"


class Project(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_studio_id_updated_at", "studio_id", "updated_at"),)

    studio_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("studios.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    client: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[ProjectType] = mapped_column(SAEnum(ProjectType, name="project_type"), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    shoot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        SAEnum(ProjectStatus, name="project_status"), default=ProjectStatus.IMPORTING, nullable=False, index=True
    )
    image_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pick_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cover_image_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    preset_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    studio_member_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
