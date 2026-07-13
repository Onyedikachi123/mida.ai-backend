import uuid

from sqlalchemy import or_, select

from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor
from app.images.models import CullFlag, Face, Image, ImportFile, ImportSession


class ImageRepository(BaseRepository[Image]):
    model = Image

    async def list_by_project(
        self,
        project_id: uuid.UUID,
        *,
        cull_flag: CullFlag | None = None,
        recommended: bool | None = None,
        is_duplicate: bool | None = None,
        is_blurry: bool | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> Page:
        stmt = select(Image).where(Image.project_id == project_id)
        if cull_flag is not None:
            stmt = stmt.where(Image.cull_flag == cull_flag)
        if recommended is not None:
            stmt = stmt.where(Image.recommended == recommended)
        if is_duplicate is not None:
            stmt = stmt.where(Image.is_duplicate == is_duplicate)
        if is_blurry is not None:
            stmt = stmt.where(Image.is_blurry == is_blurry)

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Image.taken_at < cursor_value,
                    (Image.taken_at == cursor_value) & (Image.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(Image.taken_at.desc(), Image.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].taken_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)

    async def get_all_ids_by_project(self, project_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.session.execute(select(Image.id).where(Image.project_id == project_id))
        return list(result.scalars().all())

    async def find_by_checksum(self, project_id: uuid.UUID, checksum: str) -> Image | None:
        result = await self.session.execute(
            select(Image).where(Image.project_id == project_id, Image.checksum_sha256 == checksum)
        )
        return result.scalars().first()

    async def get_many(self, image_ids: list[uuid.UUID]) -> list[Image]:
        if not image_ids:
            return []
        result = await self.session.execute(select(Image).where(Image.id.in_(image_ids)))
        return list(result.scalars().all())


class FaceRepository(BaseRepository[Face]):
    model = Face

    async def list_by_image(self, image_id: uuid.UUID) -> list[Face]:
        result = await self.session.execute(select(Face).where(Face.image_id == image_id))
        return list(result.scalars().all())

    async def list_by_images(self, image_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Face]]:
        if not image_ids:
            return {}
        result = await self.session.execute(select(Face).where(Face.image_id.in_(image_ids)))
        grouped: dict[uuid.UUID, list[Face]] = {}
        for face in result.scalars().all():
            grouped.setdefault(face.image_id, []).append(face)
        return grouped


class ImportSessionRepository(BaseRepository[ImportSession]):
    model = ImportSession


class ImportFileRepository(BaseRepository[ImportFile]):
    model = ImportFile

    async def list_by_session(self, session_id: uuid.UUID) -> list[ImportFile]:
        result = await self.session.execute(select(ImportFile).where(ImportFile.session_id == session_id))
        return list(result.scalars().all())
