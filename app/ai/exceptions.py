from app.common.exceptions import NotFoundError


class JobNotFoundError(NotFoundError):
    code = "JOB_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Job not found")
