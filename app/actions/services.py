import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.exceptions import PhotoshopActionNotFoundError
from app.actions.models import PhotoshopAction
from app.actions.repositories import PhotoshopActionRepository
from app.actions.schemas import CreatePhotoshopActionRequest, UpdatePhotoshopActionRequest
from app.audit.services import AuditService
from app.common.pagination import Page


class PhotoshopActionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.actions = PhotoshopActionRepository(session)

    async def list_actions(self, studio_id: uuid.UUID, *, cursor: str | None, limit: int) -> Page:
        return await self.actions.list_actions(studio_id, cursor=cursor, limit=limit)

    async def get_action(self, studio_id: uuid.UUID, action_id: uuid.UUID) -> PhotoshopAction:
        action = await self.actions.get_by_id(action_id)
        if action is None or action.studio_id != studio_id:
            raise PhotoshopActionNotFoundError()
        return action

    async def create_action(
        self, studio_id: uuid.UUID, payload: CreatePhotoshopActionRequest, actor_user_id: uuid.UUID | None = None
    ) -> PhotoshopAction:
        action = PhotoshopAction(
            studio_id=studio_id,
            name=payload.name,
            category=payload.category,
            steps=payload.steps,
            compatible_versions=payload.compatible_versions,
            run_count=0,
        )
        await self.actions.add(action)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "action.created", "photoshop_action", action.id)
        return action

    async def update_action(
        self,
        studio_id: uuid.UUID,
        action_id: uuid.UUID,
        payload: UpdatePhotoshopActionRequest,
        actor_user_id: uuid.UUID | None = None,
    ) -> PhotoshopAction:
        action = await self.get_action(studio_id, action_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(action, field, value)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "action.updated", "photoshop_action", action.id)
        return action

    async def delete_action(self, studio_id: uuid.UUID, action_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        action = await self.get_action(studio_id, action_id)
        await self.actions.delete(action)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "action.deleted", "photoshop_action", action_id)

    async def increment_run_count(self, action_id: uuid.UUID) -> None:
        action = await self.actions.get_by_id(action_id)
        if action is not None:
            action.run_count += 1
            await self.session.commit()
