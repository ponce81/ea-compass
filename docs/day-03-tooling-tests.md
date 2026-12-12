# Day 3 – Tooling and your first automated tests

**Part of:** [backend-plan.md](backend-plan.md) · Phase 0 – Foundations
**Time:** about 1.5–2 hours
**Goal:** one command, `make check`, tells you whether the backend is tidy and working.

✅ **Done when** `make check` passes, you have seen a test fail and fixed it, and the Day 3 PR is merged.

---

## What you build today

```mermaid
flowchart LR
    you["make check"] --> lint["make lint"]
    you --> test["make test"]
    lint --> rc["ruff check<br/>finds likely mistakes"]
    lint --> rf["ruff format --check<br/>checks the layout"]
    test --> py["pytest"]
    py -- "finds" --> t["tests/test_health.py"]
    t -- "asks for" --> fx["client fixture<br/>tests/conftest.py"]
    fx -- "calls in memory,<br/>no server needed" --> app["app/main.py"]
```

| Tool | Role | Comparable to (Node world) |
| --- | --- | --- |
| **ruff check** | Linter: unused imports, likely bugs, outdated syntax | ESLint |
| **ruff format** | Formatter: spacing, quotes, line breaks | Prettier |
| **pytest** | Finds and runs your tests | Vitest / Jest |
| **httpx** | HTTP client that sends test requests to your app | `fetch` / supertest |
| **make** | Short names for long commands | `npm run …` scripts |

Tomorrow (Day 4) GitHub runs these same checks on every pull request.

---

## Step 1 – Start today's branch (5 min)

```bash
cd ~/Projects/ea-compass
git switch main
git pull
git switch -c backend/day-03
cd backend/services/repository
```

`git status -sb` should say `## backend/day-03`. This guide shows up as an untracked file; you commit it in Step 9.

All commands until Step 9 run in `backend/services/repository`.

---

## Step 2 – Install the tools (5 min)

```bash
uv add --dev ruff pytest httpx
```

Open `pyproject.toml`. There is a new section (your versions may be newer):

```toml
[dependency-groups]
dev = [
    "httpx>=0.29.0",
    "pytest>=9.2.0",
    "ruff>=0.17.6",
]
```

`--dev` means "needed to build the service, not to run it". On Day 31 the Docker image leaves this group out,
so it is smaller. It's the same idea as `devDependencies` in `package.json`.

> httpx was already installed as part of `fastapi[standard]`. List it anyway: your tests import it directly,
> so they shouldn't depend on another package happening to bring it along.

---

## Step 3 – Configure ruff and pytest (10 min)

Add this at the end of `pyproject.toml`:

```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra"
anyio_mode = "auto"
```

| Setting | Meaning |
| --- | --- |
| `select` | Which rule families ruff applies (next table) |
| `testpaths` | Where pytest looks for tests |
| `pythonpath` | Makes `from app.main import app` work inside tests |
| `addopts = "-ra"` | Ends each run with a summary of everything that didn't pass |
| `anyio_mode = "auto"` | Lets you write `async def` tests without marking each one (Step 6) |

| Rules | Catch |
| --- | --- |
| `E`, `F` | Style errors; unused imports and undefined names |
| `I` | Unsorted imports |
| `UP` | Old syntax with a newer equivalent |
| `B` | Common bugs, such as a list as a default argument |
| `SIM` | Code that could be simpler |

---

## Step 4 – Lint and format (15 min)

```bash
uv run ruff check .
uv run ruff format --check .
```

The first passes. The second fails, because of a missing space in your Day 1 code:

```text
unformatted: File would be reformatted
  --> app/main.py:13:39
   -     return {"status": "ok", "service":"repository"}
13 +     return {"status": "ok", "service": "repository"}
```

Let ruff fix it, then look at what it changed:

```bash
uv run ruff format .
git diff app/main.py
```

It also added the missing line break at the end of the file. If yours was already tidy, there is nothing to fix.

**Now see the linter catch something.** Add `import os` as the first line of `app/main.py`, save, and run:

```bash
uv run ruff check .          # F401 `os` imported but unused
uv run ruff check --fix .    # removes it
```

The code `F401` names the rule. `uv run ruff rule F401` explains it.

---

## Step 5 – Your first test (15 min)

```bash
mkdir tests
```

Create `tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "repository"}
```

```bash
uv run pytest
```

```text
collected 1 item

tests/test_health.py .                                                   [100%]

============================== 1 passed in 1.00s ===============================
```

Each dot is one passing test. Three things to notice:

- **Names matter.** pytest only finds files called `test_*.py` and functions called `test_*`.
- **Three parts, separated by blank lines:** *arrange* (prepare), *act* (do one thing), *assert* (check the result).
- **No server is running.** `TestClient` calls the app directly in memory, so tests are fast and need no port.

### Make it fail on purpose

A test you have never seen fail proves little. In `app/main.py` change `"ok"` to `"broken"`, then run `uv run pytest`:

```text
>       assert response.json() == {"status": "ok", "service": "repository"}
E         Differing items:
E         {'status': 'broken'} != {'status': 'ok'}
tests/test_health.py:9: AssertionError
```

Read it like this: `>` is the line that failed, `E` explains why (the **actual** value is on the left,
the **expected** one on the right), and the last line says where. The line number may differ in yours.

Change it back to `"ok"` and run again.

---

## Step 6 – Fixtures and the async client (25 min)

Every test will need a client, so you don't want to create one in each test. A **fixture** is a function that prepares
something for tests. A test gets it by naming it as a parameter.

```mermaid
sequenceDiagram
    participant P as pytest
    participant F as client fixture
    participant T as test_health_returns_ok(client)
    P->>P: the test has a parameter "client"
    P->>F: run up to yield
    F-->>P: AsyncClient
    P->>T: call the test with it
    T-->>P: passed or failed
    P->>F: run the rest (clean up)
```

Create `tests/conftest.py`. pytest loads this file by itself, so you never import it:

```python
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

| Line | Why |
| --- | --- |
| `anyio_backend` | Runs async tests on `asyncio`, as Uvicorn does |
| `ASGITransport(app=app)` | Sends requests straight to your app instead of over the network |
| `base_url="http://test"` | A made-up address; httpx needs one, but nothing connects to it |
| `yield ac` | Before it is setup; after it is clean-up, which closes the client |

Replace **all** of `tests/test_health.py`:

```python
import pytest
from httpx import AsyncClient


async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "repository"}


async def test_health_rejects_post(client: AsyncClient) -> None:
    response = await client.post("/health")

    assert response.status_code == 405


@pytest.mark.parametrize("path", ["/healthz", "/Health", "/does-not-exist"])
async def test_unknown_paths_return_404(client: AsyncClient, path: str) -> None:
    response = await client.get(path)

    assert response.status_code == 404
```

```bash
uv run pytest -v
```

```text
tests/test_health.py::test_health_returns_ok PASSED                      [ 20%]
tests/test_health.py::test_health_rejects_post PASSED                    [ 40%]
tests/test_health.py::test_unknown_paths_return_404[/healthz] PASSED     [ 60%]
tests/test_health.py::test_unknown_paths_return_404[/Health] PASSED      [ 80%]
tests/test_health.py::test_unknown_paths_return_404[/does-not-exist] PASSED [100%]
```

Three functions, five tests: `parametrize` runs the last one once per path.

> **Why switch to async?** From Day 11 your database code is async. With an async client, the test, the app and
> the database can all share one event loop. Remember the `await`: without it you get a coroutine, not a response.

---

## Step 7 – A Makefile for short commands (15 min)

Create a file named `Makefile` (no extension) in `backend/services/repository`:

```makefile
.DEFAULT_GOAL := help
.PHONY: help install dev test lint format check

help:     ## Show this list
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## *' '{printf "  make %-9s %s\n", $$1, $$2}'

install:  ## Install dependencies from uv.lock
	uv sync --locked

dev:      ## Run the service with auto-reload
	uv run fastapi dev app/main.py

test:     ## Run the tests
	uv run pytest

lint:     ## Check style and formatting (changes nothing)
	uv run ruff check .
	uv run ruff format --check .

format:   ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .

check: lint test  ## Everything CI will check
```

> ⚠️ **Indent the commands with a real Tab**, not spaces. Spaces give the error `missing separator`.
> In VS Code, click *Spaces: 4* in the status bar → *Indent Using Tabs*.

- `check: lint test` means "first run `lint`, then `test`". If `lint` fails, `test` doesn't run.
- `.PHONY` says these are command names, not files that make should create.
- `lint` only reports and `format` changes files. CI must never rewrite your code, so it uses `lint`.

```bash
make          # lists the commands
make format
make check    # must pass
```

### See what CI will see

Every command ends with an **exit code**: `0` means success, anything else means failure. That number is how GitHub
decides between ✅ and ❌ tomorrow.

```bash
make check; echo "exit code: $?"     # 0
```

Break the test again as in Step 5 and rerun: the exit code is now `2`. Then change it back.

---

## Step 8 – VS Code integration (10 min, optional)

Install the **Ruff** extension (`charliermarsh.ruff`). Then add these keys inside the existing outer `{ }`
of `.vscode/settings.json`, with a comma after the existing `]`:

```json
"[python]": {
  "editor.defaultFormatter": "charliermarsh.ruff",
  "editor.formatOnSave": true
},
"python.testing.pytestEnabled": true,
"python.testing.cwd": "${workspaceFolder}/backend/services/repository"
```

Run *Python: Select Interpreter* and choose `backend/services/repository/.venv/bin/python`. Python files are now
formatted when you save, and the **Testing** panel (flask icon) can run or debug a single test.

---

## Step 9 – Commit, PR, merge (15 min)

First update `docs/backend-plan.md`: tick the days you have finished and change the Day 3 line to

```markdown
- [ ] **Day 3 – Tooling and tests** → step-by-step: [day-03-tooling-tests.md](day-03-tooling-tests.md)
```

Then, from the repo root:

```bash
cd ~/Projects/ea-compass
git status -sb

git add backend/services/repository
git diff --staged --stat
git commit -m "Add ruff, pytest and health tests"

git add docs .vscode
git commit -m "Add Day 3 guide and editor settings"
```

In the first `--stat` you should see only `Makefile`, `app/main.py`, `pyproject.toml`, `uv.lock` and the two files in `tests/`.

```bash
git push -u origin backend/day-03
gh pr create --base main --title "Day 3: ruff, pytest and health tests"
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull
```

> **The green check on this PR does not include your new tests.** "Test & build" is still only the frontend workflow.
> That gap is what Day 4 closes.

---

## Checklist

- [ ] `ruff`, `pytest` and `httpx` in the `dev` group; `uv.lock` updated
- [ ] ruff and pytest configured in `pyproject.toml`
- [ ] Saw ruff report a problem, then fix it
- [ ] Saw a test fail, read the message, fixed it
- [ ] `client` fixture in `tests/conftest.py`
- [ ] Five tests pass
- [ ] `make` lists the commands and `make check` passes
- [ ] Day 3 PR squash-merged

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'app'` | `pythonpath` is missing, or you're in the wrong folder | Check Step 3; run from `backend/services/repository` |
| `collected 0 items` | A file or function name doesn't start with `test_` | Rename it |
| `fixture 'client' not found` | `conftest.py` is misspelled or outside `tests/` | It must be `tests/conftest.py` |
| Every async test is an `ERROR` | `anyio_mode = "auto"` is missing | Check Step 3 |
| `'coroutine' object has no attribute 'status_code'` | Missing `await` | `await client.get(…)` |
| `Makefile:…: *** missing separator` | Spaces instead of a Tab | Indent with a real Tab |
| `make: *** No rule to make target 'check'` | Wrong folder | `cd backend/services/repository` |
| `make: *** [test] Error 1` | Not a make problem: the command above it failed | Read the output above that line |
| `VIRTUAL_ENV=… does not match` warning | The terminal has another virtual environment active | Harmless; `deactivate` hides it |

---

## Stretch goals (if you have time)

1. **Run fewer tests** – `uv run pytest -k post` (matching names), `-x` (stop at the first failure),
   `--lf` (only the ones that failed last time).
2. **Test first** – write a test for `GET /version` returning `{"version": "0.1.0"}`, watch it fail with 404,
   then write the endpoint. This is test-driven development in miniature.
3. **Use the debugger** – set a breakpoint in a test, choose *Debug Test* in the Testing panel and inspect `response`.

---

## What you learned

- A **linter** finds likely mistakes; a **formatter** settles layout. Ruff does both.
- A test **arranges, acts and asserts**, and you should see it fail once before you trust it.
- A **fixture** prepares what a test needs; `conftest.py` shares it between test files.
- Tests call the FastAPI app **in memory**, with no running server.
- **Exit codes** are how tools, and soon CI, know whether a command succeeded.

**Next:** Day 4 – GitHub runs your lint and tests on every pull request, and blocks merging when they fail.
