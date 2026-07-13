import uuid

from sqlalchemy import or_, select

from app.common.base_repository import BaseRepository
from app.common.pagination import Page, decode_cursor, encode_cursor
from app.projects.models import Project, ProjectStatus, ProjectType


class ProjectRepository(BaseRepository[Project]):
    model = Project

    async def list_projects(
        self,
        studio_id: uuid.UUID,
        *,
        status_filter: ProjectStatus | None = None,
        type_filter: ProjectType | None = None,
        q: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> Page:
        stmt = select(Project).where(Project.studio_id == studio_id, Project.deleted_at.is_(None))

        if status_filter is not None:
            stmt = stmt.where(Project.status == status_filter)
        if type_filter is not None:
            stmt = stmt.where(Project.type == type_filter)
        if q:
            like = f"%{q}%"
            stmt = stmt.where(or_(Project.name.ilike(like), Project.client.ilike(like)))

        if cursor:
            cursor_value, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Project.updated_at < cursor_value,
                    (Project.updated_at == cursor_value) & (Project.id < uuid.UUID(cursor_id)),
                )
            )

        stmt = stmt.order_by(Project.updated_at.desc(), Project.id.desc()).limit(limit + 1)
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())

        has_more = len(items) > limit
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].updated_at, str(items[-1].id)) if has_more and items else None
        return Page(items=items, has_more=has_more, next_cursor=next_cursor)
