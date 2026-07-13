from app.common.schema_utils import CamelModel, UUIDStr


class StudioOut(CamelModel):
    id: UUIDStr
    name: str
    plan: str
    image_credits_remaining: int
