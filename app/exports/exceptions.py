from app.common.exceptions import NotFoundError


class ExportJobNotFoundError(NotFoundError):
    code = "EXPORT_JOB_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Export job not found")
