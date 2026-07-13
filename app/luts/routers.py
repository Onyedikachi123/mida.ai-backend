import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.luts.models import LutItem
from app.luts.schemas import CreateLutRequest, LutOut, UpdateLutRequest
from app.luts.services import LutService
from app.teams.roles import Role

router = APIRouter(prefix="/luts", tags=["luts"])


def _to_out(lut: LutItem) -> dict:
    return LutOut(
        id=str(lut.id),
        name=lut.name,
        intensity=lut.intensity,
        mood=lut.mood,
        cover_seed=lut.cover_seed,
        file_format=lut.file_format,
        usage_count=lut.usage_count,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[LutOut]], summary="List LUTs")
async def list_luts(
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = LutService(session)
    page = await service.list_luts(context.studio_id, cursor=params.cursor, limit=params.limit)
    data = [_to_out(lut) for lut in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/{lut_id}", response_model=SuccessEnvelope[LutOut], summary="Get a LUT")
async def get_lut(
    lut_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    lut = await LutService(session).get_lut(context.studio_id, lut_id)
    return success(_to_out(lut))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope[LutOut], summary="Create a LUT")
async def create_lut(
    payload: CreateLutRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    lut = await LutService(session).create_lut(context.studio_id, payload, context.user.id)
    return success(_to_out(lut), message="LUT created")


@router.patch("/{lut_id}", response_model=SuccessEnvelope[LutOut], summary="Update a LUT")
async def update_lut(
    lut_id: uuid.UUID,
    payload: UpdateLutRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    lut = await LutService(session).update_lut(context.studio_id, lut_id, payload, context.user.id)
    return success(_to_out(lut), message="LUT updated")


@router.delete("/{lut_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a LUT")
async def delete_lut(
    lut_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await LutService(session).delete_lut(context.studio_id, lut_id, context.user.id)
