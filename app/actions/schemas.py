from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr


class PhotoshopActionOut(CamelModel):
    id: UUIDStr
    name: str
    category: str
    steps: int
    compatible_versions: str
    run_count: int


class CreatePhotoshopActionRequest(CamelModel):
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=64)
    steps: int = Field(ge=1, le=200)
    compatible_versions: str = "Photoshop 2023–2026"


class UpdatePhotoshopActionRequest(CamelModel):
    name: str | None = None
    category: str | None = None
    steps: int | None = None
    compatible_versions: str | None = None
