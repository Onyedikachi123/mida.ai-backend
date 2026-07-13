import io
import socket
import time
import uuid
import zipfile
from datetime import datetime, timezone

from PIL import Image as PILImage

from app.exports.models import ExportJob, ExportStatus
from app.images.models import Image
from app.images.storage import _get_object_sync, _put_object_sync
from app.infrastructure import sync_database
from app.infrastructure.celery_app import celery_app
from app.notifications.models import NotificationKind
from app.notifications.sync_helpers import create_notification_sync
from app.projects.models import Project

WORKER_NAME = f"worker-{socket.gethostname()}"

FORMAT_EXTENSIONS: dict[str, str] = {"JPEG": "jpg", "TIFF": "tiff", "PNG": "png"}


def _convert_preview(data: bytes, export_format: str) -> bytes:
    """Re-encodes a stored JPEG preview into the requested export format with
    Pillow — a genuine format conversion, even though the source pixels are
    themselves a mock preview rather than a full-resolution original."""
    with PILImage.open(io.BytesIO(data)) as img:
        buffer = io.BytesIO()
        img.convert("RGB").save(buffer, format=export_format)
        return buffer.getvalue()


@celery_app.task(name="exports.run", bind=True, max_retries=3, default_retry_delay=10)
def run_export_task(self, export_id: str) -> str:
    """Builds a real zip archive of the selected images' previews, converted
    to the requested format, and uploads it to MinIO — the archive itself is
    genuine; only the underlying image content is mock preview data."""
    with sync_database.SyncSessionLocal() as session:
        export = session.get(ExportJob, uuid.UUID(export_id))
        if export is None:
            return "export-not-found"

        export.status = ExportStatus.PROCESSING
        session.commit()

        extension = FORMAT_EXTENSIONS.get(export.format.value, "jpg")
        image_ids = [uuid.UUID(i) for i in export.image_ids]
        total = len(image_ids) or 1

        try:
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                for index, image_id in enumerate(image_ids):
                    image = session.get(Image, image_id)
                    if image is not None and image.storage_key_preview:
                        data = _get_object_sync(image.storage_key_preview)
                        converted = _convert_preview(data, export.format.value)
                        archive.writestr(f"{image.original_filename.rsplit('.', 1)[0]}.{extension}", converted)

                    export.progress = round(((index + 1) / total) * 100)
                    session.commit()
                    time.sleep(0.05)

            storage_key = f"{export.studio_id}/{export.project_id}/exports/{export.id}.zip"
            _put_object_sync(storage_key, buffer.getvalue(), "application/zip")

            export.storage_key = storage_key
            export.status = ExportStatus.COMPLETED
            export.progress = 100
            export.completed_at = datetime.now(timezone.utc)
            session.commit()

            project = session.get(Project, export.project_id)
            project_label = project.name if project is not None else "your project"
            create_notification_sync(
                session,
                export.studio_id,
                NotificationKind.EXPORT_COMPLETE,
                "Export finished",
                f"Batch export for {project_label} finished and is ready to download.",
            )
        except Exception as exc:  # pragma: no cover - defensive path for a mock pipeline
            export.status = ExportStatus.FAILED
            export.error_message = str(exc)
            export.completed_at = datetime.now(timezone.utc)
            session.commit()
            raise

        return str(export.id)
