import io

from PIL import Image as PILImage
from PIL import ImageDraw

from app.common.seeded_rng import seeded_rng

THUMBNAIL_MAX_SIDE = 320
PREVIEW_MAX_SIDE = 1600
_ORIENTATIONS = [(1600, 1067), (1067, 1600), (1600, 1200), (1600, 1600)]


def _placeholder_image(seed_key: str) -> PILImage.Image:
    rng = seeded_rng(f"placeholder:{seed_key}")
    width, height = rng.pick(_ORIENTATIONS)
    base = tuple(rng.int(30, 220) for _ in range(3))
    img = PILImage.new("RGB", (width, height), color=base)
    draw = ImageDraw.Draw(img)
    accent = tuple(min(255, c + 60) for c in base)
    draw.rectangle([width * 0.1, height * 0.1, width * 0.9, height * 0.9], outline=accent, width=6)
    return img


def _resize_to_fit(img: PILImage.Image, max_side: int) -> PILImage.Image:
    width, height = img.size
    scale = min(1.0, max_side / max(width, height))
    if scale >= 1.0:
        return img.copy()
    return img.resize((max(1, int(width * scale)), max(1, int(height * scale))))


def _to_jpeg_bytes(img: PILImage.Image) -> bytes:
    buffer = io.BytesIO()
    img.convert("RGB").save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def build_thumbnail_and_preview(image_bytes: bytes, seed_key: str) -> tuple[bytes, bytes, int, int]:
    """Returns (thumbnail_jpeg, preview_jpeg, original_width, original_height).

    Decodes real bytes with Pillow when possible; for formats Pillow can't
    read (RAW, or non-image sample payloads) falls back to a deterministic
    placeholder image sized like a real photo, so the pipeline always
    produces genuine, storable image assets rather than empty stubs.
    """
    try:
        with PILImage.open(io.BytesIO(image_bytes)) as source:
            source.load()
            original_width, original_height = source.size
            preview = _to_jpeg_bytes(_resize_to_fit(source, PREVIEW_MAX_SIDE))
            thumbnail = _to_jpeg_bytes(_resize_to_fit(source, THUMBNAIL_MAX_SIDE))
            return thumbnail, preview, original_width, original_height
    except Exception:
        placeholder = _placeholder_image(seed_key)
        original_width, original_height = placeholder.size
        preview = _to_jpeg_bytes(_resize_to_fit(placeholder, PREVIEW_MAX_SIDE))
        thumbnail = _to_jpeg_bytes(_resize_to_fit(placeholder, THUMBNAIL_MAX_SIDE))
        return thumbnail, preview, original_width, original_height
