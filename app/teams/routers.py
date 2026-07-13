import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, get_current_user, require_role
from app.auth.models import User
from app.common.envelope import SuccessEnvelope, success
from app.infrastructure.database import get_db_session
from app.teams.roles import Role
from app.teams.schemas import InviteMemberRequest, TeamMemberOut, UpdateRoleRequest
from app.teams.services import TeamService

router = APIRouter(prefix="/teams", tags=["teams"])


def _to_out(member, user: User | None) -> dict:
    if user is not None:
        name = user.full_name
        email = user.email
        avatar_seed = user.avatar_seed
    else:
        name = (member.invited_email or "").split("@")[0]
        email = member.invited_email or ""
        avatar_seed = f"avatar-{member.id}"
    return TeamMemberOut(
        id=str(member.id),
        name=name,
        email=email,
        role=member.role,
        avatar_seed=avatar_seed,
        status=member.status,
        last_active=member.last_active_at,
    ).dump()


@router.get("", response_model=SuccessEnvelope[list[TeamMemberOut]], summary="List studio team members")
async def list_members(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    members = await TeamService(session).list_members(context.studio_id)
    return success([_to_out(member, user) for member, user in members])


@router.post(
    "/invite",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessEnvelope[TeamMemberOut],
    summary="Invite a new team member by email",
)
async def invite_member(
    payload: InviteMemberRequest,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    member = await TeamService(session).invite_member(context.studio_id, context.user.id, payload.email, payload.role)
    return success(_to_out(member, None), message="Invite sent")


@router.post("/{studio_id}/accept", response_model=SuccessEnvelope[TeamMemberOut], summary="Accept a pending team invite")
async def accept_invite(
    studio_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    member = await TeamService(session).accept_invite(studio_id, user)
    return success(_to_out(member, user), message="You have joined the studio")


@router.patch("/{member_id}/role", response_model=SuccessEnvelope[TeamMemberOut], summary="Change a member's role")
async def update_role(
    member_id: uuid.UUID,
    payload: UpdateRoleRequest,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    service = TeamService(session)
    member = await service.update_role(context.studio_id, member_id, payload.role, context.user.id)
    user = await service.users.get_by_id(member.user_id) if member.user_id else None
    return success(_to_out(member, user), message="Role updated")


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a team member")
async def remove_member(
    member_id: uuid.UUID,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    await TeamService(session).remove_member(context.studio_id, member_id, context.user.id)
