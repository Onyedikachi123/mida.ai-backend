import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.models import AIJob, JobStatus, JobType
from app.analytics.schemas import AiActivityEntryOut, AnalyticsOverviewOut, DailyCountOut
from app.exports.models import ExportJob, ExportStatus
from app.projects.models import Project
from app.teams.models import StudioMember

JOB_TYPE_LABELS: dict[JobType, str] = {
    JobType.CULL: "AI Culling",
    JobType.RETOUCH_SKIN: "Skin Retouching",
    JobType.RETOUCH_TEETH: "Teeth Whitening",
    JobType.RETOUCH_EYES: "Eye Enhancement",
    JobType.RETOUCH_HAIR: "Hair Enhancement",
    JobType.RETOUCH_OUTFIT: "Outfit Smoothing",
    JobType.RETOUCH_BACKGROUND: "Background Cleanup",
    JobType.RETOUCH_GLOW: "Glow Effect",
    JobType.RETOUCH_SHARPEN: "AI Sharpening",
    JobType.PRESET_GENERATE: "Preset Learning",
    JobType.BATCH_APPLY: "Batch Apply",
}

_AI_JOB_STATUS_MAP = {
    JobStatus.QUEUED: "processing",
    JobStatus.RUNNING: "processing",
    JobStatus.COMPLETED: "completed",
    JobStatus.FAILED: "failed",
    JobStatus.CANCELLED: "failed",
}

_EXPORT_STATUS_MAP = {
    ExportStatus.QUEUED: "processing",
    ExportStatus.PROCESSING: "processing",
    ExportStatus.COMPLETED: "completed",
    ExportStatus.FAILED: "failed",
}


def _duration_ms(started_at: datetime | None, completed_at: datetime | None, created_at: datetime) -> int:
    start = started_at or created_at
    end = completed_at or datetime.now(timezone.utc)
    start = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
    end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
    return max(0, round((end - start).total_seconds() * 1000))


class AnalyticsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_ai_activity(self, studio_id: uuid.UUID, *, project_id: uuid.UUID | None, limit: int) -> list[AiActivityEntryOut]:
        job_stmt = select(AIJob).where(AIJob.studio_id == studio_id)
        export_stmt = select(ExportJob).where(ExportJob.studio_id == studio_id)
        if project_id is not None:
            job_stmt = job_stmt.where(AIJob.project_id == project_id)
            export_stmt = export_stmt.where(ExportJob.project_id == project_id)

        jobs = (await self.session.execute(job_stmt.order_by(AIJob.created_at.desc()).limit(limit))).scalars().all()
        exports = (await self.session.execute(export_stmt.order_by(ExportJob.created_at.desc()).limit(limit))).scalars().all()

        entries: list[AiActivityEntryOut] = []
        for job in jobs:
            image_count = len(job.input_image_ids) or (job.result or {}).get("scored") or 1
            entries.append(
                AiActivityEntryOut(
                    id=str(job.id),
                    action=JOB_TYPE_LABELS.get(job.type, job.type.value),
                    project_id=str(job.project_id) if job.project_id else None,
                    image_count=image_count,
                    duration_ms=_duration_ms(job.started_at, job.completed_at, job.created_at),
                    status=_AI_JOB_STATUS_MAP[job.status],
                    created_at=job.created_at,
                )
            )
        for export in exports:
            entries.append(
                AiActivityEntryOut(
                    id=str(export.id),
                    action="Batch Export",
                    project_id=str(export.project_id),
                    image_count=export.image_count,
                    duration_ms=_duration_ms(export.created_at, export.completed_at, export.created_at),
                    status=_EXPORT_STATUS_MAP[export.status],
                    created_at=export.created_at,
                )
            )

        entries.sort(key=lambda e: e.created_at, reverse=True)
        return entries[:limit]

    async def get_overview(self, studio_id: uuid.UUID) -> AnalyticsOverviewOut:
        project_totals = (
            await self.session.execute(
                select(func.count(Project.id), func.coalesce(func.sum(Project.image_count), 0), func.coalesce(func.sum(Project.pick_count), 0))
                .where(Project.studio_id == studio_id, Project.deleted_at.is_(None))
            )
        ).one()
        total_projects, total_images, total_picks = project_totals

        total_members = (
            await self.session.execute(select(func.count(StudioMember.id)).where(StudioMember.studio_id == studio_id))
        ).scalar_one()

        since_30d = datetime.now(timezone.utc) - timedelta(days=30)
        jobs_completed_last_30_days = (
            await self.session.execute(
                select(func.count(AIJob.id)).where(
                    AIJob.studio_id == studio_id, AIJob.status == JobStatus.COMPLETED, AIJob.created_at >= since_30d
                )
            )
        ).scalar_one()
        jobs_failed_last_30_days = (
            await self.session.execute(
                select(func.count(AIJob.id)).where(
                    AIJob.studio_id == studio_id, AIJob.status == JobStatus.FAILED, AIJob.created_at >= since_30d
                )
            )
        ).scalar_one()

        since_14d = datetime.now(timezone.utc) - timedelta(days=14)
        recent_created_ats = (
            await self.session.execute(
                select(AIJob.created_at).where(AIJob.studio_id == studio_id, AIJob.created_at >= since_14d)
            )
        ).scalars().all()
        bucket = Counter(created_at.date().isoformat() for created_at in recent_created_ats)
        daily_job_counts = [
            DailyCountOut(date=(since_14d.date() + timedelta(days=offset)).isoformat(), count=bucket.get((since_14d.date() + timedelta(days=offset)).isoformat(), 0))
            for offset in range(15)
        ]

        return AnalyticsOverviewOut(
            total_projects=total_projects,
            total_images=total_images,
            total_picks=total_picks,
            total_members=total_members,
            jobs_completed_last_30_days=jobs_completed_last_30_days,
            jobs_failed_last_30_days=jobs_failed_last_30_days,
            daily_job_counts=daily_job_counts,
        )
