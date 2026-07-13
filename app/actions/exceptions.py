from app.common.exceptions import NotFoundError


class PhotoshopActionNotFoundError(NotFoundError):
    code = "PHOTOSHOP_ACTION_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Photoshop action not found")
