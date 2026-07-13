import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.models import JobType
from app.ai.schemas import AIJobOut, CullRequest, JobAccepted
from app.ai.services import AIJobService
from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(tags=["ai"])


@router.post(
    "/ai/cull",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SuccessEnvelope[JobAccepted],
    summary="Start an AI culling job",
)
async def start_culling_job(
    payload: CullRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    from app.ai.tasks import run_ai_culling_task

    job = await AIJobService(session).create_job(
        context.studio_id,
        JobType.CULL,
        project_id=uuid.UUID(payload.project_id),
        input_image_ids=payload.image_ids,
    )
    run_ai_culling_task.delay(str(job.id))
    return success(JobAccepted(job_id=str(job.id), status=job.status).dump())


@router.get("/ai/jobs", response_model=SuccessEnvelope[list[AIJobOut]], summary="List AI jobs")
async def list_ai_jobs(
    project_id: uuid.UUID | None = Query(None, alias="projectId"),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = AIJobService(session)
    page = await service.list_jobs(context.studio_id, project_id, cursor=params.cursor, limit=params.limit)
    data = [service.to_out(job).dump() for job in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/ai/jobs/{job_id}", response_model=SuccessEnvelope[AIJobOut], summary="Get an AI job's status")
async def get_ai_job(
    job_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = AIJobService(session)
    job = await service.get_job(context.studio_id, job_id)
    return success(service.to_out(job).dump())


@router.get("/jobs/{job_id}", response_model=SuccessEnvelope[AIJobOut], summary="Get a job's status (alias for /ai/jobs/{id})")
async def get_job_alias(
    job_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    return await get_ai_job(job_id, context, session)
