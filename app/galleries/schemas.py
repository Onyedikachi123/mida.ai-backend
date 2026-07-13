from datetime import datetime

from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.galleries.models import GalleryStatus


class GalleryOut(CamelModel):
    id: UUIDStr
    token: str
    project_id: UUIDStr
    title: str
    client_name: str
    cover_image_id: UUIDStr | None = None
    status: GalleryStatus
    image_ids: list[str]
    favorite_image_ids: list[str]
    view_count: int
    created_at: datetime
    expires_at: datetime
    download_enabled: bool


class CreateGalleryRequest(CamelModel):
    title: str = Field(min_length=1, max_length=255)
    image_ids: list[str] = Field(default_factory=list)
    expires_in_days: int = Field(default=60, ge=1, le=365)
    download_enabled: bool = True


class UpdateGalleryRequest(CamelModel):
    title: str | None = None
    status: GalleryStatus | None = None
    download_enabled: bool | None = None


class ToggleFavoriteRequest(CamelModel):
    image_id: str


class PublicImageOut(CamelModel):
    id: UUIDStr
    preview_url: str
    thumbnail_url: str
    favorite: bool


class PublicGalleryOut(CamelModel):
    id: UUIDStr
    token: str
    title: str
    client_name: str
    status: GalleryStatus
    cover_image_id: UUIDStr | None = None
    favorite_image_ids: list[str]
    view_count: int
    expires_at: datetime
    download_enabled: bool
    images: list[PublicImageOut]


class ViewCountOut(CamelModel):
    view_count: int
