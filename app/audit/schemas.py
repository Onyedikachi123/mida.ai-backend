from datetime import datetime
from typing import Any

from app.common.schema_utils import CamelModel, UUIDStr


class AuditLogOut(CamelModel):
    id: UUIDStr
    actor_user_id: UUIDStr | None = None
    actor_name: str | None = None
    action: str
    entity_type: str
    entity_id: UUIDStr | None = None
    metadata: dict[str, Any] | None = None
    created_at: datetime
