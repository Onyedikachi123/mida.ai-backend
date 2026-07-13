import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.models import AIJob, JobType
from app.ai.services import AIJobService
from app.audit.services import AuditService
from app.common.pagination import Page
from app.presets.exceptions import PresetNotFoundError
from app.presets.models import PRESET_ADJUSTMENT_DEFAULTS, Preset, PresetCategory
from app.presets.repositories import PresetRepository
from app.presets.schemas import CreatePresetRequest, GeneratePresetRequest, UpdatePresetRequest


class PresetService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.presets = PresetRepository(session)

    async def list_presets(
        self, studio_id: uuid.UUID, *, category: PresetCategory | None, cursor: str | None, limit: int
    ) -> Page:
        return await self.presets.list_presets(studio_id, category=category, cursor=cursor, limit=limit)

    async def get_preset(self, studio_id: uuid.UUID, preset_id: uuid.UUID) -> Preset:
        preset = await self.presets.get_by_id(preset_id)
        if preset is None or preset.studio_id != studio_id:
            raise PresetNotFoundError()
        return preset

    async def create_preset(self, studio_id: uuid.UUID, payload: CreatePresetRequest, actor_user_id: uuid.UUID | None = None) -> Preset:
        preset = Preset(
            studio_id=studio_id,
            name=payload.name,
            category=payload.category,
            description=payload.description,
            cover_seed=f"preset-cover-{uuid.uuid4().hex[:12]}",
            adjustments=payload.adjustments.dump(),
            usage_count=0,
            is_ai_generated=False,
        )
        await self.presets.add(preset)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "preset.created", "preset", preset.id)
        return preset

    async def update_preset(
        self, studio_id: uuid.UUID, preset_id: uuid.UUID, payload: UpdatePresetRequest, actor_user_id: uuid.UUID | None = None
    ) -> Preset:
        preset = await self.get_preset(studio_id, preset_id)
        updates = payload.model_dump(exclude_unset=True, by_alias=False)
        if "adjustments" in updates and updates["adjustments"] is not None:
            preset.adjustments = payload.adjustments.dump()
            updates.pop("adjustments")
        for field, value in updates.items():
            setattr(preset, field, value)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "preset.updated", "preset", preset.id)
        return preset

    async def delete_preset(self, studio_id: uuid.UUID, preset_id: uuid.UUID, actor_user_id: uuid.UUID | None = None) -> None:
        preset = await self.get_preset(studio_id, preset_id)
        await self.presets.delete(preset)
        await self.session.commit()
        await AuditService(self.session).log(studio_id, actor_user_id, "preset.deleted", "preset", preset_id)

    async def increment_usage(self, preset_id: uuid.UUID) -> None:
        preset = await self.presets.get_by_id(preset_id)
        if preset is not None:
            preset.usage_count += 1
            await self.session.commit()

    async def start_generate_job(self, studio_id: uuid.UUID, payload: GeneratePresetRequest) -> AIJob:
        return await AIJobService(self.session).create_job(studio_id, JobType.PRESET_GENERATE)

    @staticmethod
    def default_adjustments() -> dict:
        return dict(PRESET_ADJUSTMENT_DEFAULTS)
