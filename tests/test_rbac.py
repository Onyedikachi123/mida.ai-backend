import uuid

import pytest

from app.auth.dependencies import AuthContext, require_role
from app.auth.models import User
from app.common.exceptions import ForbiddenError
from app.teams.roles import ROLE_RANK, Role, role_at_least


def test_role_rank_ordering():
    assert ROLE_RANK[Role.VIEWER] < ROLE_RANK[Role.EDITOR] < ROLE_RANK[Role.ADMIN] < ROLE_RANK[Role.OWNER]


@pytest.mark.parametrize(
    "role,minimum,expected",
    [
        (Role.OWNER, Role.VIEWER, True),
        (Role.VIEWER, Role.OWNER, False),
        (Role.EDITOR, Role.EDITOR, True),
        (Role.ADMIN, Role.EDITOR, True),
        (Role.VIEWER, Role.EDITOR, False),
    ],
)
def test_role_at_least(role, minimum, expected):
    assert role_at_least(role, minimum) is expected


def _fake_user() -> User:
    return User(
        id=uuid.uuid4(),
        email="viewer@example.com",
        hashed_password="x",
        full_name="Viewer Person",
        avatar_seed="avatar-1",
        is_active=True,
        is_verified=True,
    )


async def test_require_role_rejects_insufficient_role():
    context = AuthContext(user=_fake_user(), studio_id=uuid.uuid4(), role=Role.VIEWER)
    dependency = require_role(Role.EDITOR)

    with pytest.raises(ForbiddenError):
        await dependency(context=context)


async def test_require_role_allows_sufficient_role():
    context = AuthContext(user=_fake_user(), studio_id=uuid.uuid4(), role=Role.ADMIN)
    dependency = require_role(Role.EDITOR)

    result = await dependency(context=context)
    assert result is context
