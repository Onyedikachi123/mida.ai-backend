from datetime import datetime
from typing import Literal

from app.common.schema_utils import CamelModel, UUIDStr


class AiActivityEntryOut(CamelModel):
    id: UUIDStr
    action: str
    project_id: UUIDStr | None = None
    image_count: int
    duration_ms: int
    status: Literal["completed", "processing", "failed"]
    created_at: datetime


class DailyCountOut(CamelModel):
    date: str
    count: int


class AnalyticsOverviewOut(CamelModel):
    total_projects: int
    total_images: int
    total_picks: int
    total_members: int
    jobs_completed_last_30_days: int
    jobs_failed_last_30_days: int
    daily_job_counts: list[DailyCountOut]
