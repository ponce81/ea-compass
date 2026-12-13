"""API models for capabilities – translated from the `Capabilities` entry in src/data/schema.js."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Importance(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


CapabilityLevel = Literal[1, 2]
Maturity = Annotated[int, Field(ge=1, le=5, description="1 = initial ... 5 = optimised")]
Name = Annotated[str, Field(min_length=1, max_length=200)]
CapabilityId = Annotated[str, Field(min_length=1, max_length=20, examples="C1.2")]


class CapabilityBase(BaseModel):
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


class CapabilityCreate(CapabilityBase):
    """Body of POST. Whitout an id the server generates one."""

    model_config = ConfigDict(extra="forbid")

    id: CapabilityId | None = None


class CapabilityUpdate(BaseModel):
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


class CapabilityRead(CapabilityBase):
    """What the API returns: everything the client sent, plus server-owned fields."""

    model_config = ConfigDict(from_attributes=True)

    id: CapabilityId
    tenant_id: str
    updated_at: datetime
