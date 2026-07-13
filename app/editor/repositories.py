import uuid

from sqlalchemy import select

from app.common.base_repository import BaseRepository
from app.editor.models import ImageAdjustmentHistory, ImageAdjustments, RetouchLayer


class ImageAdjustmentsRepository(BaseRepository[ImageAdjustments]):
    model = ImageAdjustments

    async def get_by_image(self, image_id: uuid.UUID) -> ImageAdjustments | None:
        result = await self.session.execute(select(ImageAdjustments).where(ImageAdjustments.image_id == image_id))
        return result.scalar_one_or_none()


class ImageAdjustmentHistoryRepository(BaseRepository[ImageAdjustmentHistory]):
    model = ImageAdjustmentHistory


class RetouchLayerRepository(BaseRepository[RetouchLayer]):
    model = RetouchLayer

    async def list_by_image(self, image_id: uuid.UUID) -> list[RetouchLayer]:
        result = await self.session.execute(
            select(RetouchLayer).where(RetouchLayer.image_id == image_id).order_by(RetouchLayer.created_at.asc())
        )
        return list(result.scalars().all())
