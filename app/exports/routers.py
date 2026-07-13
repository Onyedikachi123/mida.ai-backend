import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.exports.schemas import CreateExportRequest, ExportJobOut
from app.exports.services import ExportService
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(tags=["exports"])


@router.post(
    "/projects/{project_id}/exports",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SuccessEnvelope[ExportJobOut],
    summary="Start an export job",
)
async def create_export(
    project_id: uuid.UUID,
    payload: CreateExportRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    from app.exports.tasks import run_export_task

    service = ExportService(session)
    export = await service.create_export(context.studio_id, project_id, payload.format, payload.image_ids)
    run_export_task.delay(str(export.id))
    return success((await service.to_out(export)).dump(), message="Export started")


@router.get("/exports", response_model=SuccessEnvelope[list[ExportJobOut]], summary="List export jobs")
async def list_exports(
    project_id: uuid.UUID | None = Query(None, alias="projectId"),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ExportService(session)
    page = await service.list_exports(context.studio_id, project_id=project_id, cursor=params.cursor, limit=params.limit)
    data = [(await service.to_out(export)).dump() for export in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/exports/{export_id}", response_model=SuccessEnvelope[ExportJobOut], summary="Get an export job")
async def get_export(
    export_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = ExportService(session)
    export = await service.get_export(context.studio_id, export_id)
    return success((await service.to_out(export)).dump())
