import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.models import JobType
from app.ai.services import AIJobService
from app.common.schema_utils import to_camel
from app.editor.exceptions import InvalidRetouchToolError
from app.editor.models import ADJUSTMENT_DEFAULTS, ImageAdjustmentHistory, ImageAdjustments, RetouchLayer
from app.editor.repositories import ImageAdjustmentHistoryRepository, ImageAdjustmentsRepository, RetouchLayerRepository
from app.editor.schemas import AdjustmentsOut, UpdateAdjustmentsRequest
from app.images.exceptions import ImageNotFoundError
from app.images.models import Image
from app.images.repositories import ImageRepository

RETOUCH_TOOL_TO_JOB_TYPE: dict[str, JobType] = {
    "skin-retouch": JobType.RETOUCH_SKIN,
    "teeth-whiten": JobType.RETOUCH_TEETH,
    "eye-enhance": JobType.RETOUCH_EYES,
    "hair-enhance": JobType.RETOUCH_HAIR,
    "outfit-smooth": JobType.RETOUCH_OUTFIT,
    "background-clean": JobType.RETOUCH_BACKGROUND,
    "glow": JobType.RETOUCH_GLOW,
    "sharpen": JobType.RETOUCH_SHARPEN,
}


class EditorService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.images = ImageRepository(session)
        self.adjustments = ImageAdjustmentsRepository(session)
        self.history = ImageAdjustmentHistoryRepository(session)
        self.retouch_layers = RetouchLayerRepository(session)

    async def _get_owned_image(self, studio_id: uuid.UUID, image_id: uuid.UUID) -> Image:
        image = await self.images.get_by_id(image_id)
        if image is None or image.studio_id != studio_id:
            raise ImageNotFoundError()
        return image

    async def get_or_create_adjustments(self, studio_id: uuid.UUID, image_id: uuid.UUID) -> ImageAdjustments:
        await self._get_owned_image(studio_id, image_id)
        record = await self.adjustments.get_by_image(image_id)
        if record is None:
            record = ImageAdjustments(image_id=image_id, version=1, values=dict(ADJUSTMENT_DEFAULTS))
            await self.adjustments.add(record)
            await self.session.commit()
        return record

    async def update_adjustments(
        self, studio_id: uuid.UUID, image_id: uuid.UUID, payload: UpdateAdjustmentsRequest
    ) -> ImageAdjustments:
        image = await self._get_owned_image(studio_id, image_id)
        record = await self.get_or_create_adjustments(studio_id, image_id)

        await self.history.add(
            ImageAdjustmentHistory(
                image_id=image_id,
                version=record.version,
                values=dict(record.values),
                created_at=datetime.now(timezone.utc),
            )
        )

        updates = payload.model_dump(exclude_unset=True)
        merged = {**record.values, **{to_camel(k): v for k, v in updates.items()}}
        record.values = merged
        record.version += 1
        image.edited = True

        await self.session.commit()
        return record

    @staticmethod
    def to_out(record: ImageAdjustments) -> AdjustmentsOut:
        return AdjustmentsOut(
            image_id=str(record.image_id),
            version=record.version,
            updated_at=record.updated_at,
            **record.values,
        )

    async def list_retouch_layers(self, studio_id: uuid.UUID, image_id: uuid.UUID) -> list[RetouchLayer]:
        await self._get_owned_image(studio_id, image_id)
        return await self.retouch_layers.list_by_image(image_id)

    async def start_retouch_job(self, studio_id: uuid.UUID, image_id: uuid.UUID, tool: str):
        await self._get_owned_image(studio_id, image_id)
        job_type = RETOUCH_TOOL_TO_JOB_TYPE.get(tool)
        if job_type is None:
            raise InvalidRetouchToolError(tool)

        job = await AIJobService(self.session).create_job(studio_id, job_type, image_id=image_id)
        return job, tool
