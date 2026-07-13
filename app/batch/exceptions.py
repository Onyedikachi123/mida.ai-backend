from app.common.exceptions import APIException


class InvalidBatchTargetError(APIException):
    code = "INVALID_BATCH_TARGET"

    def __init__(self, target_type: str) -> None:
        super().__init__(f"'{target_type}' is not a supported batch target type")
