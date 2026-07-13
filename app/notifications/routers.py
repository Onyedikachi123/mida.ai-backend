import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.notifications.models import AppNotification
from app.notifications.schemas import NotificationOut
from app.notifications.services import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _to_out(notification: AppNotification) -> dict:
    return NotificationOut(
        id=str(notification.id),
        kind=notification.kind,
        title=notification.title,
        body=notification.body,
        created_at=notification.created_at,
        read=notification.read,
        archived=notification.archived,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[NotificationOut]], summary="List notifications")
async def list_notifications(
    unread_only: bool = Query(False, alias="unreadOnly"),
    include_archived: bool = Query(False, alias="includeArchived"),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = NotificationService(session)
    page = await service.list_notifications(
        context.studio_id, unread_only=unread_only, include_archived=include_archived, cursor=params.cursor, limit=params.limit
    )
    data = [_to_out(n) for n in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.patch("/{notification_id}/read", response_model=SuccessEnvelope[NotificationOut], summary="Mark a notification read")
async def mark_notification_read(
    notification_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    notification = await NotificationService(session).mark_read(context.studio_id, notification_id)
    return success(_to_out(notification), message="Notification marked read")


@router.post("/mark-all-read", response_model=SuccessEnvelope[dict], summary="Mark all notifications read")
async def mark_all_notifications_read(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    await NotificationService(session).mark_all_read(context.studio_id)
    return success({}, message="All notifications marked read")


@router.patch("/{notification_id}/archive", response_model=SuccessEnvelope[NotificationOut], summary="Archive a notification")
async def archive_notification(
    notification_id: uuid.UUID,
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    notification = await NotificationService(session).archive(context.studio_id, notification_id)
    return success(_to_out(notification), message="Notification archived")
