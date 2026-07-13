from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context
from app.common.envelope import SuccessEnvelope, success
from app.infrastructure.database import get_db_session
from app.studios.exceptions import StudioNotFoundError
from app.studios.repositories import StudioRepository
from app.studios.schemas import StudioOut

router = APIRouter(prefix="/studios", tags=["studios"])


@router.get("/me", response_model=SuccessEnvelope[StudioOut], summary="Get the current studio")
async def get_current_studio(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    studio = await StudioRepository(session).get_by_id(context.studio_id)
    if studio is None:
        raise StudioNotFoundError()
    return success(StudioOut.model_validate(studio).dump())
