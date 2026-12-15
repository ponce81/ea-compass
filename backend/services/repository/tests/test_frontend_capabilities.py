"""Every capability the frontend ships with must be valid for the backend too.

Test data: tests/fixtures/frontend_capabilities.json,
regenerated with `npx vite-node scripts/export-capabilities.mjs` from the repo root.
"""

import json
from pathlib import Path

import pytest

from app.schemas.capability import CapabilityCreate

FIXTURE = Path(__file__).parent / "fixtures" / "frontend_capabilities.json"
DATA: dict[str, list[dict]] = json.loads(FIXTURE.read_text())
ROWS = [(source, row) for source, rows in DATA.items() for row in rows]


def test_fixture_contains_every_source() -> None:
    assert set(DATA) == {"acme", "meridian", "solvara", "library"}
    assert len(ROWS) >= 100


@pytest.mark.parametrize(("source", "row"), ROWS, ids=[f"{s}-{r['id']}" for s, r in ROWS])
def test_frontend_capability_is_valid(source: str, row: dict) -> None:
    cap = CapabilityCreate.model_validate(row)

    sent_back = cap.model_dump(mode="json", by_alias=True, exclude_unset=True)
    assert sent_back == row
