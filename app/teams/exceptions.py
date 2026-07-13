from app.common.exceptions import ConflictError, NotFoundError


class MemberNotFoundError(NotFoundError):
    code = "MEMBER_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("Team member not found")


class AlreadyInvitedError(ConflictError):
    code = "ALREADY_INVITED"

    def __init__(self) -> None:
        super().__init__("This email already has a pending invite for this studio")


class CannotRemoveOwnerError(ConflictError):
    code = "CANNOT_REMOVE_OWNER"

    def __init__(self) -> None:
        super().__init__("The studio owner cannot be removed")
