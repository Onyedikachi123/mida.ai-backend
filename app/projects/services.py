import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.services import AuditService
from app.auth.repositories import UserRepository
from app.common.pagination import Page
from app.projects.exceptions import ProjectNotFoundError
from app.projects.models import Project, ProjectStatus, ProjectType
from app.projects.repositories import ProjectRepository
from app.projects.schemas import CreateProjectRequest, UpdateProjectRequest
from app.teams.repositories import StudioMemberRepository


class ProjectService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.projects = ProjectRepository(session)
        self.members = StudioMemberRepository(session)
        self.users = UserRepository(session)

    async def list_projects(
        self,
        studio_id: uuid.UUID,
        *,
        status_filter: ProjectStatus | None,
        type_filter: ProjectType | None,
        q: str | None,
        cursor: str | None,
        limit: int,
    ) -> Page:
        return await self.projects.list_projects(
            studio_id, status_filter=status_filter, type_filter=type_filter, q=q, cursor=cursor, limit=limit
        )

    async def get_project(self, studio_id: uuid.UUID, project_id: uuid.UUID) -> Project:
        project = await self.projects.get_by_id(project_id)
        if project is None or project.studio_id != studio_id or project.deleted_at is not None:
            raise ProjectNotFoundError()
        return project

    async def create_project(
        self, studio_id: uuid.UUID, payload: CreateProjectRequest, actor_user_id: uuid.UUID | None = None
    ) -> Project:
        project = Project(
            studio_id=studio_id,
            name=payload.name,
            client=payload.client,
            type=payload.type,
            location=payload.location,
            shoot_date=payload.shoot_date,
            status=ProjectStatus.IMPORTING,
            image_count=0,
            pick_count=0,
            cover_image_id=None,
            studio_member_ids=payload.studio_member_ids,
        )
        await self.projects.add(project)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "project.created", "project", project.id)
        return project

    async def update_project(
        self, studio_id: uuid.UUID, project_id: uuid.UUID, payload: UpdateProjectRequest, actor_user_id: uuid.UUID | None = None
    ) -> Project:
        project = await self.get_project(studio_id, project_id)
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if field in {"preset_id", "cover_image_id"} and value is not None:
                value = uuid.UUID(value)
            setattr(project, field, value)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "project.updated", "project", project.id)
        return project

    async def delete_project(self, studio_id: uuid.UUID, project_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        project = await self.get_project(studio_id, project_id)
        project.deleted_at = datetime.now(timezone.utc)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "project.deleted", "project", project.id)

    async def resolve_member_names(self, studio_member_ids: list[str]) -> list[str]:
        names: list[str] = []
        for raw_id in studio_member_ids:
            member = await self.members.get_by_id(uuid.UUID(raw_id))
            if member is None:
                continue
            if member.user_id:
                user = await self.users.get_by_id(member.user_id)
                names.append(user.full_name if user else (member.invited_email or "Unknown"))
            else:
                names.append((member.invited_email or "Unknown").split("@")[0])
        return names
