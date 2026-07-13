from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.schemas import AdminOverviewOut, QueueStatusOut
from app.admin.services import AdminService
from app.auth.dependencies import AuthContext, require_role
from app.common.envelope import SuccessEnvelope, success
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=SuccessEnvelope[AdminOverviewOut], summary="Get studio administration overview")
async def get_admin_overview(
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    overview = await AdminService(session).get_overview(context.studio_id)
    return success(overview.dump())


@router.get("/queue", response_model=SuccessEnvelope[QueueStatusOut], summary="Get Celery worker/queue status")
async def get_queue_status(context: AuthContext = Depends(require_role(Role.ADMIN))):
    status_out = await AdminService.get_queue_status()
    return success(status_out.dump())
