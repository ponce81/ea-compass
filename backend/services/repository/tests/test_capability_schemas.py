from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas.capability import (
    CapabilityCreate,
    CapabilityRead,
    CapabilityUpdate,
    Importance,
)


def test_create_with_only_a_name_uses_the_frontend_defaults() -> None:
    cap = CapabilityCreate(name="Customer Onboarding")

    assert cap.level == 2
    assert cap.maturity == 3
    assert cap.target_maturity == 3
    assert cap.importance is Importance.MEDIUM
    assert cap.parent_id is None
    assert cap.id is None


def test_create_accepts_a_full_level_2_capability() -> None:
    cap = CapabilityCreate(
        id="C1.1",
        name="Customer Onboarding",
        level=2,
        parent_id="C1",
        maturity=2,
        target_maturity=4,
        importance="High",
        owner="Head of Customer Service",
        description="Registering and verifying new customers across channels.",
    )

    assert cap.importance is Importance.HIGH
    assert cap.model_dump()["importance"] == "High"


def test_whitespace_is_stripped_and_an_empty_name_is_rejected() -> None:
    assert CapabilityCreate(name="  Pricing  ").name == "Pricing"

    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="   ")

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("name",)
    assert error["type"] == "string_too_short"


@pytest.mark.parametrize("maturity", [0, 6, -1])
def test_maturity_outside_1_to_5_is_rejected(maturity: int) -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Pricing", maturity=maturity)

    assert exc_info.value.errors()[0]["loc"] == ("maturity",)


@pytest.mark.parametrize(
    ("field", "value"),
    [("level", 3), ("importance", "high"), ("importance", "Critical"), ("maturity", "four")],
)
def test_values_outside_the_allowed_set_are_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        CapabilityCreate(name="Pricing", **{field: value})


def test_numeric_strings_are_converted() -> None:
    assert CapabilityCreate(name="Pricing", maturity="4").maturity == 4


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Pricing", parentId="C2")

    error = exc_info.value.errors()[0]
    assert error["loc"] == ("parentId",)
    assert error["type"] == "extra_forbidden"


def test_update_only_contains_the_fields_that_were_sent() -> None:
    assert CapabilityUpdate(maturity=4).model_dump(exclude_unset=True) == {"maturity": 4}


def test_update_can_explicitly_clear_the_parent() -> None:
    patch = CapabilityUpdate(parent_id=None)

    assert patch.model_dump(exclude_unset=True) == {"parent_id": None}


def test_read_model_is_built_from_any_object_with_attributes() -> None:
    row = SimpleNamespace(
        id="C1",
        tenant_id="acme",
        name="Customer Management",
        level=1,
        parent_id=None,
        maturity=3,
        target_maturity=3,
        importance="Medium",
        owner="Chief Customer Officer",
        description="",
        updated_at=datetime(2026, 12, 13, 9, 30, tzinfo=UTC),
    )

    cap = CapabilityRead.model_validate(row)

    assert cap.id == "C1"
    assert cap.tenant_id == "acme"
    assert cap.model_dump(mode="json")["updated_at"] == "2026-12-13T09:30:00Z"
