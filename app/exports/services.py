import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exports.exceptions import ExportJobNotFoundError
from app.exports.models import ExportFormat, ExportJob, ExportStatus
from app.exports.repositories import ExportJobRepository
from app.exports.schemas import ExportJobOut
from app.images.models import CullFlag
from app.images.repositories import ImageRepository
from app.images.storage import presigned_get_url
from app.common.pagination import Page
from app.projects.exceptions import ProjectNotFoundError
from app.projects.repositories import ProjectRepository


class ExportService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.exports = ExportJobRepository(session)
        self.images = ImageRepository(session)
        self.projects = ProjectRepository(session)

    async def create_export(
        self, studio_id: uuid.UUID, project_id: uuid.UUID, format_: ExportFormat, image_ids: list[str]
    ) -> ExportJob:
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()

        if not image_ids:
            picks = (await self.images.list_by_project(project_id, cull_flag=CullFlag.PICK, limit=100_000)).items
            image_ids = [str(img.id) for img in picks]
        if not image_ids:
            image_ids = [str(i) for i in await self.images.get_all_ids_by_project(project_id)]

        export = ExportJob(
            studio_id=studio_id,
            project_id=project_id,
            status=ExportStatus.QUEUED,
            progress=0,
            image_count=len(image_ids),
            format=format_,
            image_ids=image_ids,
        )
        await self.exports.add(export)
        await self.session.commit()
        return export

    async def list_exports(self, studio_id: uuid.UUID, *, project_id: uuid.UUID | None, cursor: str | None, limit: int) -> Page:
        return await self.exports.list_exports(studio_id, project_id=project_id, cursor=cursor, limit=limit)

    async def get_export(self, studio_id: uuid.UUID, export_id: uuid.UUID) -> ExportJob:
        export = await self.exports.get_by_id(export_id)
        if export is None or export.studio_id != studio_id:
            raise ExportJobNotFoundError()
        return export

    @staticmethod
    async def to_out(export: ExportJob) -> ExportJobOut:
        download_url = await presigned_get_url(export.storage_key) if export.storage_key else None
        return ExportJobOut(
            id=str(export.id),
            project_id=str(export.project_id),
            status=export.status,
            progress=export.progress,
            image_count=export.image_count,
            format=export.format,
            created_at=export.created_at,
            download_url=download_url,
        )
