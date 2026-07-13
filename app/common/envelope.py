from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from app.common.schema_utils import CamelModel

T = TypeVar("T")


class PaginationMeta(CamelModel):
    cursor: str | None = None
    next_cursor: str | None = None
    has_more: bool = False
    limit: int
    total: int | None = None


class SuccessEnvelope(BaseModel, Generic[T]):
    success: bool = True
    message: str = "OK"
    data: T
    meta: dict[str, Any] | None = None
    pagination: PaginationMeta | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorEnvelope(BaseModel):
    success: bool = False
    error: ErrorDetail


def success(
    data: Any,
    message: str = "OK",
    meta: dict[str, Any] | None = None,
    pagination: PaginationMeta | None = None,
) -> dict[str, Any]:
    envelope: dict[str, Any] = {"success": True, "message": message, "data": data}
    if meta is not None:
        envelope["meta"] = meta
    if pagination is not None:
        envelope["pagination"] = pagination.model_dump(by_alias=True)
    return envelope
