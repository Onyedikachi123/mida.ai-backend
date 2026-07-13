import uuid

from sqlalchemy import select

from app.common.base_repository import BaseRepository
from app.galleries.models import Gallery


class GalleryRepository(BaseRepository[Gallery]):
    model = Gallery

    async def list_by_project(self, project_id: uuid.UUID) -> list[Gallery]:
        result = await self.session.execute(
            select(Gallery).where(Gallery.project_id == project_id).order_by(Gallery.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_token(self, token: str) -> Gallery | None:
        result = await self.session.execute(select(Gallery).where(Gallery.token == token))
        return result.scalar_one_or_none()
