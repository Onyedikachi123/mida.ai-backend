from app.common.exceptions import APIException


class InvalidRetouchToolError(APIException):
    code = "INVALID_RETOUCH_TOOL"

    def __init__(self, tool: str) -> None:
        super().__init__(f"'{tool}' is not a supported AI retouch tool")
