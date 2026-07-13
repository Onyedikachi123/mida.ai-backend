from datetime import datetime

from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.projects.models import ProjectStatus, ProjectType


class ProjectOut(CamelModel):
    id: UUIDStr
    name: str
    client: str
    type: ProjectType
    location: str
    shoot_date: datetime
    status: ProjectStatus
    image_count: int
    pick_count: int
    cover_image_id: UUIDStr | None = None
    preset_id: UUIDStr | None = None
    studio_members: list[str]
    updated_at: datetime


class CreateProjectRequest(CamelModel):
    name: str = Field(min_length=1, max_length=255)
    client: str = Field(min_length=1, max_length=255)
    type: ProjectType
    location: str = Field(min_length=1, max_length=255)
    shoot_date: datetime
    studio_member_ids: list[str] = Field(default_factory=list)


class UpdateProjectRequest(CamelModel):
    name: str | None = None
    client: str | None = None
    type: ProjectType | None = None
    location: str | None = None
    shoot_date: datetime | None = None
    status: ProjectStatus | None = None
    preset_id: str | None = None
    cover_image_id: str | None = None
    studio_member_ids: list[str] | None = None
