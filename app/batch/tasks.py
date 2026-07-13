import random
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.actions.models import PhotoshopAction
from app.ai.models import AIJob, JobStatus
from app.images.models import Image
from app.infrastructure import sync_database
from app.infrastructure.celery_app import celery_app
from app.luts.models import LutItem
from app.presets.models import Preset

WORKER_NAME = f"worker-{socket.gethostname()}"

TARGET_MODELS = {
    "preset": (Preset, "usage_count"),
    "lut": (LutItem, "usage_count"),
    "action": (PhotoshopAction, "run_count"),
}


@celery_app.task(name="batch.apply", bind=True, max_retries=3, default_retry_delay=10)
def run_batch_apply_task(self, job_id: str, target_type: str, target_id: str) -> str:
    """Mock batch worker: applies a preset/LUT/Photoshop action across many
    images by marking each as edited and bumping the target's usage/run
    counter once, without mutating any pixel data (mirrors the non-destructive
    philosophy used by the AI retouch pipeline)."""
    with sync_database.SyncSessionLocal() as session:
        job = session.get(AIJob, uuid.UUID(job_id))
        if job is None:
            return "job-not-found"

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.worker_info = WORKER_NAME
        image_ids = [uuid.UUID(i) for i in job.input_image_ids]
        total = len(image_ids) or 1
        job.estimated_completion_at = datetime.now(timezone.utc) + timedelta(seconds=min(60, total * 0.2))
        session.commit()

        try:
            applied = 0
            for index, image_id in enumerate(image_ids):
                image = session.get(Image, image_id)
                if image is not None:
                    image.edited = True
                    applied += 1

                job.progress = round(((index + 1) / total) * 100)
                session.commit()
                time.sleep(random.uniform(0.02, 0.1))

            model, counter_field = TARGET_MODELS[target_type]
            target = session.get(model, uuid.UUID(target_id))
            if target is not None:
                setattr(target, counter_field, getattr(target, counter_field) + 1)

            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
            job.result = {"targetType": target_type, "targetId": target_id, "appliedCount": applied}
            session.commit()
        except Exception as exc:  # pragma: no cover - defensive path for a mock pipeline
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()
            raise

        return str(job.id)
