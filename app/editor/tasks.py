import random
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.ai.models import AIJob, JobStatus
from app.common.seeded_rng import seeded_rng
from app.editor.models import RetouchLayer
from app.images.models import Image
from app.infrastructure import sync_database
from app.infrastructure.celery_app import celery_app

WORKER_NAME = f"worker-{socket.gethostname()}"

TOOL_LABELS: dict[str, str] = {
    "skin-retouch": "Skin Retouching",
    "teeth-whiten": "Teeth Whitening",
    "eye-enhance": "Eye Enhancement",
    "hair-enhance": "Hair Enhancement",
    "outfit-smooth": "Outfit Smoothing",
    "background-clean": "Background Cleanup",
    "glow": "Glow Effect",
    "sharpen": "AI Sharpening",
}

# Mirrors the frontend's mockDelayInRange per-tool duration bands (features/editor/constants.ts).
TOOL_DURATION_RANGE_MS: dict[str, tuple[int, int]] = {
    "skin-retouch": (900, 2400),
    "teeth-whiten": (700, 1600),
    "eye-enhance": (700, 1800),
    "hair-enhance": (900, 2200),
    "outfit-smooth": (1200, 3000),
    "background-clean": (1000, 2600),
    "glow": (600, 1400),
    "sharpen": (500, 1200),
}


@celery_app.task(name="ai.run_retouch", bind=True, max_retries=3, default_retry_delay=10)
def run_ai_retouch_task(self, job_id: str, tool: str) -> str:
    """Mock, non-destructive AI retouch worker: never mutates the original
    image bytes — it just records a deterministic 'applied' layer describing
    what a real model would have done."""
    with sync_database.SyncSessionLocal() as session:
        job = session.get(AIJob, uuid.UUID(job_id))
        if job is None:
            return "job-not-found"

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.worker_info = WORKER_NAME
        min_ms, max_ms = TOOL_DURATION_RANGE_MS.get(tool, (600, 2000))
        job.estimated_completion_at = datetime.now(timezone.utc) + timedelta(milliseconds=max_ms)
        session.commit()

        try:
            steps = 5
            for step in range(steps):
                time.sleep(random.uniform(min_ms, max_ms) / 1000 / steps)
                job.progress = round(((step + 1) / steps) * 100)
                session.commit()

            rng = seeded_rng(f"retouch:{job.image_id}:{tool}")
            intensity = round(rng.float(0.35, 0.95), 2)

            layer = RetouchLayer(
                image_id=job.image_id,
                job_id=job.id,
                tool=tool,
                intensity=intensity,
                applied=True,
                created_at=datetime.now(timezone.utc),
            )
            session.add(layer)

            image = session.get(Image, job.image_id) if job.image_id else None
            if image is not None:
                image.edited = True

            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
            job.result = {
                "tool": tool,
                "label": TOOL_LABELS.get(tool, tool),
                "intensity": intensity,
                "nonDestructive": True,
            }
            session.commit()
        except Exception as exc:  # pragma: no cover - defensive path for a mock pipeline
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()
            raise

        return str(job.id)
