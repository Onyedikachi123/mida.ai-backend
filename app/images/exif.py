import io
from fractions import Fraction

from PIL import ExifTags, Image as PILImage

from app.common.seeded_rng import seeded_rng
from app.images.models import FileType

CAMERAS = ["Canon EOS R5", "Sony A7R V", "Nikon Z9", "Fujifilm GFX 100S", "Canon EOS R3", "Sony A1"]
LENSES = ["50mm f/1.2L", "85mm f/1.4 GM", "35mm f/1.4 Art", "24-70mm f/2.8", "70-200mm f/2.8", "135mm f/1.8"]


def _mock_exif(seed_key: str) -> dict:
    rng = seeded_rng(f"exif:{seed_key}")
    file_type = FileType.RAW if rng.bool(0.7) else FileType.JPEG
    return {
        "camera": rng.pick(CAMERAS),
        "lens": rng.pick(LENSES),
        "iso": rng.pick([100, 200, 400, 800, 1600, 3200]),
        "aperture": round(rng.float(1.2, 8.0), 1),
        "shutterSpeed": f"1/{rng.pick([125, 250, 500, 1000, 2000])}",
        "focalLength": rng.pick([24, 35, 50, 85, 135, 200]),
        "megapixels": round(rng.float(24.0, 100.0), 1),
        "fileSize": rng.int(18, 96),
        "fileType": file_type.value,
    }


def extract_or_mock_exif(image_bytes: bytes, seed_key: str) -> dict:
    """Reads real EXIF tags via Pillow when the uploaded bytes are a
    decodable image that carries them; otherwise (RAW formats Pillow can't
    decode, or synthetic/sample uploads) falls back to a deterministic mock
    profile keyed by the file, mirroring the frontend's buildExif()."""
    try:
        with PILImage.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            raw_exif = img.getexif()
            if not raw_exif:
                return {**_mock_exif(seed_key), "megapixels": round((width * height) / 1_000_000, 1)}

            tags = {ExifTags.TAGS.get(tag_id, tag_id): value for tag_id, value in raw_exif.items()}
            camera = " ".join(str(v) for v in [tags.get("Make"), tags.get("Model")] if v).strip()
            aperture = tags.get("FNumber")
            aperture_value = float(aperture) if isinstance(aperture, (int, float, Fraction)) else None
            exposure = tags.get("ExposureTime")
            shutter = f"1/{round(1 / float(exposure))}" if isinstance(exposure, (int, float, Fraction)) and exposure else None

            mock = _mock_exif(seed_key)
            return {
                "camera": camera or mock["camera"],
                "lens": str(tags.get("LensModel")) if tags.get("LensModel") else mock["lens"],
                "iso": int(tags["ISOSpeedRatings"]) if tags.get("ISOSpeedRatings") else mock["iso"],
                "aperture": aperture_value or mock["aperture"],
                "shutterSpeed": shutter or mock["shutterSpeed"],
                "focalLength": int(tags["FocalLength"]) if tags.get("FocalLength") else mock["focalLength"],
                "megapixels": round((width * height) / 1_000_000, 1),
                "fileSize": mock["fileSize"],
                "fileType": mock["fileType"],
            }
    except Exception:
        return _mock_exif(seed_key)
