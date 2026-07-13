import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware(value: datetime) -> datetime:
    """SQLite (used in the test suite) doesn't persist tzinfo on
    DateTime(timezone=True) columns, so values read back can come back naive
    even though Postgres (production) round-trips them correctly. Treat a
    naive value as UTC so expiry comparisons work on either backend."""
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    # Indexed: every cursor-paginated list repository across the app sorts
    # on created_at (keyset pagination), so this single flag fixes the
    # unindexed-sort-column gap for every table that uses this mixin at once.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class SoftDeleteMixin:
    # Indexed: every "active rows" query filters on deleted_at IS NULL.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None, nullable=True, index=True)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
