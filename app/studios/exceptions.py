from app.common.exceptions import NotFoundError


class StudioNotFoundError(NotFoundError):
    code = "STUDIO_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Studio not found")
