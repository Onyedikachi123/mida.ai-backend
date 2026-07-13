from enum import StrEnum

from pydantic import Field

from app.common.schema_utils import CamelModel


class BatchTargetType(StrEnum):
    PRESET = "preset"
    LUT = "lut"
    ACTION = "action"


class BatchApplyRequest(CamelModel):
    project_id: str
    target_type: BatchTargetType
    target_id: str
    image_ids: list[str] = Field(default_factory=list)
