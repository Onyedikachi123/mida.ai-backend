from app.common.exceptions import NotFoundError


class PresetNotFoundError(NotFoundError):
    code = "PRESET_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Preset not found")
