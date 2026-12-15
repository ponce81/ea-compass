"""API models for capabilities – translated from the `Capabilities` entry in src/data/schema.js."""

import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, ConfigDict, Field, model_validator

from app.schemas.base import ApiModel


class Importance(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


CAPABILITY_ID_PATTERN = re.compile(r"C\d+(\.\d+)*")


def normalise_capability_id(value: str) -> str:
    value = value.upper()
    if not CAPABILITY_ID_PATTERN.fullmatch(value):
        raise ValueError("must look like C1 or C1.2")
    return value


CapabilityLevel = Literal[1, 2]
Maturity = Annotated[int, Field(ge=1, le=5, description="1 = initial ... 5 = optimised")]
Name = Annotated[str, Field(min_length=1, max_length=200)]
CapabilityId = Annotated[
    str,
    Field(min_length=1, max_length=20, examples=["C1.2"]),
    AfterValidator(normalise_capability_id),
]


class CapabilityBase(ApiModel):
    """Fields a client may send. Defaults match `defaults` in schema.js"""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: Name
    level: CapabilityLevel = 2
    parent_id: CapabilityId | None = None
    maturity: Maturity = 3
    target_maturity: Maturity = 3
    importance: Importance = Importance.MEDIUM
    owner: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def check_level_and_parent(self) -> Self:
        if self.level == 1 and self.parent_id is not None:
            raise ValueError("a level-1 capability cannot have a parent")
        if self.level == 2 and self.parent_id is None:
            raise ValueError("a level-2 capability needs a parent (parentId)")
        return self


class CapabilityCreate(CapabilityBase):
    """Body of POST. Whitout an id the server generates one."""

    model_config = ConfigDict(extra="forbid")

    id: CapabilityId | None = None

    @model_validator(mode="after")
    def check_not_its_own_parent(self) -> Self:
        if self.id is not None and self.id == self.parent_id:
            raise ValueError("a capability cannot be its own parent")
        return self


class CapabilityUpdate(ApiModel):
    """Body of PATCH: every field optional, only the fields sent are changed."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Name | None = None
    level: CapabilityLevel | None = None
    parent_id: CapabilityId | None = None
    maturity: Maturity | None = None
    target_maturity: Maturity | None = None
    importance: Importance | None = None
    owner: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def check_no_null_for_required_fields(self) -> Self:
        nullable = {"parent_id"}
        sent_as_null = [
            name for name in self.model_fields_set - nullable if getattr(self, name) is None
        ]
        if sent_as_null:
            raise ValueError(f"cannot be null: {', '.join(sorted(sent_as_null))}")
        return self


class CapabilityRead(CapabilityBase):
    """What the API returns: everything the client sent, plus server-owned fields."""

    model_config = ConfigDict(from_attributes=True)

    id: CapabilityId
    tenant_id: str
    updated_at: datetime
