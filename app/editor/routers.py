import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import SuccessEnvelope, success
from app.common.schema_utils import CamelModel, UUIDStr
from app.editor.schemas import AdjustmentsOut, RetouchLayerOut, UpdateAdjustmentsRequest
from app.editor.services import EditorService
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(tags=["editor"])


class RetouchJobAccepted(CamelModel):
    job_id: UUIDStr
    status: str
    tool: str


@router.get("/images/{image_id}/adjustments", response_model=SuccessEnvelope[AdjustmentsOut], summary="Get an image's adjustments")
async def get_adjustments(
    image_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = EditorService(session)
    record = await service.get_or_create_adjustments(context.studio_id, image_id)
    return success(service.to_out(record).dump())


@router.put("/images/{image_id}/adjustments", response_model=SuccessEnvelope[AdjustmentsOut], summary="Update an image's adjustments")
async def update_adjustments(
    image_id: uuid.UUID,
    payload: UpdateAdjustmentsRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    service = EditorService(session)
    record = await service.update_adjustments(context.studio_id, image_id, payload)
    return success(service.to_out(record).dump(), message="Adjustments saved")


@router.get("/images/{image_id}/retouch-layers", response_model=SuccessEnvelope[list[RetouchLayerOut]], summary="List an image's retouch layers")
async def list_retouch_layers(
    image_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    layers = await EditorService(session).list_retouch_layers(context.studio_id, image_id)
    return success(
        [
            RetouchLayerOut(
                id=str(layer.id), job_id=str(layer.job_id), tool=layer.tool, intensity=layer.intensity,
                applied=layer.applied, created_at=layer.created_at,
            ).dump()
            for layer in layers
        ]
    )


class StartRetouchRequest(CamelModel):
    image_id: str


@router.post(
    "/ai/retouch/{tool}",
    status_code=202,
    response_model=SuccessEnvelope[RetouchJobAccepted],
    summary="Start an AI retouch job",
)
async def start_retouch(
    tool: str,
    payload: StartRetouchRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    from app.editor.tasks import run_ai_retouch_task

    service = EditorService(session)
    job, resolved_tool = await service.start_retouch_job(context.studio_id, uuid.UUID(payload.image_id), tool)
    run_ai_retouch_task.delay(str(job.id), resolved_tool)
    return success(RetouchJobAccepted(job_id=str(job.id), status=job.status.value, tool=resolved_tool).dump())
