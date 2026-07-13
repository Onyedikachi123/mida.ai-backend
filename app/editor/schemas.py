from datetime import datetime

from app.common.schema_utils import CamelModel, UUIDStr


class AdjustmentsOut(CamelModel):
    image_id: UUIDStr
    version: int
    exposure: float
    contrast: float
    highlights: float
    shadows: float
    whites: float
    blacks: float
    temperature: float
    tint: float
    vibrance: float
    saturation: float
    clarity: float
    grain: float
    sharpening: float
    noise_reduction: float
    updated_at: datetime


class UpdateAdjustmentsRequest(CamelModel):
    exposure: float | None = None
    contrast: float | None = None
    highlights: float | None = None
    shadows: float | None = None
    whites: float | None = None
    blacks: float | None = None
    temperature: float | None = None
    tint: float | None = None
    vibrance: float | None = None
    saturation: float | None = None
    clarity: float | None = None
    grain: float | None = None
    sharpening: float | None = None
    noise_reduction: float | None = None


class RetouchLayerOut(CamelModel):
    id: UUIDStr
    job_id: UUIDStr
    tool: str
    intensity: float
    applied: bool
    created_at: datetime
