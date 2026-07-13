from app.common.exceptions import APIException, NotFoundError


class ImageNotFoundError(NotFoundError):
    code = "IMAGE_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Image not found")


class ImportSessionNotFoundError(NotFoundError):
    code = "IMPORT_SESSION_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Import session not found")


class ImportSessionClosedError(APIException):
    code = "IMPORT_SESSION_CLOSED"

    def __init__(self) -> None:
        super().__init__("This import session is no longer accepting files")
