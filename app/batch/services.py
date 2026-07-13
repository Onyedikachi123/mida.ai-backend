import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.exceptions import PhotoshopActionNotFoundError
from app.actions.repositories import PhotoshopActionRepository
from app.ai.models import AIJob, JobType
from app.ai.services import AIJobService
from app.batch.schemas import BatchApplyRequest, BatchTargetType
from app.images.repositories import ImageRepository
from app.luts.exceptions import LutNotFoundError
from app.luts.repositories import LutRepository
from app.presets.exceptions import PresetNotFoundError
from app.presets.repositories import PresetRepository
from app.projects.exceptions import ProjectNotFoundError
from app.projects.repositories import ProjectRepository


class BatchService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.projects = ProjectRepository(session)
        self.images = ImageRepository(session)
        self.presets = PresetRepository(session)
        self.luts = LutRepository(session)
        self.actions = PhotoshopActionRepository(session)

    async def _assert_target_exists(self, studio_id: uuid.UUID, target_type: BatchTargetType, target_id: uuid.UUID) -> None:
        if target_type == BatchTargetType.PRESET:
            preset = await self.presets.get_by_id(target_id)
            if preset is None or preset.studio_id != studio_id:
                raise PresetNotFoundError()
        elif target_type == BatchTargetType.LUT:
            lut = await self.luts.get_by_id(target_id)
            if lut is None or lut.studio_id != studio_id:
                raise LutNotFoundError()
        else:
            action = await self.actions.get_by_id(target_id)
            if action is None or action.studio_id != studio_id:
                raise PhotoshopActionNotFoundError()

    async def start_batch_apply(self, studio_id: uuid.UUID, payload: BatchApplyRequest) -> AIJob:
        project_id = uuid.UUID(payload.project_id)
        target_id = uuid.UUID(payload.target_id)

        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()

        await self._assert_target_exists(studio_id, payload.target_type, target_id)

        image_ids = payload.image_ids
        if not image_ids:
            image_ids = [str(i) for i in await self.images.get_all_ids_by_project(project_id)]

        return await AIJobService(self.session).create_job(
            studio_id, JobType.BATCH_APPLY, project_id=project_id, input_image_ids=image_ids
        )
