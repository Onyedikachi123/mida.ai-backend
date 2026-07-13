from app.common.exceptions import NotFoundError


class LutNotFoundError(NotFoundError):
    code = "LUT_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("LUT not found")
