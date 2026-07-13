import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.projects.models import Project, ProjectStatus, ProjectType
from app.projects.schemas import CreateProjectRequest, ProjectOut, UpdateProjectRequest
from app.projects.services import ProjectService
from app.teams.roles import Role

router = APIRouter(prefix="/projects", tags=["projects"])


async def _to_out(service: ProjectService, project: Project) -> dict:
    names = await service.resolve_member_names(project.studio_member_ids)
    return ProjectOut(
        id=str(project.id),
        name=project.name,
        client=project.client,
        type=project.type,
        location=project.location,
        shoot_date=project.shoot_date,
        status=project.status,
        image_count=project.image_count,
        pick_count=project.pick_count,
        cover_image_id=str(project.cover_image_id) if project.cover_image_id else None,
        preset_id=str(project.preset_id) if project.preset_id else None,
        studio_members=names,
        updated_at=project.updated_at,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[ProjectOut]], summary="List projects")
async def list_projects(
    status_filter: ProjectStatus | None = Query(None, alias="status"),
    type_filter: ProjectType | None = Query(None, alias="type"),
    q: str | None = Query(None),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ProjectService(session)
    page = await service.list_projects(
        context.studio_id,
        status_filter=status_filter,
        type_filter=type_filter,
        q=q,
        cursor=params.cursor,
        limit=params.limit,
    )
    data = [await _to_out(service, project) for project in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/{project_id}", response_model=SuccessEnvelope[ProjectOut], summary="Get a project")
async def get_project(
    project_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ProjectService(session)
    project = await service.get_project(context.studio_id, project_id)
    return success(await _to_out(service, project))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope[ProjectOut], summary="Create a project")
async def create_project(
    payload: CreateProjectRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    service = ProjectService(session)
    project = await service.create_project(context.studio_id, payload, context.user.id)
    return success(await _to_out(service, project), message="Project created")


@router.patch("/{project_id}", response_model=SuccessEnvelope[ProjectOut], summary="Update a project")
async def update_project(
    project_id: uuid.UUID,
    payload: UpdateProjectRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    service = ProjectService(session)
    project = await service.update_project(context.studio_id, project_id, payload, context.user.id)
    return success(await _to_out(service, project), message="Project updated")


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Soft-delete a project")
async def delete_project(
    project_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await ProjectService(session).delete_project(context.studio_id, project_id, context.user.id)
