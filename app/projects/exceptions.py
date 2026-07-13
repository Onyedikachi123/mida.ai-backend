from app.common.exceptions import NotFoundError


class ProjectNotFoundError(NotFoundError):
    code = "PROJECT_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Project not found")
