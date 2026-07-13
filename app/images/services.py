import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.exceptions import InsufficientImageCreditsError
from app.common.pagination import Page
from app.images.baseline_analysis import compute_baseline_analysis
from app.images.exceptions import ImageNotFoundError, ImportSessionClosedError, ImportSessionNotFoundError
from app.images.exif import extract_or_mock_exif
from app.images.models import (
    CullFlag,
    Face,
    Image,
    ImportFile,
    ImportFileStatus,
    ImportSession,
    ImportSessionStatus,
)
from app.images.repositories import FaceRepository, ImageRepository, ImportFileRepository, ImportSessionRepository
from app.images.schemas import BulkFlagAction, ExifOut, FaceBox, FaceOut, ImageOut
from app.images.storage import presigned_get_url, put_object
from app.images.thumbnails import build_thumbnail_and_preview
from app.projects.exceptions import ProjectNotFoundError
from app.projects.models import ProjectStatus
from app.projects.repositories import ProjectRepository
from app.studios.repositories import StudioRepository


class ImageService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.images = ImageRepository(session)
        self.faces = FaceRepository(session)
        self.projects = ProjectRepository(session)

    async def list_images(
        self,
        studio_id: uuid.UUID,
        project_id: uuid.UUID,
        *,
        cull_flag: CullFlag | None,
        recommended: bool | None,
        is_duplicate: bool | None,
        is_blurry: bool | None,
        cursor: str | None,
        limit: int,
    ) -> Page:
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()
        return await self.images.list_by_project(
            project_id,
            cull_flag=cull_flag,
            recommended=recommended,
            is_duplicate=is_duplicate,
            is_blurry=is_blurry,
            cursor=cursor,
            limit=limit,
        )

    async def get_image(self, studio_id: uuid.UUID, image_id: uuid.UUID) -> Image:
        image = await self.images.get_by_id(image_id)
        if image is None or image.studio_id != studio_id:
            raise ImageNotFoundError()
        return image

    async def to_out(self, image: Image) -> ImageOut:
        faces = await self.faces.list_by_image(image.id)
        preview_url = await presigned_get_url(image.storage_key_preview)
        thumbnail_url = await presigned_get_url(image.storage_key_thumbnail)
        return ImageOut(
            id=str(image.id),
            project_id=str(image.project_id),
            seed=str(image.id),
            width=image.width,
            height=image.height,
            taken_at=image.taken_at,
            exif=ExifOut(**image.exif),
            ai_score=image.ai_score,
            sharpness=image.sharpness,
            is_blurry=image.is_blurry,
            is_duplicate=image.is_duplicate,
            duplicate_group_id=image.duplicate_group_id,
            eyes_open=image.eyes_open,
            faces=[
                FaceOut(
                    id=str(face.id),
                    person_label=face.person_label,
                    eyes_open=face.eyes_open,
                    smiling=face.smiling,
                    box=FaceBox(x=face.box_x, y=face.box_y, w=face.box_w, h=face.box_h),
                )
                for face in faces
            ],
            cull_flag=image.cull_flag,
            recommended=image.recommended,
            edited=image.edited,
            favorite=image.favorite,
            confidence=image.confidence,
            preview_url=preview_url,
            thumbnail_url=thumbnail_url,
        )

    async def set_flag(self, studio_id: uuid.UUID, image_id: uuid.UUID, flag: CullFlag) -> Image:
        image = await self.get_image(studio_id, image_id)
        image.cull_flag = flag
        await self.session.commit()
        await self._recompute_pick_count(image.project_id)
        return image

    async def bulk_flag(self, studio_id: uuid.UUID, project_id: uuid.UUID, payload: BulkFlagAction) -> int:
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()

        images = (await self.images.list_by_project(project_id, limit=100_000)).items
        affected = 0

        if payload.action == "accept-recommended":
            for image in images:
                if image.recommended and image.cull_flag == CullFlag.UNFLAGGED:
                    image.cull_flag = CullFlag.PICK
                    affected += 1
        elif payload.action == "reject-flagged":
            for image in images:
                if image.is_blurry or image.is_duplicate:
                    image.cull_flag = CullFlag.REJECT
                    affected += 1
        elif payload.action == "reset":
            for image in images:
                image.cull_flag = CullFlag.UNFLAGGED
                affected += 1
        elif payload.image_ids and payload.flag is not None:
            target_ids = {uuid.UUID(i) for i in payload.image_ids}
            for image in images:
                if image.id in target_ids:
                    image.cull_flag = payload.flag
                    affected += 1

        await self.session.commit()
        await self._recompute_pick_count(project_id)
        return affected

    async def _recompute_pick_count(self, project_id: uuid.UUID) -> None:
        result = await self.session.execute(
            select(Image).where(Image.project_id == project_id, Image.cull_flag == CullFlag.PICK)
        )
        pick_count = len(result.scalars().all())
        project = await self.projects.get_by_id(project_id)
        if project is not None:
            project.pick_count = pick_count
            await self.session.commit()


class ImportService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.sessions = ImportSessionRepository(session)
        self.files = ImportFileRepository(session)
        self.images = ImageRepository(session)
        self.projects = ProjectRepository(session)
        self.studios = StudioRepository(session)

    async def create_session(self, studio_id: uuid.UUID, project_id: uuid.UUID) -> ImportSession:
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()

        studio = await self.studios.get_by_id(studio_id)
        if studio is not None and studio.image_credits_remaining <= 0:
            raise InsufficientImageCreditsError()

        session = ImportSession(project_id=project_id, studio_id=studio_id, status=ImportSessionStatus.OPEN)
        await self.sessions.add(session)
        await self.session.commit()
        return session

    async def get_session(self, studio_id: uuid.UUID, session_id: uuid.UUID) -> ImportSession:
        record = await self.sessions.get_by_id(session_id)
        if record is None or record.studio_id != studio_id:
            raise ImportSessionNotFoundError()
        return record

    async def upload_file(self, studio_id: uuid.UUID, session_id: uuid.UUID, upload: UploadFile) -> ImportFile:
        import_session = await self.get_session(studio_id, session_id)
        if import_session.status != ImportSessionStatus.OPEN:
            raise ImportSessionClosedError()

        data = await upload.read()
        checksum = hashlib.sha256(data).hexdigest()
        storage_key = f"{studio_id}/{import_session.project_id}/imports/{session_id}/{uuid.uuid4()}-{upload.filename}"
        await put_object(storage_key, data, upload.content_type or "application/octet-stream")

        record = ImportFile(
            session_id=session_id,
            filename=upload.filename or "untitled",
            content_type=upload.content_type or "application/octet-stream",
            size_bytes=len(data),
            checksum_sha256=checksum,
            storage_key=storage_key,
            status=ImportFileStatus.UPLOADED,
        )
        await self.files.add(record)
        await self.session.commit()
        return record

    async def finalize(self, studio_id: uuid.UUID, session_id: uuid.UUID) -> ImportSession:
        import_session = await self.get_session(studio_id, session_id)
        if import_session.status != ImportSessionStatus.OPEN:
            raise ImportSessionClosedError()

        import_session.status = ImportSessionStatus.FINALIZING
        await self.session.commit()

        pending_files = [
            f for f in await self.files.list_by_session(session_id) if f.status == ImportFileStatus.UPLOADED
        ]

        for import_file in pending_files:
            data = await self._read_object(import_file.storage_key)

            existing = await self.images.find_by_checksum(import_session.project_id, import_file.checksum_sha256)
            is_duplicate = existing is not None
            if is_duplicate and existing is not None:
                group_id = existing.duplicate_group_id or f"dup-{import_session.project_id}-{existing.id}"
                existing.duplicate_group_id = group_id
                duplicate_group_id = group_id
            else:
                duplicate_group_id = None

            exif = extract_or_mock_exif(data, str(import_file.id))
            thumbnail_bytes, preview_bytes, width, height = build_thumbnail_and_preview(data, str(import_file.id))

            image = Image(
                project_id=import_session.project_id,
                studio_id=studio_id,
                original_filename=import_file.filename,
                width=width,
                height=height,
                taken_at=datetime.now(timezone.utc),
                exif=exif,
                checksum_sha256=import_file.checksum_sha256,
                storage_key_original=import_file.storage_key,
                storage_key_preview="",
                storage_key_thumbnail="",
                sharpness=0,
                is_blurry=False,
                eyes_open=True,
                is_duplicate=is_duplicate,
                duplicate_group_id=duplicate_group_id,
            )
            await self.images.add(image)

            preview_key = f"{studio_id}/{import_session.project_id}/{image.id}/preview.jpg"
            thumb_key = f"{studio_id}/{import_session.project_id}/{image.id}/thumbnail.jpg"
            await put_object(preview_key, preview_bytes, "image/jpeg")
            await put_object(thumb_key, thumbnail_bytes, "image/jpeg")
            image.storage_key_preview = preview_key
            image.storage_key_thumbnail = thumb_key

            baseline = compute_baseline_analysis(str(image.id))
            image.sharpness = baseline.sharpness
            image.is_blurry = baseline.is_blurry
            image.eyes_open = baseline.eyes_open
            for face in baseline.faces:
                await FaceRepository(self.session).add(
                    Face(
                        image_id=image.id,
                        person_label=face.person_label,
                        eyes_open=face.eyes_open,
                        smiling=face.smiling,
                        box_x=face.box_x,
                        box_y=face.box_y,
                        box_w=face.box_w,
                        box_h=face.box_h,
                    )
                )

            import_file.status = ImportFileStatus.DUPLICATE if is_duplicate else ImportFileStatus.REGISTERED
            import_file.image_id = image.id

        import_session.status = ImportSessionStatus.COMPLETED
        project = await self.projects.get_by_id(import_session.project_id)
        if project is not None:
            existing_count = len(await self.images.get_all_ids_by_project(import_session.project_id))
            project.image_count = existing_count
            if project.cover_image_id is None:
                ids = await self.images.get_all_ids_by_project(import_session.project_id)
                if ids:
                    project.cover_image_id = ids[0]
            project.status = ProjectStatus.CULLING

        registered_count = sum(1 for f in pending_files if f.status == ImportFileStatus.REGISTERED)
        studio = await self.studios.get_by_id(studio_id)
        if studio is not None and registered_count:
            studio.image_credits_remaining = max(0, studio.image_credits_remaining - registered_count)

        await self.session.commit()

        from app.ai.models import JobType
        from app.ai.services import AIJobService
        from app.ai.tasks import run_ai_culling_task

        image_ids = [str(i) for i in await self.images.get_all_ids_by_project(import_session.project_id)]
        job = await AIJobService(self.session).create_job(
            studio_id, JobType.CULL, project_id=import_session.project_id, input_image_ids=image_ids
        )
        run_ai_culling_task.delay(str(job.id))

        return import_session

    async def _read_object(self, key: str) -> bytes:
        import asyncio

        from app.infrastructure.minio_client import get_s3_client
        from app.infrastructure.settings import get_settings

        def _get() -> bytes:
            settings = get_settings()
            obj = get_s3_client().get_object(Bucket=settings.minio_bucket, Key=key)
            return obj["Body"].read()

        return await asyncio.to_thread(_get)
