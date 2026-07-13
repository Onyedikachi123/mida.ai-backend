import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.common.model_mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.infrastructure.database import Base


class Studio(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "studios"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    plan: Mapped[str] = mapped_column(String(32), default="free", nullable=False)
    image_credits_remaining: Mapped[int] = mapped_column(default=0, nullable=False)
