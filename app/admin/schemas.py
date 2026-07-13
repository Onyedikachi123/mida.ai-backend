from app.common.schema_utils import CamelModel


class AdminOverviewOut(CamelModel):
    studio_name: str
    plan: str
    image_credits_remaining: int
    member_count: int
    project_count: int
    image_count: int
    storage_used_bytes: int
    storage_object_count: int


class WorkerStatusOut(CamelModel):
    worker_name: str
    active_task_count: int
    status: str


class QueueStatusOut(CamelModel):
    workers: list[WorkerStatusOut]
    total_active_tasks: int
