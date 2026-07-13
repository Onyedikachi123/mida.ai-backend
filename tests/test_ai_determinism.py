import uuid
from datetime import datetime, timezone

from app.ai.mock_ai import score_image
from app.images.models import Image


def _make_image(**overrides) -> Image:
    defaults = dict(
        id=uuid.uuid4(),
        project_id=uuid.uuid4(),
        studio_id=uuid.uuid4(),
        original_filename="test.jpg",
        width=1600,
        height=1067,
        taken_at=datetime.now(timezone.utc),
        exif={},
        checksum_sha256="abc",
        storage_key_original="k",
        storage_key_preview="k",
        storage_key_thumbnail="k",
        sharpness=80.0,
        is_blurry=False,
        eyes_open=True,
        is_duplicate=False,
    )
    defaults.update(overrides)
    return Image(**defaults)


def test_score_image_is_deterministic_for_same_id():
    image_id = uuid.uuid4()
    image_a = _make_image(id=image_id, sharpness=88.0, eyes_open=True)
    image_b = _make_image(id=image_id, sharpness=88.0, eyes_open=True)

    result_a = score_image(image_a)
    result_b = score_image(image_b)

    assert result_a.ai_score == result_b.ai_score
    assert result_a.confidence == result_b.confidence
    assert result_a.recommended == result_b.recommended


def test_score_image_differs_for_different_ids():
    image_a = _make_image(sharpness=88.0)
    image_b = _make_image(sharpness=88.0)
    # Different random ids -> different jitter -> scores are very unlikely to collide.
    assert score_image(image_a).ai_score != score_image(image_b).ai_score


def test_blurry_or_duplicate_images_are_never_recommended():
    blurry = _make_image(sharpness=20.0, is_blurry=True)
    duplicate = _make_image(sharpness=95.0, is_duplicate=True)

    assert score_image(blurry).recommended is False
    assert score_image(duplicate).recommended is False


def test_sharp_open_eyed_image_scores_high():
    sharp = _make_image(sharpness=98.0, eyes_open=True, is_blurry=False, is_duplicate=False)
    result = score_image(sharp)
    assert result.ai_score >= 70
