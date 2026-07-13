from datetime import datetime

from pydantic import Field

from app.common.schema_utils import CamelModel, UUIDStr
from app.exports.models import ExportFormat, ExportStatus


class ExportJobOut(CamelModel):
    id: UUIDStr
    project_id: UUIDStr
    status: ExportStatus
    progress: int
    image_count: int
    format: ExportFormat
    created_at: datetime
    download_url: str | None = None


class CreateExportRequest(CamelModel):
    format: ExportFormat
    image_ids: list[str] = Field(default_factory=list)
