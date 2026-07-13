import asyncio
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.schemas import AdminOverviewOut, QueueStatusOut, WorkerStatusOut
from app.images.models import Image
from app.infrastructure.celery_app import celery_app
from app.infrastructure.minio_client import ensure_bucket, get_s3_client
from app.infrastructure.settings import get_settings
from app.projects.models import Project
from app.studios.exceptions import StudioNotFoundError
from app.studios.repositories import StudioRepository
from app.teams.models import StudioMember


def _storage_usage_sync(prefix: str) -> tuple[int, int]:
    settings = get_settings()
    ensure_bucket()
    client = get_s3_client()

    total_bytes = 0
    total_objects = 0
    continuation_token: str | None = None
    while True:
        kwargs = {"Bucket": settings.minio_bucket, "Prefix": prefix}
        if continuation_token:
            kwargs["ContinuationToken"] = continuation_token
        response = client.list_objects_v2(**kwargs)
        for obj in response.get("Contents", []):
            total_bytes += obj["Size"]
            total_objects += 1
        if not response.get("IsTruncated"):
            break
        continuation_token = response.get("NextContinuationToken")

    return total_bytes, total_objects


def _queue_status_sync() -> QueueStatusOut:
    try:
        inspector = celery_app.control.inspect(timeout=2)
        active = inspector.active() or {}
    except Exception:  # pragma: no cover - broker unreachable (e.g. local test run with no RabbitMQ)
        active = {}

    workers = [
        WorkerStatusOut(worker_name=name, active_task_count=len(tasks), status="online") for name, tasks in active.items()
    ]
    return QueueStatusOut(workers=workers, total_active_tasks=sum(w.active_task_count for w in workers))


class AdminService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.studios = StudioRepository(session)

    async def get_overview(self, studio_id: uuid.UUID) -> AdminOverviewOut:
        studio = await self.studios.get_by_id(studio_id)
        if studio is None:
            raise StudioNotFoundError()

        member_count = (
            await self.session.execute(select(func.count(StudioMember.id)).where(StudioMember.studio_id == studio_id))
        ).scalar_one()
        project_count = (
            await self.session.execute(
                select(func.count(Project.id)).where(Project.studio_id == studio_id, Project.deleted_at.is_(None))
            )
        ).scalar_one()
        image_count = (
            await self.session.execute(select(func.count(Image.id)).where(Image.studio_id == studio_id))
        ).scalar_one()

        storage_used_bytes, storage_object_count = await asyncio.to_thread(_storage_usage_sync, f"{studio_id}/")

        return AdminOverviewOut(
            studio_name=studio.name,
            plan=studio.plan,
            image_credits_remaining=studio.image_credits_remaining,
            member_count=member_count,
            project_count=project_count,
            image_count=image_count,
            storage_used_bytes=storage_used_bytes,
            storage_object_count=storage_object_count,
        )

    @staticmethod
    async def get_queue_status() -> QueueStatusOut:
        return await asyncio.to_thread(_queue_status_sync)
