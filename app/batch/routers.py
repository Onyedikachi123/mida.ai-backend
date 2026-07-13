from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, require_role
from app.batch.schemas import BatchApplyRequest
from app.batch.services import BatchService
from app.common.envelope import SuccessEnvelope, success
from app.common.schema_utils import CamelModel, UUIDStr
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(prefix="/batch", tags=["batch"])


class BatchJobAccepted(CamelModel):
    job_id: UUIDStr
    status: str
    image_count: int


@router.post(
    "/apply",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SuccessEnvelope[BatchJobAccepted],
    summary="Apply a preset/LUT/action across many images",
)
async def apply_batch(
    payload: BatchApplyRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    from app.batch.tasks import run_batch_apply_task

    job = await BatchService(session).start_batch_apply(context.studio_id, payload)
    run_batch_apply_task.delay(str(job.id), payload.target_type.value, payload.target_id)
    return success(
        BatchJobAccepted(job_id=str(job.id), status=job.status.value, image_count=len(job.input_image_ids)).dump(),
        message="Batch job started",
    )
