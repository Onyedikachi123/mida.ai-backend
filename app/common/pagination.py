import base64
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import Query
from pydantic import BaseModel


class CursorParams(BaseModel):
    cursor: str | None = None
    limit: int = 50


def pagination_params(cursor: str | None = Query(None), limit: int = Query(50, ge=1, le=200)) -> CursorParams:
    return CursorParams(cursor=cursor, limit=limit)


def encode_cursor(sort_value: Any, entity_id: str) -> str:
    if isinstance(sort_value, datetime):
        sort_value = sort_value.isoformat()
    payload = json.dumps({"v": sort_value, "id": entity_id})
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("utf-8")


def decode_cursor(cursor: str) -> tuple[Any, str]:
    raw = base64.urlsafe_b64decode(cursor.encode("utf-8")).decode("utf-8")
    payload = json.loads(raw)
    value = payload["v"]
    if isinstance(value, str):
        # All current cursors are keyed on a DateTime column; parse back to a
        # real datetime so the repository compares datetime-to-datetime, not
        # a string against the column (which silently mis-sorts on sqlite and
        # is fragile even on backends lenient enough to coerce it).
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            pass
    return value, payload["id"]


@dataclass
class Page:
    items: list[Any]
    has_more: bool
    next_cursor: str | None
    total: int | None = None
