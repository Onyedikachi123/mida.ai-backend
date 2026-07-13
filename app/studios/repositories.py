from app.common.base_repository import BaseRepository
from app.studios.models import Studio


class StudioRepository(BaseRepository[Studio]):
    model = Studio
