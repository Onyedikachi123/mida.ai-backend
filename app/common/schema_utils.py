from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict


def _stringify(value: object) -> object:
    if value is None:
        return None
    return str(value)


# Use for any schema field sourced from a SQLAlchemy UUID column (id / foreign
# keys) so ORM objects serialize to plain strings over the wire, matching the
# frontend's `id: string` contract, without every schema hand-rolling a validator.
UUIDStr = Annotated[str, BeforeValidator(_stringify)]


def to_camel(snake: str) -> str:
    first, *rest = snake.split("_")
    return first + "".join(part.title() for part in rest)


class CamelModel(BaseModel):
    """Base for every response/request schema. Python fields stay snake_case;
    JSON over the wire is camelCase, matching the frontend's `lib/types.ts`
    field names exactly (e.g. `imageCount`, `coverImageId`, `avatarSeed`)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    def dump(self, **kwargs) -> dict:
        return self.model_dump(by_alias=True, **kwargs)
