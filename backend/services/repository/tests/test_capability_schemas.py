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


def first_error(exc_info: pytest.ExceptionInfo[ValidationError]) -> dict:
    return exc_info.value.errors()[0]


# --- Defaults and field rules (Day 6) -------------------------------------------------


def test_create_with_name_and_parent_uses_the_frontend_defaults() -> None:
    cap = CapabilityCreate(name="Customer Onboarding", parent_id="C1")

    assert cap.level == 2
    assert cap.maturity == 3
    assert cap.target_maturity == 3
    assert cap.importance is Importance.MEDIUM
    assert cap.id is None


def test_whitespace_is_stripped_and_an_empty_name_is_rejected() -> None:
    assert CapabilityCreate(name="  Finance  ", level=1).name == "Finance"

    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="   ", level=1)

    assert first_error(exc_info)["loc"] == ("name",)


@pytest.mark.parametrize("maturity", [0, 6, -1])
def test_maturity_outside_1_to_5_is_rejected(maturity: int) -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Finance", level=1, maturity=maturity)

    assert first_error(exc_info)["loc"] == ("maturity",)


@pytest.mark.parametrize(
    ("field", "value"),
    [("level", 3), ("importance", "high"), ("importance", "Critical"), ("maturity", "four")],
)
def test_values_outside_the_allowed_set_are_rejected(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        CapabilityCreate(**({"name": "Finance", "level": 1} | {field: value}))


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Finance", level=1, colour="blue")

    assert first_error(exc_info)["loc"] == ("colour",)
    assert first_error(exc_info)["type"] == "extra_forbidden"


# --- camelCase (Day 7) -----------------------------------------------------------------


def test_accepts_the_frontends_camel_case_json() -> None:
    payload = {
        "id": "C1.1",
        "name": "Customer Onboarding",
        "level": 2,
        "parentId": "C1",
        "maturity": 2,
        "targetMaturity": 4,
        "importance": "High",
    }

    cap = CapabilityCreate.model_validate(payload)

    assert cap.parent_id == "C1"
    assert cap.target_maturity == 4


def test_python_code_can_still_use_snake_case_names() -> None:
    assert CapabilityCreate(name="Pricing", parent_id="C2").parent_id == "C2"


def test_json_output_uses_camel_case() -> None:
    cap = CapabilityCreate(name="Pricing", parent_id="C2", target_maturity=4)

    data = cap.model_dump(mode="json", by_alias=True)

    assert data["parentId"] == "C2"
    assert data["targetMaturity"] == 4
    assert "parent_id" not in data


def test_python_dump_keeps_snake_case_for_internal_use() -> None:
    patch = CapabilityUpdate.model_validate({"targetMaturity": 5})

    assert patch.model_dump(exclude_unset=True) == {"target_maturity": 5}


# --- Validators (Day 7) ----------------------------------------------------------------


def test_level_1_cannot_have_a_parent() -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Finance", level=1, parent_id="C2")

    assert "level-1 capability cannot have a parent" in first_error(exc_info)["msg"]


def test_level_2_needs_a_parent() -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(name="Pricing", level=2)

    assert "needs a parent" in first_error(exc_info)["msg"]


def test_a_capability_cannot_be_its_own_parent() -> None:
    with pytest.raises(ValidationError, match="its own parent"):
        CapabilityCreate(id="C2.1", name="Pricing", parent_id="C2.1")


@pytest.mark.parametrize(("given", "stored"), [("C1", "C1"), ("c1.2", "C1.2"), (" C3.4 ", "C3.4")])
def test_capability_ids_are_normalised(given: str, stored: str) -> None:
    assert CapabilityCreate(id=given, name="X", level=1).id == stored


@pytest.mark.parametrize("bad_id", ["X1", "C", "C1.", "1.2", "C1-2"])
def test_malformed_capability_ids_are_rejected(bad_id: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(id=bad_id, name="X", level=1)

    assert first_error(exc_info)["loc"] == ("id",)
    assert "must look like C1 or C1.2" in first_error(exc_info)["msg"]


def test_update_only_contains_the_fields_that_were_sent() -> None:
    assert CapabilityUpdate(maturity=4).model_dump(exclude_unset=True) == {"maturity": 4}


def test_update_can_explicitly_clear_the_parent() -> None:
    assert CapabilityUpdate(parent_id=None).model_dump(exclude_unset=True) == {"parent_id": None}


@pytest.mark.parametrize("field", ["name", "level", "maturity", "importance"])
def test_update_rejects_null_for_required_fields(field: str) -> None:
    with pytest.raises(ValidationError, match=f"cannot be null: {field}"):
        CapabilityUpdate(**{field: None})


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

    data = CapabilityRead.model_validate(row).model_dump(mode="json", by_alias=True)

    assert data["tenantId"] == "acme"
    assert data["updatedAt"] == "2026-12-13T09:30:00Z"
