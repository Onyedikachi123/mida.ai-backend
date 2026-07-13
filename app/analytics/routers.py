import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.schemas import AiActivityEntryOut, AnalyticsOverviewOut
from app.analytics.services import AnalyticsService
from app.auth.dependencies import AuthContext, get_current_auth_context
from app.common.envelope import SuccessEnvelope, success
from app.infrastructure.database import get_db_session

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/ai-activity", response_model=SuccessEnvelope[list[AiActivityEntryOut]], summary="Get the AI activity feed")
async def get_ai_activity(
    project_id: uuid.UUID | None = Query(None, alias="projectId"),
    limit: int = Query(50, ge=1, le=200),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    entries = await AnalyticsService(session).list_ai_activity(context.studio_id, project_id=project_id, limit=limit)
    return success([entry.dump() for entry in entries])


@router.get("/overview", response_model=SuccessEnvelope[AnalyticsOverviewOut], summary="Get aggregated studio analytics")
async def get_overview(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    overview = await AnalyticsService(session).get_overview(context.studio_id)
    return success(overview.dump())
