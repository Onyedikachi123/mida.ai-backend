import random
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.ai.models import AIJob, JobStatus
from app.common.seeded_rng import SeededRng, seeded_rng
from app.infrastructure import sync_database
from app.infrastructure.celery_app import celery_app
from app.presets.models import Preset

WORKER_NAME = f"worker-{socket.gethostname()}"


def _build_adjustments(rng: SeededRng) -> dict[str, float]:
    """Mirrors the frontend's mock preset generator (lib/mock/presets.ts
    buildAdjustments) so a 'learned' AI style grade falls in the same
    plausible ranges a human-curated preset would."""
    return {
        "exposure": round(rng.float(-0.4, 0.6), 2),
        "contrast": rng.int(-15, 30),
        "highlights": rng.int(-60, 10),
        "shadows": rng.int(-10, 55),
        "whites": rng.int(-20, 25),
        "blacks": rng.int(-30, 15),
        "temperature": rng.int(-25, 35),
        "tint": rng.int(-10, 10),
        "vibrance": rng.int(0, 40),
        "saturation": rng.int(-15, 20),
        "clarity": rng.int(0, 35),
        "grain": rng.int(0, 25),
    }


@celery_app.task(name="presets.generate", bind=True, max_retries=3, default_retry_delay=10)
def run_generate_preset_task(self, job_id: str, name: str, category: str, description: str) -> str:
    """Mock AI style-generation worker: deterministically derives a color
    grade from the requested name/category (same inputs always produce the
    same adjustments) and persists it as a new Preset, never calling a real model."""
    with sync_database.SyncSessionLocal() as session:
        job = session.get(AIJob, uuid.UUID(job_id))
        if job is None:
            return "job-not-found"

        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)
        job.worker_info = WORKER_NAME
        job.estimated_completion_at = datetime.now(timezone.utc) + timedelta(seconds=2)
        session.commit()

        try:
            steps = 4
            for step in range(steps):
                time.sleep(random.uniform(0.2, 0.5))
                job.progress = round(((step + 1) / steps) * 100)
                session.commit()

            rng = seeded_rng(f"preset-gen:{name}:{category}")
            adjustments = _build_adjustments(rng)

            preset = Preset(
                studio_id=job.studio_id,
                name=name,
                category=category,
                description=description or "AI-generated color grade learned from studio catalogs.",
                cover_seed=f"preset-cover-{uuid.uuid4().hex[:12]}",
                adjustments=adjustments,
                usage_count=0,
                is_ai_generated=True,
            )
            session.add(preset)
            session.flush()

            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
            job.result = {"presetId": str(preset.id), "name": name, "category": category}
            session.commit()
        except Exception as exc:  # pragma: no cover - defensive path for a mock pipeline
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()
            raise

        return str(job.id)
