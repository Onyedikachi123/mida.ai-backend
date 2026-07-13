import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import PhotoshopAction
from app.actions.schemas import CreatePhotoshopActionRequest, PhotoshopActionOut, UpdatePhotoshopActionRequest
from app.actions.services import PhotoshopActionService
from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(prefix="/actions", tags=["actions"])


def _to_out(action: PhotoshopAction) -> dict:
    return PhotoshopActionOut(
        id=str(action.id),
        name=action.name,
        category=action.category,
        steps=action.steps,
        compatible_versions=action.compatible_versions,
        run_count=action.run_count,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[PhotoshopActionOut]], summary="List Photoshop actions")
async def list_actions(
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = PhotoshopActionService(session)
    page = await service.list_actions(context.studio_id, cursor=params.cursor, limit=params.limit)
    data = [_to_out(action) for action in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/{action_id}", response_model=SuccessEnvelope[PhotoshopActionOut], summary="Get a Photoshop action")
async def get_action(
    action_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    action = await PhotoshopActionService(session).get_action(context.studio_id, action_id)
    return success(_to_out(action))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope[PhotoshopActionOut], summary="Create a Photoshop action")
async def create_action(
    payload: CreatePhotoshopActionRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    action = await PhotoshopActionService(session).create_action(context.studio_id, payload, context.user.id)
    return success(_to_out(action), message="Photoshop action created")


@router.patch("/{action_id}", response_model=SuccessEnvelope[PhotoshopActionOut], summary="Update a Photoshop action")
async def update_action(
    action_id: uuid.UUID,
    payload: UpdatePhotoshopActionRequest,
    context: AuthContext = Depends(require_role(Role.EDITOR)),
    session: AsyncSession = Depends(get_db_session),
):
    action = await PhotoshopActionService(session).update_action(context.studio_id, action_id, payload, context.user.id)
    return success(_to_out(action), message="Photoshop action updated")


@router.delete("/{action_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a Photoshop action")
async def delete_action(
    action_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await PhotoshopActionService(session).delete_action(context.studio_id, action_id, context.user.id)
