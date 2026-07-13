import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.common.schema_utils import CamelModel, UUIDStr
from app.infrastructure.database import get_db_session
from app.presets.models import Preset, PresetCategory
from app.presets.schemas import CreatePresetRequest, GeneratePresetRequest, PresetOut, UpdatePresetRequest
from app.presets.services import PresetService
from app.teams.roles import Role

router = APIRouter(prefix="/presets", tags=["presets"])


def _to_out(preset: Preset) -> dict:
    return PresetOut(
        id=str(preset.id),
        name=preset.name,
        category=preset.category,
        description=preset.description,
        cover_seed=preset.cover_seed,
        adjustments=preset.adjustments,
        usage_count=preset.usage_count,
        is_ai_generated=preset.is_ai_generated,
        created_at=preset.created_at,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[PresetOut]], summary="List presets")
async def list_presets(
    category: PresetCategory | None = Query(None),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = PresetService(session)
    page = await service.list_presets(context.studio_id, category=category, cursor=params.cursor, limit=params.limit)
    data = [_to_out(preset) for preset in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/{preset_id}", response_model=SuccessEnvelope[PresetOut], summary="Get a preset")
async def get_preset(
    preset_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    preset = await PresetService(session).get_preset(context.studio_id, preset_id)
    return success(_to_out(preset))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope[PresetOut], summary="Create a preset")
async def create_preset(
    payload: CreatePresetRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    preset = await PresetService(session).create_preset(context.studio_id, payload, context.user.id)
    return success(_to_out(preset), message="Preset created")


@router.patch("/{preset_id}", response_model=SuccessEnvelope[PresetOut], summary="Update a preset")
async def update_preset(
    preset_id: uuid.UUID,
    payload: UpdatePresetRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    preset = await PresetService(session).update_preset(context.studio_id, preset_id, payload, context.user.id)
    return success(_to_out(preset), message="Preset updated")


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a preset")
async def delete_preset(
    preset_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await PresetService(session).delete_preset(context.studio_id, preset_id, context.user.id)


class GenerateJobAccepted(CamelModel):
    job_id: UUIDStr
    status: str


@router.post(
    "/generate", status_code=status.HTTP_202_ACCEPTED, response_model=SuccessEnvelope[GenerateJobAccepted], summary="Start AI style-generation for a new preset"
)
async def generate_preset(
    payload: GeneratePresetRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    from app.presets.tasks import run_generate_preset_task

    job = await PresetService(session).start_generate_job(context.studio_id, payload)
    run_generate_preset_task.delay(str(job.id), payload.name, payload.category.value, payload.description)
    return success(GenerateJobAccepted(job_id=str(job.id), status=job.status.value).dump())
