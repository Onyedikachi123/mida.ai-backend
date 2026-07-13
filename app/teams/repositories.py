import uuid

from sqlalchemy import select

from app.common.base_repository import BaseRepository
from app.teams.models import StudioMember
from app.teams.roles import MemberStatus


class StudioMemberRepository(BaseRepository[StudioMember]):
    model = StudioMember

    async def list_by_studio(self, studio_id: uuid.UUID) -> list[StudioMember]:
        result = await self.session.execute(
            select(StudioMember).where(StudioMember.studio_id == studio_id).order_by(StudioMember.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_membership(self, studio_id: uuid.UUID, user_id: uuid.UUID) -> StudioMember | None:
        result = await self.session.execute(
            select(StudioMember).where(
                StudioMember.studio_id == studio_id,
                StudioMember.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_primary_membership_for_user(self, user_id: uuid.UUID) -> StudioMember | None:
        result = await self.session.execute(
            select(StudioMember)
            .where(StudioMember.user_id == user_id, StudioMember.status == MemberStatus.ACTIVE)
            .order_by(StudioMember.created_at.asc())
        )
        return result.scalars().first()

    async def list_active_memberships_for_user(self, user_id: uuid.UUID) -> list[StudioMember]:
        result = await self.session.execute(
            select(StudioMember)
            .where(StudioMember.user_id == user_id, StudioMember.status == MemberStatus.ACTIVE)
            .order_by(StudioMember.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_pending_invite_by_email(self, studio_id: uuid.UUID, email: str) -> StudioMember | None:
        result = await self.session.execute(
            select(StudioMember).where(
                StudioMember.studio_id == studio_id,
                StudioMember.invited_email == email.lower(),
                StudioMember.status == MemberStatus.INVITED,
            )
        )
        return result.scalar_one_or_none()
