from datetime import datetime
from typing import Any

from pydantic import Field

from app.ai.models import JobStatus, JobType
from app.common.schema_utils import CamelModel, UUIDStr


class AIJobOut(CamelModel):
    id: UUIDStr
    type: JobType
    status: JobStatus
    progress: int
    project_id: UUIDStr | None = None
    image_id: UUIDStr | None = None
    result: dict[str, Any] | None = None
    error_message: str | None = None
    retry_count: int
    worker_info: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    estimated_completion_at: datetime | None = None
    created_at: datetime


class CullRequest(CamelModel):
    project_id: str
    image_ids: list[str] = Field(default_factory=list)


class JobAccepted(CamelModel):
    job_id: UUIDStr
    status: JobStatus
