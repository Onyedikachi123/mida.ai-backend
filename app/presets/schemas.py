from datetime import datetime

from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.presets.models import PresetCategory


class PresetAdjustmentsSchema(CamelModel):
    exposure: float = 0
    contrast: float = 0
    highlights: float = 0
    shadows: float = 0
    whites: float = 0
    blacks: float = 0
    temperature: float = 0
    tint: float = 0
    vibrance: float = 0
    saturation: float = 0
    clarity: float = 0
    grain: float = 0


class PresetOut(CamelModel):
    id: UUIDStr
    name: str
    category: PresetCategory
    description: str
    cover_seed: str
    adjustments: PresetAdjustmentsSchema
    usage_count: int
    is_ai_generated: bool
    created_at: datetime


class CreatePresetRequest(CamelModel):
    name: str = Field(min_length=1, max_length=255)
    category: PresetCategory
    description: str = ""
    adjustments: PresetAdjustmentsSchema = Field(default_factory=PresetAdjustmentsSchema)


class UpdatePresetRequest(CamelModel):
    name: str | None = None
    category: PresetCategory | None = None
    description: str | None = None
    adjustments: PresetAdjustmentsSchema | None = None


class GeneratePresetRequest(CamelModel):
    name: str = Field(min_length=1, max_length=255)
    category: PresetCategory
    description: str = ""
