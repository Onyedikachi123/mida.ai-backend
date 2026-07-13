import random
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.ai.mock_ai import score_image
from app.ai.models import AIJob, JobStatus
from app.images.models import Face, Image
from app.infrastructure import sync_database
from app.infrastructure.celery_app import celery_app
from app.notifications.models import NotificationKind
from app.notifications.sync_helpers import create_notification_sync
from app.projects.models import Project

WORKER_NAME = f"worker-{socket.gethostname()}"


@celery_app.task(name="ai.run_cull", bind=True, max_retries=3, default_retry_delay=10)
def run_ai_culling_task(self, job_id: str) -> str:
    """Mock AI culling worker: scores every target image deterministically
    (see app.ai.mock_ai.score_image) and simulates realistic processing
    latency, without calling any real model."""
    # Look up the sessionmaker through the module (not a top-level `from ...
    # import SyncSessionLocal`) so tests can monkeypatch it to a temp DB —
    # a direct import would bind this module to whatever engine existed at
    # import time and silently ignore the patch.
    with sync_database.SyncSessionLocal() as session:
        job = session.get(AIJob, uuid.UUID(job_id))
        if job is None:
            return "job-not-found"

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.worker_info = WORKER_NAME
        image_ids = [uuid.UUID(i) for i in job.input_image_ids]
        if not image_ids and job.project_id is not None:
            image_ids = list(session.execute(select(Image.id).where(Image.project_id == job.project_id)).scalars().all())

        total = len(image_ids) or 1
        job.estimated_completion_at = datetime.now(timezone.utc) + timedelta(seconds=min(60, total * 0.4))
        session.commit()

        recommended_count = 0
        try:
            for index, image_id in enumerate(image_ids):
                image = session.get(Image, image_id)
                if image is not None:
                    result = score_image(image)
                    image.ai_score = result.ai_score
                    image.confidence = result.confidence
                    image.recommended = result.recommended
                    if result.recommended:
                        recommended_count += 1

                job.progress = round(((index + 1) / total) * 100)
                session.commit()
                time.sleep(random.uniform(0.05, 0.2))

            faces_detected = (
                session.execute(select(func.count(Face.id)).where(Face.image_id.in_(image_ids))).scalar_one()
                if image_ids
                else 0
            )

            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
            job.result = {
                "scored": len(image_ids),
                "recommended": recommended_count,
                "facesDetected": faces_detected,
            }
            session.commit()

            project = session.get(Project, job.project_id) if job.project_id else None
            if project is not None:
                create_notification_sync(
                    session,
                    job.studio_id,
                    NotificationKind.AI_COMPLETE,
                    "AI culling finished",
                    f"Culling complete for {project.name} — recommendations are ready to review.",
                )
        except Exception as exc:  # pragma: no cover - defensive path for a mock pipeline
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()
            raise

        return str(job.id)
