from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.schemas import AuditLogOut
from app.audit.services import AuditService
from app.auth.dependencies import AuthContext, require_role
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=SuccessEnvelope[list[AuditLogOut]], summary="List audit log entries")
async def list_audit_logs(
    entity_type: str | None = Query(None, alias="entityType"),
    action: str | None = Query(None),
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    service = AuditService(session)
    page = await service.list_logs(context.studio_id, entity_type=entity_type, action=action, cursor=params.cursor, limit=params.limit)
    data = [(await service.to_out(entry)).dump() for entry in page.items]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)
