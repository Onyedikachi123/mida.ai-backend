from app.common.exceptions import APIException, NotFoundError


class PlanNotFoundError(NotFoundError):
    code = "PLAN_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Plan not found")


class InsufficientImageCreditsError(APIException):
    status_code = 402
    code = "INSUFFICIENT_IMAGE_CREDITS"

    def __init__(self) -> None:
        super().__init__("This studio has no image credits remaining — upgrade your plan to continue importing")
