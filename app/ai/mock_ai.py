from dataclasses import dataclass

from app.common.seeded_rng import seeded_rng
from app.images.models import Image


@dataclass
class CullResult:
    ai_score: float
    confidence: float
    recommended: bool


def score_image(image: Image) -> CullResult:
    """Deterministic mock 'AI culling model' — a fixed formula plus a small
    seeded jitter keyed by the image id, so re-running culling on the same
    image always reproduces the same score (no real inference happens here).
    """
    rng = seeded_rng(f"cull-score:{image.id}")

    raw_score = (
        image.sharpness * 0.55
        + (25 if image.eyes_open else 0)
        + (-20 if image.is_duplicate else 0)
        + rng.float(-8, 8)
    )
    ai_score = round(max(5.0, min(99.0, raw_score)), 1)
    confidence = round(rng.float(0.75, 0.99), 2)
    recommended = ai_score >= 72 and not image.is_blurry and not image.is_duplicate

    return CullResult(ai_score=ai_score, confidence=confidence, recommended=recommended)
