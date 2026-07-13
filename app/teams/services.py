import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.services import AuditService
from app.auth.models import User
from app.auth.repositories import UserRepository
from app.notifications.models import NotificationKind
from app.notifications.services import NotificationService
from app.teams.exceptions import AlreadyInvitedError, CannotRemoveOwnerError, MemberNotFoundError
from app.teams.models import StudioMember
from app.teams.repositories import StudioMemberRepository
from app.teams.roles import MemberStatus, Role


class TeamService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.members = StudioMemberRepository(session)
        self.users = UserRepository(session)

    async def list_members(self, studio_id: uuid.UUID) -> list[tuple[StudioMember, User | None]]:
        members = await self.members.list_by_studio(studio_id)
        results: list[tuple[StudioMember, User | None]] = []
        for member in members:
            user = await self.users.get_by_id(member.user_id) if member.user_id else None
            results.append((member, user))
        return results

    async def invite_member(self, studio_id: uuid.UUID, inviter_user_id: uuid.UUID, email: str, role: Role) -> StudioMember:
        existing_invite = await self.members.get_pending_invite_by_email(studio_id, email)
        if existing_invite is not None:
            raise AlreadyInvitedError()

        existing_user = await self.users.get_by_email(email)
        member = StudioMember(
            studio_id=studio_id,
            user_id=existing_user.id if existing_user else None,
            invited_email=email.lower(),
            role=role,
            status=MemberStatus.INVITED,
            invited_by_user_id=inviter_user_id,
        )
        await self.members.add(member)
        await self.session.commit()
        await AuditService(self.session).log(
            studio_id, inviter_user_id, "team.member_invited", "studio_member", member.id, metadata={"email": email, "role": role.value}
        )
        return member

    async def accept_invite(self, studio_id: uuid.UUID, user: User) -> StudioMember:
        invite = await self.members.get_pending_invite_by_email(studio_id, user.email)
        if invite is None:
            raise MemberNotFoundError()
        invite.user_id = user.id
        invite.status = MemberStatus.ACTIVE
        invite.last_active_at = datetime.now(timezone.utc)
        await self.session.commit()
        await NotificationService(self.session).notify(
            studio_id, NotificationKind.TEAM_INVITE, "Team member joined", "An editor accepted your workspace invitation."
        )
        return invite

    async def update_role(self, studio_id: uuid.UUID, member_id: uuid.UUID, role: Role, actor_user_id: uuid.UUID | None = None) -> StudioMember:
        member = await self.members.get_by_id(member_id)
        if member is None or member.studio_id != studio_id:
            raise MemberNotFoundError()
        if member.role == Role.OWNER:
            raise CannotRemoveOwnerError()
        member.role = role
        await self.session.commit()
        await AuditService(self.session).log(
            studio_id, actor_user_id, "team.role_changed", "studio_member", member.id, metadata={"role": role.value}
        )
        return member

    async def remove_member(self, studio_id: uuid.UUID, member_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        member = await self.members.get_by_id(member_id)
        if member is None or member.studio_id != studio_id:
            raise MemberNotFoundError()
        if member.role == Role.OWNER:
            raise CannotRemoveOwnerError()
        await self.members.delete(member)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "team.member_removed", "studio_member", member_id)
