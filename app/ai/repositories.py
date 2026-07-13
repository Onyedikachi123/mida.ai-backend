import uuid

from sqlalchemy import or_, select

from app.ai.models import AIJob
from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor


class AIJobRepository(BaseRepository[AIJob]):
    model = AIJob

    async def list_jobs(
        self,
        studio_id: uuid.UUID,
        *,
        project_id: uuid.UUID | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> Page:
        stmt = select(AIJob).where(AIJob.studio_id == studio_id)
        if project_id is not None:
            stmt = stmt.where(AIJob.project_id == project_id)

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    AIJob.created_at < cursor_value,
                    (AIJob.created_at == cursor_value) & (AIJob.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(AIJob.created_at.desc(), AIJob.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].created_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)
