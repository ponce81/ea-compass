# Day 7 – camelCase JSON, validators and Dependabot

**Part of:** [backend-plan.md](backend-plan.md) · Phase 1 – Pydantic models
**Time:** about 2 hours
**Goal:** the models speak the frontend's JSON exactly (`parentId`, `targetMaturity`), enforce the rules that span
several fields, and accept every capability the frontend ships with. Dependabot keeps your dependencies up to date.

✅ **Done when** all 100 real capabilities from the frontend pass validation, invalid input is rejected with a clear
message, and Dependabot has opened its first pull requests.

---

## What you build today

```mermaid
flowchart LR
    subgraph wire["JSON over HTTP (camelCase)"]
        jin["{&quot;parentId&quot;: &quot;C1&quot;,<br/>&quot;targetMaturity&quot;: 4}"]
        jout["{&quot;parentId&quot;: &quot;C1&quot;,<br/>&quot;tenantId&quot;: &quot;acme&quot;}"]
    end
    subgraph py["Python (snake_case)"]
        m["cap.parent_id<br/>cap.target_maturity"]
        v["validators<br/>· id looks like C1.2<br/>· level 1 ⇒ no parent<br/>· level 2 ⇒ parent"]
    end
    jin -- "alias in" --> v --> m
    m -- "alias out<br/>(by_alias=True)" --> jout
```

Python convention says `snake_case`, JavaScript says `camelCase`. Neither side should give in: **aliases** translate
at the border, so Python code stays Pythonic and the frontend gets exactly the JSON it already uses.

---

## Step 1 – Start today's branch (5 min)

```bash
cd ~/Projects/ea-compass
git switch main && git pull
git switch -c backend/day-07
cd backend/services/repository
```

---

## Step 2 – A shared base model with camelCase aliases (15 min)

Every API model (capabilities today, applications, technologies and the rest later) needs the same JSON
conventions. Put them in one base class.

Create `app/schemas/base.py`:

```python
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base for every API model: snake_case in Python, camelCase in JSON."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        str_strip_whitespace=True,
    )
```

| Setting | Effect |
| --- | --- |
| `alias_generator=to_camel` | Each field gets a JSON name: `parent_id` → `parentId`, `target_maturity` → `targetMaturity` |
| `validate_by_alias=True` | Input may use the camelCase name: what the frontend sends |
| `validate_by_name=True` | Input may *also* use the Python name, so `CapabilityCreate(parent_id="C1")` keeps working in Python code and tests |
| `str_strip_whitespace=True` | Moved here from Day 6, so every model strips whitespace |

Output is **not** camelCase by default, and that's on purpose:

| Call | Keys | Used by |
| --- | --- | --- |
| `model_dump()` | `parent_id` | Your Python code, e.g. on Day 10: `setattr(row, key, value)` for a PATCH |
| `model_dump(by_alias=True)` | `parentId` | JSON for the frontend. **FastAPI does this for you** for every response (Day 8) |

---

## Step 3 – Two kinds of validators (15 min)

Field constraints (`ge=1`, `max_length`) cover single values. Some rules need code:

| Kind | Sees | Use for | Error points at |
| --- | --- | --- | --- |
| **Field validator** (`AfterValidator` on a type) | one value, after type checks | Normalise and check one field: `"c1.2"` → `"C1.2"` | that field (`loc: ("id",)`) |
| **Model validator** (`@model_validator(mode="after")`) | the whole, already-validated object | Rules across fields: level ⇄ parent | the whole body (`loc: ()`) |

A field validator is a plain function that returns the (possibly changed) value or raises `ValueError`:

```python
def normalise_capability_id(value: str) -> str:
    value = value.upper()
    if not CAPABILITY_ID_PATTERN.fullmatch(value):
        raise ValueError("must look like C1 or C1.2")
    return value


CapabilityId = Annotated[
    str, Field(min_length=1, max_length=20), AfterValidator(normalise_capability_id)
]
```

Attached to the `CapabilityId` type, it runs for **every** field of that type: `id`, `parent_id`, and on Day 18
the application's `capability_ids`. Write once, enforced everywhere.

A model validator is a method that returns `self` or raises:

```python
@model_validator(mode="after")
def check_level_and_parent(self) -> Self:
    if self.level == 1 and self.parent_id is not None:
        raise ValueError("a level-1 capability cannot have a parent")
    if self.level == 2 and self.parent_id is None:
        raise ValueError("a level-2 capability needs a parent (parentId)")
    return self
```

> **What validators can't check:** "does capability `C9` exist?" and "is the parent really level 1?" need the database.
> Pydantic checks the **shape** of one request. Rules that need other records belong in the service layer (Day 14).
> Knowing which layer owns which rule is half the design work.

---

## Step 4 – Update the capability models (20 min)

Replace `app/schemas/capability.py` with the complete version. The changes from Day 6:

- All models inherit from `ApiModel` (so `str_strip_whitespace` moves out of the classes).
- `CapabilityId` gets the id pattern and normalisation; `examples` is a **list** (`["C1.2"]`), as JSON Schema requires.
- `CapabilityBase`: level ⇄ parent rule. `CapabilityCreate`: not its own parent.
- `CapabilityUpdate`: closes Day 6's known gap, so `null` is only allowed for `parentId`.

```python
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
Maturity = Annotated[int, Field(ge=1, le=5, description="1 = initial … 5 = optimised")]
Name = Annotated[str, Field(min_length=1, max_length=200)]
CapabilityId = Annotated[
    str,
    Field(min_length=1, max_length=20, examples=["C1.2"]),
    AfterValidator(normalise_capability_id),
]


class CapabilityBase(ApiModel):
    """Fields a client may send. Defaults match `defaults` in schema.js."""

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
    """Body of POST. Without an id the server generates one."""

    model_config = ConfigDict(extra="forbid")

    id: CapabilityId | None = None

    @model_validator(mode="after")
    def check_not_its_own_parent(self) -> Self:
        if self.id is not None and self.id == self.parent_id:
            raise ValueError("a capability cannot be its own parent")
        return self


class CapabilityUpdate(ApiModel):
    """Body of PATCH: every field optional, only the fields sent are changed."""

    model_config = ConfigDict(extra="forbid")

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
            name
            for name in self.model_fields_set - nullable
            if getattr(self, name) is None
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
```

Two details in `check_no_null_for_required_fields`:

- `self.model_fields_set` is the set of fields the client actually **sent**. It's the same information `exclude_unset` uses.
- Only `parent_id` may be `null` (it means "remove the parent"). Sending `"name": null` is now an error.

> **Why doesn't `CapabilityUpdate` check level ⇄ parent?** A PATCH with only `{"level": 1}` doesn't say whether the
> stored capability has a parent. That check needs the stored record, so it goes in the service layer on Day 14.

Try it before touching the tests:

```bash
uv run python
```

```python
>>> from app.schemas.capability import CapabilityCreate, CapabilityUpdate
>>> CapabilityCreate.model_validate({"name": "Pricing", "parentId": "c2", "targetMaturity": 4})
>>> CapabilityCreate(name="Finance", level=1, parent_id="C2")
>>> CapabilityCreate(id="X1", name="Finance", level=1)
>>> CapabilityUpdate.model_validate({"name": None})
>>> exit()
```

```text
CapabilityCreate(name='Pricing', level=2, parent_id='C2', maturity=3, target_maturity=4, …)

1 validation error for CapabilityCreate
  Value error, a level-1 capability cannot have a parent [type=value_error, input_value={'name': 'Finance', …}, input_type=dict]

1 validation error for CapabilityCreate
id
  Value error, must look like C1 or C1.2 [type=value_error, input_value='X1', input_type=str]

1 validation error for CapabilityUpdate
  Value error, cannot be null: name [type=value_error, input_value={'name': None}, input_type=dict]
```

`parentId` with camelCase was accepted, and `"c2"` became `"C2"`. The `id` error names its field, while the model-level
errors don't, exactly as in the table in Step 3.

---

## Step 5 – Run the old tests first (10 min)

```bash
make test
```

**Four of Day 6's tests now fail**, and every failure is information:

| Failing test | Why | Correct reaction |
| --- | --- | --- |
| `…uses_the_frontend_defaults`, `…whitespace…`, `…numeric_strings…` | They create `CapabilityCreate(name="Pricing")`: level 2 by default, **without a parent**. That's invalid now | The test data was incomplete, so fix the tests |
| `test_unknown_fields_are_rejected` | It used `parentId` as the "unknown" field. Now it's a valid alias, so nothing is raised | The rule changed on purpose: test with a truly unknown field |

> **Rule of thumb:** when a change breaks a test, decide *deliberately* whether the code or the test is wrong.
> Never just edit the test until it's green.

---

## Step 6 – The new test suite (20 min)

Replace `tests/test_capability_schemas.py`:

```python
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
    [
        ("level", 3),
        ("importance", "high"),
        ("importance", "Critical"),
        ("maturity", "four"),
    ],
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


@pytest.mark.parametrize(
    ("given", "stored"), [("C1", "C1"), ("c1.2", "C1.2"), (" C3.4 ", "C3.4")]
)
def test_capability_ids_are_normalised(given: str, stored: str) -> None:
    assert CapabilityCreate(id=given, name="X", level=1).id == stored


@pytest.mark.parametrize("bad_id", ["X1", "C", "C1.", "1.2", "C1-2"])
def test_malformed_capability_ids_are_rejected(bad_id: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        CapabilityCreate(id=bad_id, name="X", level=1)

    assert first_error(exc_info)["loc"] == ("id",)
    assert "must look like C1 or C1.2" in first_error(exc_info)["msg"]


def test_update_only_contains_the_fields_that_were_sent() -> None:
    assert CapabilityUpdate(maturity=4).model_dump(exclude_unset=True) == {
        "maturity": 4
    }


def test_update_can_explicitly_clear_the_parent() -> None:
    assert CapabilityUpdate(parent_id=None).model_dump(exclude_unset=True) == {
        "parent_id": None
    }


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
```

New ideas in the tests:

- **`first_error(...)`**: a small helper so each test reads as one idea. Helpers in test files are fine.
- **`pytest.raises(ValidationError, match="…")`**: checks the message as well (a regular expression search).
- **Dict merge `{…} | {field: value}`**: builds keyword arguments where `field` might overwrite a default, such as `level`.
- **`test_python_dump_keeps_snake_case_for_internal_use`**: documents the decision from Step 2, so nobody "fixes" it by accident.

```bash
make check
```

---

## Step 7 – Validate every capability the frontend has (25 min)

The strongest test you can write today: **all real data** must pass. If the backend rejects anything the frontend
already contains, either the data or the rules are wrong, and you want to know now, not on Day 16 when you seed the
database.

The tenant files use Vite-style imports, so plain `node` can't load them; `vite-node` (already used by
`npm run test:tenants`) can. Create `scripts/export-capabilities.mjs` in the **repo root**:

```js
// Export the frontend's capability data as JSON test data for the backend.
// Run from the repo root: npx vite-node scripts/export-capabilities.mjs
import { mkdirSync, writeFileSync } from 'node:fs'
import { referenceCapabilities } from '../src/data/library.js'
import { capabilities as acme } from '../src/data/tenants/acme.js'
import { capabilities as meridian } from '../src/data/tenants/meridian.js'
import { capabilities as solvara } from '../src/data/tenants/solvara.js'

const data = { acme, meridian, solvara, library: referenceCapabilities }
const folder = 'backend/services/repository/tests/fixtures'
mkdirSync(folder, { recursive: true })
writeFileSync(`${folder}/frontend_capabilities.json`, JSON.stringify(data, null, 2) + '\n')
console.log(`Wrote ${Object.values(data).flat().length} capabilities to ${folder}/frontend_capabilities.json`)
```

```bash
cd ~/Projects/ea-compass
npx vite-node scripts/export-capabilities.mjs
# Wrote 100 capabilities to backend/services/repository/tests/fixtures/frontend_capabilities.json
```

Open the JSON file. It holds exactly what the frontend has: camelCase keys, level-1 rows without maturity, and so on.

Create `backend/services/repository/tests/test_frontend_capabilities.py`:

```python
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


@pytest.mark.parametrize(
    ("source", "row"), ROWS, ids=[f"{s}-{r['id']}" for s, r in ROWS]
)
def test_frontend_capability_is_valid(source: str, row: dict) -> None:
    cap = CapabilityCreate.model_validate(row)

    sent_back = cap.model_dump(mode="json", by_alias=True, exclude_unset=True)
    assert sent_back == row
```

| Part | Why |
| --- | --- |
| `ROWS` at module level | Built once, then `parametrize` makes **one test per capability** |
| `ids=[f"{s}-{r['id']}" …]` | Readable names such as `acme-C1.2` instead of `row37`, so a failure tells you which one |
| `sent_back == row` | A **round trip**: parse the frontend's JSON, write it back with aliases, compare. It proves no field is lost, renamed or changed |
| `exclude_unset=True` | Defaults aren't added to rows that didn't have them (level-1 rows have no `maturity`) |

```bash
cd backend/services/repository
make check
```

```text
tests/test_capability_schemas.py ..................................      [ 24%]
tests/test_config.py ...                                                 [ 26%]
tests/test_frontend_capabilities.py .................................... [ 52%]
.................................................................        [ 96%]
tests/test_health.py .....                                               [100%]

============================= 141 passed in 0.09s ==============================
```

Run one tenant only: `uv run pytest -k meridian -v`. To see the test do its job, edit one row in the JSON (e.g.
`"maturity": 9`), run `make test`, read which capability failed, then restore it with `git restore` on the file
(or re-run the export).

> **When the frontend data changes**, re-run the export script and commit the new JSON. If the backend then rejects
> something, you've found a mismatch between frontend and backend rules, which is exactly what this test is for.

---

## Step 8 – 🔧 Dependabot (20 min)

Your project depends on about 100 packages (Python, npm) and 6 GitHub Actions. They get bug fixes and security patches
all the time. **Dependabot** checks for new versions on a schedule and opens a pull request for each update.
Your CI tests it; you read it and merge.

```mermaid
flowchart LR
    sch["weekly schedule"] --> db["Dependabot<br/>finds a new version"] --> pr["opens a PR<br/>(uv.lock / package-lock / workflow)"] --> ciCI<br/>(Day 4)
    ci -- "✅" --> you["you read the changelog<br/>and merge"]
    ci -- "❌" --> fix["breaking change:<br/>fix or ignore that version"]
```

Create `.github/dependabot.yml` in the repo root:

```yaml
# Dependabot opens pull requests when a dependency has a new version.
# CI tests every one of them; you review and merge.
version: 2
updates:
  - package-ecosystem: "uv"
    directory: "/backend/services/repository"
    schedule:
      interval: "weekly"
    groups:
      backend-minor-and-patch:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  - package-ecosystem: "npm"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      frontend-minor-and-patch:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      github-actions:
        patterns: ["*"]

  - package-ecosystem: "pre-commit"
    directory: "/"
    schedule:
      interval: "monthly"
    groups:
      pre-commit-hooks:
        patterns: ["*"]
```

| Part | Meaning |
| --- | --- |
| `package-ecosystem` + `directory` | What to update, and where its files live: `uv.lock` in the service folder; `package.json` and `.github/workflows/` from the root |
| `groups` with `update-types: [minor, patch]` | All small updates come as **one** PR per ecosystem. **Major** versions (which may break things) come as separate PRs, so you can handle them one by one |
| `github-actions` group without `update-types` | All action updates together, majors included, so `upload-artifact` and `download-artifact` always move together |
| `pre-commit` | Updates the `rev:` lines in `.pre-commit-config.yaml` (Day 5) |

Also open **Settings → Advanced Security** and turn on **Dependabot alerts** and **Dependabot security updates**.
Those are separate from the schedule above: security fixes arrive as soon as a vulnerability is published.

> **Two things to know before merging Dependabot PRs:**
> - ruff appears twice: in `uv.lock` (what `make lint` and CI use) and in `.pre-commit-config.yaml`. They arrive in
>   different PRs. Merge both, so the versions match again (Day 5's troubleshooting explains the symptom).
> - A green PR proves the **build and tests** still work. The **deploy** jobs in `deploy.yml` only run after merging to
>   `main`. After merging an Actions update, watch the next deploy: `gh run watch`.

---

## Step 9 – Commit, PR, merge (15 min)

Update `docs/backend-plan.md`: tick Day 6 and link this guide on the Day 7 line
(`→ step-by-step: [day-07-camelcase-validators.md](day-07-camelcase-validators.md)`).

```bash
cd ~/Projects/ea-compass
git status --short

git add backend/services/repository/app
git commit -m "camelCase aliases and validators for capabilities"

git add scripts/export-capabilities.mjs backend/services/repository/tests
git commit -m "Validate all frontend capabilities in the backend tests"

git add .github/dependabot.yml docs
git commit -m "Add Dependabot and the Day 7 guide"

git push -u origin backend/day-07
gh pr create --base main --title "Day 7: camelCase, validators and Dependabot"
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull
```

---

## Step 10 – Your first Dependabot PRs (15 min)

Dependabot starts once `dependabot.yml` is on `main`. Check its status under **Insights → Dependency graph →
Dependabot** (there's a *Check for updates* button per ecosystem). Within minutes to hours, PRs appear:

```bash
gh pr list --author "app/dependabot"
```

For each PR:

1. **Read the description.** Dependabot includes release notes and the changelog. For a major version, look for
   "Breaking changes".
2. **Check CI:** `gh pr checks <number>`.
3. **Merge:** `gh pr merge <number> --squash --delete-branch`. After an Actions update, watch the deploy: `gh run watch`.

Expect a big first batch: your `deploy.yml` still uses `@v4` actions while the current majors are newer, so the
`github-actions` group PR will touch several of them at once. That's normal for the first run; after that,
updates come in small weekly steps.

If an update breaks something you can't fix right away, comment `@dependabot ignore this major version` on the PR
and Dependabot closes it and skips that major version.

---

## Checklist

- [ ] `ApiModel` base with `to_camel`; Python uses snake_case, JSON uses camelCase
- [ ] Capability ids are normalised (`c1.2` → `C1.2`) and malformed ones rejected
- [ ] Level ⇄ parent and "not its own parent" rules; PATCH rejects `null` for required fields
- [ ] Understood why four Day 6 tests broke, and fixed them deliberately
- [ ] Export script and fixture committed; all 100 frontend capabilities pass the round trip
- [ ] `make check`: 141 tests pass
- [ ] `.github/dependabot.yml` for uv, npm, GitHub Actions and pre-commit; alerts and security updates on
- [ ] First Dependabot PRs reviewed and merged, deploy watched after the Actions update

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `parentId` still rejected as "Extra inputs are not permitted" | The model doesn't inherit from `ApiModel` | `class CapabilityBase(ApiModel)` and `class CapabilityUpdate(ApiModel)` |
| `CapabilityCreate(parent_id=…)` fails, `parentId` works | `validate_by_name=True` missing | Check `app/schemas/base.py` |
| JSON output has `parent_id` | `by_alias=True` missing | Add it. FastAPI responses do it automatically |
| PATCH data has `targetMaturity` keys in Python | Someone set `serialize_by_alias=True` | Remove it: internal dumps stay snake_case (Step 2) |
| Model validator error has an empty `loc` | Normal: it's about the whole object | Put the field name in the message, as the examples do |
| `npx vite-node` → `ERR_MODULE_NOT_FOUND` | Run from the wrong folder, or `npm ci` never ran | Run from the repo root; `npm ci` |
| `test_frontend_capability_is_valid[solvara-C3.2]` fails | That row breaks a rule | Read the message: fix the data in the tenant file, or reconsider the rule |
| Dependabot does nothing | `dependabot.yml` not on `main` yet, or a YAML error | Insights → Dependency graph → Dependabot shows errors per ecosystem |
| Dependabot PR fails CI | A real incompatibility, which is why CI exists | Read the log; fix on the Dependabot branch, or ignore that version |

---

## Stretch goals (if you have time)

1. **An `ImportanceLevel` order.** Add a test that sorts capabilities by importance (High → Low). Where should the ordering
   live: in the enum, or in the code that sorts?
2. **Keep the fixture honest automatically.** Add a CI step that re-runs the export and fails on `git diff --exit-code`,
   so the fixture can never fall behind the frontend data (the same trick as Day 30).
3. **Cooldown.** Read about `cooldown` in the Dependabot options reference: why wait a few days before taking a brand-new
   release? (Hint: compromised packages are usually found and pulled within days.)
4. **Auto-merge patch updates.** Enable *Allow auto-merge* in the repo settings, then try
   `gh pr merge <n> --auto --squash` on a Dependabot PR: it merges by itself once the required checks pass.

---

## What you learned

- **Aliases** let Python stay snake_case while the JSON is camelCase. Inputs accept both; output uses aliases when
  you ask (`by_alias=True`), and FastAPI asks for you.
- **Field validators** normalise and check single values and point at their field; **model validators** check rules
  across fields.
- Pydantic validates the **shape** of a request; rules that need other records belong in the service layer.
- A broken test is information: decide whether the code or the test is wrong.
- A **round-trip test over all real data** catches mismatches between frontend and backend early.
- **Dependabot** turns "update dependencies sometime" into small, tested pull requests every week.

**Next:** Day 8 – your models go live: `GET/POST/PATCH/DELETE /capabilities` with real status codes, in memory for now.
