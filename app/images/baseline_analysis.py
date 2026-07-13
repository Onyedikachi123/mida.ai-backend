from dataclasses import dataclass, field

from app.common.seeded_rng import seeded_rng

PERSON_LABELS = [
    "Bride",
    "Groom",
    "Guest — Front Row",
    "Subject A",
    "Subject B",
    "Model",
    "Best Man",
    "Maid of Honor",
]


@dataclass
class FaceAnalysis:
    person_label: str
    eyes_open: bool
    smiling: bool
    box_x: float
    box_y: float
    box_w: float
    box_h: float


@dataclass
class BaselineAnalysis:
    sharpness: float
    is_blurry: bool
    eyes_open: bool
    faces: list[FaceAnalysis] = field(default_factory=list)


def compute_baseline_analysis(seed_key: str) -> BaselineAnalysis:
    """Deterministic per-image baseline (sharpness/blur/eyes/faces), computed
    at import time — mirrors the frontend's generateProjectImages()/buildFaces()
    so newly imported photos immediately look like real analyzed assets,
    ahead of the heavier async AI culling job scoring them."""
    rng = seeded_rng(f"baseline:{seed_key}")

    sharpness = rng.float(35, 100)
    is_blurry = sharpness < 55
    eyes_open = rng.bool(0.88)

    face_count = rng.int(0, 3)
    faces = [
        FaceAnalysis(
            person_label=rng.pick(PERSON_LABELS),
            eyes_open=eyes_open if not is_blurry else rng.bool(0.85),
            smiling=rng.bool(0.7),
            box_x=round(rng.float(0.05, 0.7), 3),
            box_y=round(rng.float(0.05, 0.6), 3),
            box_w=round(rng.float(0.1, 0.25), 3),
            box_h=round(rng.float(0.15, 0.35), 3),
        )
        for _ in range(face_count)
    ]

    return BaselineAnalysis(sharpness=round(sharpness, 2), is_blurry=is_blurry, eyes_open=eyes_open, faces=faces)
