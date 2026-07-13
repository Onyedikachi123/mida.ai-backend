from datetime import datetime

from pydantic import EmailStr

from app.common.schema_utils import CamelModel, UUIDStr
from app.teams.roles import MemberStatus, Role


class TeamMemberOut(CamelModel):
    id: UUIDStr
    name: str
    email: str
    role: Role
    avatar_seed: str
    status: MemberStatus
    last_active: datetime | None = None


class InviteMemberRequest(CamelModel):
    email: EmailStr
    role: Role = Role.VIEWER


class UpdateRoleRequest(CamelModel):
    role: Role
