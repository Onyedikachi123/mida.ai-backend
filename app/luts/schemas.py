from typing import Literal

from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.luts.models import LutIntensity


class LutOut(CamelModel):
    id: UUIDStr
    name: str
    intensity: LutIntensity
    mood: str
    cover_seed: str
    file_format: Literal[".cube"]
    usage_count: int


class CreateLutRequest(CamelModel):
    name: str = Field(min_length=1, max_length=255)
    intensity: LutIntensity
    mood: str = Field(min_length=1, max_length=255)


class UpdateLutRequest(CamelModel):
    name: str | None = None
    intensity: LutIntensity | None = None
    mood: str | None = None
