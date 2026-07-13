import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.exceptions import JobNotFoundError
from app.ai.models import AIJob, JobStatus, JobType
from app.ai.repositories import AIJobRepository
from app.ai.schemas import AIJobOut
from app.common.pagination import Page


class AIJobService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.jobs = AIJobRepository(session)

    async def get_job(self, studio_id: uuid.UUID, job_id: uuid.UUID) -> AIJob:
        job = await self.jobs.get_by_id(job_id)
        if job is None or job.studio_id != studio_id:
            raise JobNotFoundError()
        return job

    async def list_jobs(
        self, studio_id: uuid.UUID, project_id: uuid.UUID | None, *, cursor: str | None = None, limit: int = 50
    ) -> Page:
        return await self.jobs.list_jobs(studio_id, project_id=project_id, cursor=cursor, limit=limit)

    async def create_job(
        self,
        studio_id: uuid.UUID,
        job_type: JobType,
        *,
        project_id: uuid.UUID | None = None,
        image_id: uuid.UUID | None = None,
        input_image_ids: list[str] | None = None,
    ) -> AIJob:
        job = AIJob(
            studio_id=studio_id,
            project_id=project_id,
            image_id=image_id,
            type=job_type,
            status=JobStatus.QUEUED,
            progress=0,
            input_image_ids=input_image_ids or [],
        )
        await self.jobs.add(job)
        await self.session.commit()
        return job

    @staticmethod
    def to_out(job: AIJob) -> AIJobOut:
        return AIJobOut(
            id=str(job.id),
            type=job.type,
            status=job.status,
            progress=job.progress,
            project_id=str(job.project_id) if job.project_id else None,
            image_id=str(job.image_id) if job.image_id else None,
            result=job.result,
            error_message=job.error_message,
            retry_count=job.retry_count,
            worker_info=job.worker_info,
            started_at=job.started_at,
            completed_at=job.completed_at,
            estimated_completion_at=job.estimated_completion_at,
            created_at=job.created_at,
        )
