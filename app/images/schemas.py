from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.images.models import CullFlag, ImportFileStatus, ImportSessionStatus


class ExifOut(BaseModel):
    camera: str
    lens: str
    iso: int
    aperture: float
    shutterSpeed: str
    focalLength: int
    megapixels: float
    fileSize: int
    fileType: Literal["RAW", "JPEG"]


class FaceBox(BaseModel):
    x: float
    y: float
    w: float
    h: float


class FaceOut(CamelModel):
    id: UUIDStr
    person_label: str
    eyes_open: bool
    smiling: bool
    box: FaceBox


class ImageOut(CamelModel):
    id: UUIDStr
    project_id: UUIDStr
    seed: str
    width: int
    height: int
    taken_at: datetime
    exif: ExifOut
    ai_score: float | None = None
    sharpness: float
    is_blurry: bool
    is_duplicate: bool
    duplicate_group_id: str | None = None
    eyes_open: bool
    faces: list[FaceOut]
    cull_flag: CullFlag
    recommended: bool
    edited: bool
    favorite: bool
    confidence: float | None = None
    preview_url: str
    thumbnail_url: str


class ImportSessionOut(CamelModel):
    id: UUIDStr
    project_id: UUIDStr
    status: ImportSessionStatus
    file_count: int
    registered_count: int
    duplicate_count: int
    created_at: datetime


class ImportFileOut(CamelModel):
    id: UUIDStr
    filename: str
    size_bytes: int
    status: ImportFileStatus
    image_id: UUIDStr | None = None


class SetFlagRequest(CamelModel):
    flag: CullFlag


class BulkFlagAction(CamelModel):
    action: Literal["accept-recommended", "reject-flagged", "reset"] | None = None
    image_ids: list[str] = Field(default_factory=list)
    flag: CullFlag | None = None


class BulkFlagResult(CamelModel):
    affected: int
