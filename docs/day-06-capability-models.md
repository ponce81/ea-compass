# Day 6 – Your first entity: Capability as Pydantic models

**Part of:** [backend-plan.md](backend-plan.md) · Phase 1 – Pydantic models
**Time:** about 1.5–2 hours
**Goal:** the rules for a capability (which fields, which values, which defaults) are written once, in Python,
and every wrong input is rejected with a clear message.

✅ **Done when** `make check` passes with tests that prove valid capabilities are accepted, invalid ones rejected,
and the four models behave differently on purpose.

---

## What you build today

```mermaid
flowchart LR
    js["src/data/schema.js<br/>Capabilities entry<br/>(the frontend's rules)"] -- "translate" --> base["CapabilityBase<br/>shared fields + rules"]
    base --> create["CapabilityCreate<br/>POST body"]
    base --> read["CapabilityRead<br/>response body"]
    upd["CapabilityUpdate<br/>PATCH body<br/>everything optional"]
    create -. "Day 8" .-> api["API endpoints"]
    upd -. "Day 8" .-> api
    read -. "Day 8" .-> api
```

No endpoints today: just the models and their tests. On Day 7 the JSON gets camelCase names like the frontend's;
on Day 8 the models go behind real endpoints.

**What Pydantic does for you:** you declare what a valid capability looks like, using type hints plus a few
constraints. Pydantic then checks every input against it, converts what it safely can (`"4"` → `4`), and rejects the
rest with an error that names the field. In FastAPI, a rejected request body automatically becomes a **422** response.

---

## Step 1 – Start today's branch (5 min)

```bash
cd ~/Projects/ea-compass
git switch main && git pull
git switch -c backend/day-06
```

---

## Step 2 – Read the source of truth (15 min)

Open `src/data/schema.js` and find the `Capabilities` entry:

```js
{
  sheet: 'Capabilities', collection: 'capabilities', prefix: 'C',
  defaults: { level: 2, parentId: null, maturity: 3, targetMaturity: 3, importance: 'Medium', owner: '', description: '' },
  columns: [
    field('id', 'ID'), field('name', 'Name', 'str', { required: true }),
    field('level', 'Level', 'enum', { values: ENUMS.level, int: true }),
    field('parentId', 'Parent capability', 'ref', { ref: 'capabilities' }),
    field('maturity', 'Maturity (1-5)', 'int', { min: 1, max: 5 }),
    field('targetMaturity', 'Target maturity (1-5)', 'int', { min: 1, max: 5 }),
    field('importance', 'Importance', 'enum', { values: ENUMS.importance }),
    field('owner', 'Owner'), field('description', 'Description', 'str', { width: 50 })
  ]
}
```

Then look at real data in `src/data/tenants/acme.js`:

```js
{ id: 'C1', name: 'Customer Management', level: 1, parentId: null, owner: 'Chief Customer Officer' },
cap('C1.1', 'Customer Onboarding', 'C1', 2, 4, 'High', 'Head of Customer Service', 'Registering and verifying …'),
```

The level-1 capability `C1` leaves out maturity, importance and description, so the **defaults** matter.
Here is the translation you'll write:

| schema.js | Rule | Python / Pydantic |
| --- | --- | --- |
| `name` `required: true` | must be there and not empty | `name: Name` (no default = required; `min_length=1`) |
| `level` `values: [1, 2]`, default 2 | only 1 or 2 | `level: Literal[1, 2] = 2` |
| `parentId` `ref` | id of another capability or nothing | `parent_id: CapabilityId \| None = None` |
| `maturity` `min: 1, max: 5`, default 3 | whole number 1–5 | `maturity: Maturity = 3` with `Field(ge=1, le=5)` |
| `importance` `values: ['High','Medium','Low']` | exactly these strings | `importance: Importance = Importance.MEDIUM` (an enum) |
| `owner`, `description` | free text, default `''` | `owner: str = ""` plus a `max_length` |
| `id`, prefix `C` | `C1`, `C1.2`; generated if missing | `id: CapabilityId \| None = None` on create |

> **Rules the frontend doesn't have:** `max_length` on text fields. A browser form won't send a 5 MB description,
> but anyone can call an API directly. **The backend must never trust the client.**

---

## Step 3 – Why four models? (10 min)

One capability, but four situations with different rules:

| Model | Used for | `id` | Other fields | Server fields (`tenant_id`, `updated_at`) |
| --- | --- | --- | --- | --- |
| `CapabilityBase` | Shared fields; never used directly | – | defined here | – |
| `CapabilityCreate` | Body of `POST` (create) | optional: server generates it | required or defaulted | ❌ the client can't set them |
| `CapabilityUpdate` | Body of `PATCH` (change some fields) | ❌ comes from the URL | **all optional** | ❌ |
| `CapabilityRead` | Response body | always present | always present | ✅ set by the server |

If you used one model for everything, a client could set `updated_at` or `tenant_id`, and a PATCH that only changes
`maturity` would fail because `name` is missing. Separate models make each contract exact, and the API docs on
Day 8 show each one separately.

```mermaid
classDiagram
    direction LR
    class CapabilityBase {
        name, level, parent_id
        maturity, target_maturity
        importance, owner, description
    }
    class CapabilityCreate {
        id: optional
        extra fields forbidden
    }
    class CapabilityRead {
        id, tenant_id, updated_at
        from_attributes
    }
    class CapabilityUpdate {
        every field optional
        extra fields forbidden
    }
    CapabilityBase <|-- CapabilityCreate
    CapabilityBase <|-- CapabilityRead
```

`CapabilityUpdate` doesn't inherit from `CapabilityBase`, because every field would need to change from required
to optional. Repeating eight lines is clearer than working around inheritance.

---

## Step 4 – Write the models (25 min)

Create the package (from the repo root):

```bash
cd backend/services/repository
mkdir -p app/schemas
touch app/schemas/__init__.py
```

> **Why `schemas/` and not `models/`?** On Day 11 SQLAlchemy brings its own *models* (the database tables).
> Keeping the API contract (`schemas/`) and the tables (`models/`) in different folders avoids mixing them up.

Create `app/schemas/capability.py`:

```python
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
Maturity = Annotated[int, Field(ge=1, le=5, description="1 = initial … 5 = optimised")]
Name = Annotated[str, Field(min_length=1, max_length=200)]
CapabilityId = Annotated[str, Field(min_length=1, max_length=20, examples=["C1.2"])]


class CapabilityBase(BaseModel):
    """Fields a client may send. Defaults match `defaults` in schema.js."""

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
    """Body of POST. Without an id the server generates one."""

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
```

What each new idea means:

| Code | Meaning |
| --- | --- |
| `class Importance(StrEnum)` | A fixed set of named strings. `Importance.HIGH == "High"` is `True`, and JSON shows `"High"` |
| `Literal[1, 2]` | Exactly these values: the quick choice for a small set that doesn't need a name |
| `Annotated[int, Field(ge=1, le=5)]` | A **reusable type**: "an int from 1 to 5". Write it once, use it in every model (`ge` = greater or equal, `le` = less or equal) |
| No default (`name: Name`) | Required. With a default (`level: … = 2`) it's optional |
| `X \| None = None` | May be missing **or** explicitly `null` |
| `str_strip_whitespace=True` | `"  Pricing  "` becomes `"Pricing"` before the checks run, so `"   "` is caught as empty |
| `extra="forbid"` | Unknown fields are an error instead of being silently dropped. More on this in Step 6 |
| `from_attributes=True` | `CapabilityRead` can be built from any object with matching attributes, such as a database row from Day 10 |
| `description=`, `examples=` | Not checked. They appear in the API docs (`/docs`) from Day 8 |

> **Enum or Literal?** Both restrict values. Use an **enum** when the set has a name you'll reuse across models and
> want in the API docs (Importance, and later Lifecycle, TIME, Hosting…). Use a **Literal** for small, obvious sets
> (level 1 or 2).

---

## Step 5 – Explore in the Python shell (15 min)

Before writing tests, try the models by hand:

```bash
uv run python
```

```python
>>> from app.schemas.capability import CapabilityCreate, CapabilityUpdate
>>> CapabilityCreate(name="Pricing")
CapabilityCreate(name='Pricing', level=2, parent_id=None, maturity=3, target_maturity=3, importance=<Importance.MEDIUM: 'Medium'>, owner='', description='', id=None)

>>> CapabilityCreate(name="Pricing").model_dump_json()
'{"name":"Pricing","level":2,"parent_id":null,"maturity":3,"target_maturity":3,"importance":"Medium","owner":"","description":"","id":null}'

>>> CapabilityCreate(name="", maturity=7, importance="Critical", parentId="C1")
```

```text
pydantic_core._pydantic_core.ValidationError: 4 validation errors for CapabilityCreate
name
  String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
maturity
  Input should be less than or equal to 5 [type=less_than_equal, input_value=7, input_type=int]
importance
  Input should be 'High', 'Medium' or 'Low' [type=enum, input_value='Critical', input_type=str]
parentId
  Extra inputs are not permitted [type=extra_forbidden, input_value='C1', input_type=str]
```

Pydantic reports **all** errors at once, each with the field (`loc`), a message and a machine-readable `type`.
On Day 8 FastAPI sends exactly this list back as the 422 response, and on Day 29 the frontend shows it in the editor.

A few more to try:

```python
>>> CapabilityCreate(name="Pricing", maturity="4").maturity      # "4" → 4: converted
>>> CapabilityCreate(name="Pricing", maturity=4.5)               # rejected: would lose information
>>> CapabilityCreate(name="Pricing", importance="high")          # rejected: case matters
>>> CapabilityUpdate(maturity=4).model_dump(exclude_unset=True)  # {'maturity': 4}
>>> CapabilityCreate.model_json_schema()["properties"]["maturity"]
>>> exit()
```

The last one is the **JSON Schema** Pydantic generates: the same description FastAPI puts into `/openapi.json`.

---

## Step 6 – Two decisions worth understanding (10 min)

### Unknown fields: forbid, don't ignore

By default Pydantic **silently drops** fields it doesn't know. Try what would happen without `extra="forbid"`:
the frontend sends `{"name": "Pricing", "parentId": "C2"}`. Python expects `parent_id`, so `parentId` would be
dropped, and the capability saved **without its parent**: no error, just wrong data.

With `extra="forbid"`, the same request fails loudly with `parentId: Extra inputs are not permitted`.
That's today's state on purpose. **Day 7** teaches the models to accept `parentId`.

### PATCH: "not sent" is not the same as "sent as null"

```python
CapabilityUpdate(maturity=4).model_dump(
    exclude_unset=True
)  # {'maturity': 4}           – change maturity only
CapabilityUpdate(parent_id=None).model_dump(
    exclude_unset=True
)  # {'parent_id': None}      – remove the parent
CapabilityUpdate().model_dump(
    exclude_unset=True
)  # {}                        – change nothing
```

Without `exclude_unset=True`, all three would include `parent_id: None`, so *every* PATCH would remove the parent.
`exclude_unset` keeps only the fields the client actually sent. On Day 10 those are exactly the fields written to the database.

> **A known gap:** `CapabilityUpdate(name=None)` is currently accepted, but a capability must always have a name.
> Day 7 adds validators, and closing this gap is one of the exercises.

---

## Step 7 – Tests (25 min)

Create `tests/test_capability_schemas.py`. These are **unit tests**: they test the models directly, with no HTTP
and no app.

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
    [
        ("level", 3),
        ("importance", "high"),
        ("importance", "Critical"),
        ("maturity", "four"),
    ],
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
    assert CapabilityUpdate(maturity=4).model_dump(exclude_unset=True) == {
        "maturity": 4
    }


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
```

| Test | Proves |
| --- | --- |
| `…uses_the_frontend_defaults` | The defaults match `schema.js`, so level-1 rows like `C1` work |
| `…full_level_2_capability` | A real row from `acme.js` is accepted; `"High"` becomes the enum and back |
| `…empty_name_is_rejected` | Stripping runs before the length check; the error points at `name` |
| `…maturity_outside_1_to_5` | `parametrize`: one test, three bad values |
| `…outside_the_allowed_set` | Level 3, wrong-case importance, unknown importance, text for a number |
| `…numeric_strings_are_converted` | Safe conversions are allowed (useful for Excel import on Day 46) |
| `…unknown_fields_are_rejected` | `extra="forbid"` works, and documents that `parentId` isn't accepted *yet* |
| `update_…` | `exclude_unset` tells "not sent" apart from "set to null" |
| `read_model_…` | `from_attributes` reads any object; `updated_at` becomes ISO-8601 text in JSON |

`SimpleNamespace` is a quick stand-in for an object with attributes, like the database row you'll have on Day 10.

```bash
make check
```

```text
tests/test_capability_schemas.py ...............                         [ 65%]
tests/test_config.py ...                                                 [ 78%]
tests/test_health.py .....                                               [100%]

============================== 23 passed in 0.05s ==============================
```

**Make one fail on purpose:** change the `maturity` default in the model from `3` to `1` and run `make test`.
The defaults test fails and names the difference. Change it back.

---

## Step 8 – Commit, PR, merge (10 min)

Update `docs/backend-plan.md`: tick Day 5 and link this guide on the Day 6 line
(`→ step-by-step: [day-06-capability-models.md](day-06-capability-models.md)`).

```bash
cd ~/Projects/ea-compass
git add backend/services/repository
git commit -m "Add Pydantic models for capabilities"
git add docs
git commit -m "Add Day 6 guide"
git push -u origin backend/day-06
gh pr create --base main --title "Day 6: Capability Pydantic models"
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull
```

On the PR's **Backend lint & test** run, open the *Test* step: your 15 new tests ran on GitHub's machine, and you
didn't have to change the workflow. That's the payoff from Day 4: new tests are covered automatically.

---

## Checklist

- [ ] Mapped every `schema.js` capability field to a Python type, rule and default
- [ ] `app/schemas/capability.py` with `Importance`, `CapabilityBase`, `Create`, `Update` and `Read`
- [ ] Saw a `ValidationError` with several errors in the Python shell
- [ ] Can explain why `extra="forbid"` and `exclude_unset=True` matter
- [ ] 15 schema tests; `make check` passes (23 tests)
- [ ] Saw a defaults test fail, then fixed it
- [ ] Day 6 PR squash-merged, new tests visible in the CI log

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'app.schemas'` | `__init__.py` missing, or the file is in the wrong folder | `app/schemas/__init__.py` must exist |
| `PydanticUserError: A non-annotated attribute was detected` | A field without a type hint (`maturity = 3`) | Every field needs a type: `maturity: Maturity = 3` |
| A field you sent is silently `None` | It went to a model without `extra="forbid"`, under a different name | Check the spelling; `CapabilityCreate` and `CapabilityUpdate` should forbid extras |
| `importance` test compares `Importance.HIGH` with `"High"` | Both are equal (`StrEnum`) | Fine. Use `is Importance.HIGH` to check the type too |
| PATCH would overwrite fields with `None` | `model_dump()` without `exclude_unset=True` | Always `exclude_unset=True` for updates |
| ruff `UP` complains about `Optional[str]` | Old style | Write `str \| None` |

---

## Stretch goals (if you have time)

1. **An id format.** Add `pattern=r"^C\d+(\.\d+)*$"` to `CapabilityId` and a test that `"X1"` is rejected.
   Then check the ids in all three tenant files: would they all pass?
2. **Real data, all of it.** Export the Acme capabilities to JSON once:
   `node -e "import('./src/data/tenants/acme.js').then(m => console.log(JSON.stringify(m.capabilities)))" > acme-capabilities.json`
   (repo root). Try validating them: they fail on `parentId` and `targetMaturity`. That's exactly Day 7's job.
3. **Look ahead to Applications.** Sketch `ApplicationBase` from its `schema.js` entry. Which fields need an enum?
   Which a `list[str]`? (You build it properly on Day 18.)

---

## What you learned

- A Pydantic model **declares** what valid data looks like; Pydantic checks, converts safely and reports every error at once.
- **Create, Update and Read** models differ on purpose: who sets the id, what's optional, what only the server writes.
- `Annotated[int, Field(ge=1, le=5)]` makes **reusable constrained types**; `StrEnum` and `Literal` restrict values.
- `extra="forbid"` turns silent data loss into a clear error.
- `exclude_unset=True` is how PATCH changes only what was sent.
- The backend re-checks everything: **never trust the client**.

**Next:** Day 7 – camelCase JSON so the models speak the frontend's language, and validators for rules that span
several fields (a level-1 capability has no parent).
