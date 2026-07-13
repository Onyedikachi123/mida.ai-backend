from app.common.exceptions import NotFoundError


class GalleryNotFoundError(NotFoundError):
    code = "GALLERY_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Gallery not found")
