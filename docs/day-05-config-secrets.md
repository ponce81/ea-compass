# Day 5 – Configuration, secrets and pre-commit hooks

**Part of:** [backend-plan.md](backend-plan.md) · Phase 0 – Foundations
**Time:** about 2 hours
**Goal:** the service reads its settings from the environment, secrets never reach Git, and your Mac checks
every commit before it's made.

✅ **Done when** changing `.env` changes the service's behaviour without a code change, and a commit containing a
fake AWS key or a fake Neon connection string is refused.

---

## What you build today

```mermaid
flowchart LR
    subgraph sources["Where settings come from (highest priority first)"]
        ev["1 · environment variables<br/>CI, Docker, AWS"]
        df["2 · .env file<br/>your laptop only, never committed"]
        dv["3 · defaults in the code"]
    end
    ev --> s["Settings class<br/>app/config.py<br/>(Pydantic validates)"]
    df --> s
    dv --> s
    s -- "invalid?" --> stop["❌ service refuses to start<br/>with a clear message"]
    s --> app["FastAPI app<br/>+ Depends(get_settings)"]
```

**The idea (from the "12-factor app"):** the *code* is the same everywhere. What differs between your laptop,
CI, DEV and PROD (database address, log level, allowed origins) comes from the *environment*. The same Docker
image you build on Day 31 then runs everywhere, just with different variables.

| Setting | Laptop | CI (GitHub Actions) | DEV / PROD (AWS) |
| --- | --- | --- | --- |
| `ENV` | `local` (default) | `test` (set by the tests) | `dev` / `prod` in the task definition |
| `LOG_LEVEL` | `.env` | default | task definition |
| `DATABASE_URL` 🔒 | `.env` (local Postgres) | service container, Day 13 | **Secrets Manager**, Day 38 |
| Neon direct URL for migrations 🔒 | `.env` | **GitHub environment secret**, Day 16 | – |

🔒 = a secret: it must never appear in Git, logs or error messages.

---

## Step 1 – Start today's branch (5 min)

```bash
cd ~/Projects/ea-compass
git switch main && git pull
git switch -c backend/day-05
cd backend/services/repository
```

---

## Step 2 – The Settings class (20 min)

```bash
uv add pydantic-settings
```

It was already installed as part of `fastapi[standard]`. Add it anyway, because your code imports it directly
(same reason as httpx on Day 3).

Create `app/config.py`:

```python
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Service configuration, read from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["local", "test", "dev", "prod"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]
    database_url: SecretStr | None = None  # required from Day 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

| Piece | What it does |
| --- | --- |
| `BaseSettings` | A Pydantic model that fills its fields from **environment variables**. Field `log_level` reads `LOG_LEVEL` (upper or lower case both work) |
| `env_file=".env"` | Also reads `.env` in the folder you start the service from, if there is one. Real environment variables win |
| `extra="ignore"` | Unknown keys in `.env` (e.g. ones for other tools) don't cause an error |
| `Literal[...]` | Only these values are allowed. `ENV=production` is a typo, and the service refuses to start |
| `list[str]` | Given as JSON in the environment: `CORS_ORIGINS=["https://a.com","http://localhost:5173"]` |
| `SecretStr` | Prints as `**********` in logs, errors and `repr()`. The real value only comes out via `.get_secret_value()` |
| `@lru_cache` | Reads the environment **once**; every later call returns the same object |

> This is your first Pydantic model. From Day 6, every API model works the same way: typed fields, validation
> and clear errors.

---

## Step 3 – `.env` and `.env.example` (15 min)

Two files with different jobs:

| File | Contains | In Git? |
| --- | --- | --- |
| `.env` | **Your** real values, including secrets | ❌ never, already in `.gitignore` |
| `.env.example` | Every key, with harmless example values and comments | ✅ yes: it documents what the service needs |

There is a catch. Check your `.gitignore`:

```bash
git check-ignore -v .env.example
# .gitignore:10:.env.*	.env.example     ← the rule ".env.*" hides .env.example too
```

Add an exception directly **below** the `.env.*` line in the root `.gitignore`:

```gitignore
.env
.env.*
!.env.example
```

`!` means "but not this one". Run `git check-ignore -v .env.example` again: it now prints nothing, so the file is
no longer ignored.

Create `backend/services/repository/.env.example`:

```bash
# Copy to .env and adjust: cp .env.example .env
# Real values never go into this file. It is committed to Git.

# local | test | dev | prod
ENV=local

# DEBUG | INFO | WARNING | ERROR
LOG_LEVEL=INFO

# JSON list of origins allowed to call the API from a browser
CORS_ORIGINS=["http://localhost:5173"]

# Needed from Day 10. Local Docker Postgres; Neon URLs only go into .env
# DATABASE_URL=postgresql+asyncpg://repo:repo@localhost:5432/repo
```

Then create your own copy:

```bash
cp .env.example .env
git status --short     # .env.example shows up, .env does not
```

---

## Step 4 – Use the settings in the app (20 min)

Replace `app/main.py`:

```python
import logging
from typing import Annotated

from fastapi import Depends, FastAPI

from app.config import Settings, get_settings

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="EA Compass – Repository Service",
    version="0.1.0",
    description="Capabilities, applications, data objects and technologies.",
    docs_url=None if settings.env == "prod" else "/docs",
    redoc_url=None if settings.env == "prod" else "/redoc",
)

logger.info("Starting repository service (env=%s)", settings.env)


@app.get("/health", tags=["ops"])
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, str]:
    """Liveness check for load balancers and monitoring."""
    return {"status": "ok", "service": "repository", "env": settings.env}
```

Two ways of using settings, for two situations:

| Where | How | Why |
| --- | --- | --- |
| While the app is being **built** (logging, docs URL) | `settings = get_settings()` at module level | Happens once at startup, before any request |
| Inside an **endpoint** | `Depends(get_settings)` parameter | Tests can swap it for other settings (Step 5). This is FastAPI's **dependency injection** |

`Annotated[Settings, Depends(get_settings)]` reads as: "this parameter is a `Settings`, and FastAPI gets it by calling
`get_settings()`". You'll write the same pattern for the database session (Day 11) and the logged-in user (Day 49).

### Change behaviour without changing code

```bash
make dev
curl localhost:8000/health            # {"status":"ok","service":"repository","env":"local"}
```

Stop the server (Ctrl+C) after each experiment, edit `.env`, start it again:

| Edit in `.env` | Then | You see |
| --- | --- | --- |
| `ENV=prod` | `curl localhost:8000/health` and open `/docs` | `"env":"prod"`, and `/docs` is **404**: no public API browser in production |
| `LOG_LEVEL=WARNING` | look at the startup output | the line `Starting repository service` is gone |
| `ENV=production` | `make dev` | the service **refuses to start**: |

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
env
  Input should be 'local', 'test', 'dev' or 'prod' [type=literal_error, input_value='production', input_type=str]
```

This is **fail fast**: a wrong setting stops the service at startup, with a message that names the problem.
It doesn't fail an hour later on some request in production.

Environment variables beat `.env`. Try it without editing the file:

```bash
ENV=dev make dev                      # "env":"dev", whatever .env says
```

Set `.env` back to `ENV=local` and `LOG_LEVEL=INFO`.

---

## Step 5 – Tests that don't depend on your `.env` (20 min)

CI has no `.env`, and your laptop's `.env` changes all the time. Tests must give the same result everywhere,
so they build their **own** settings.

Replace `tests/conftest.py`:

```python
from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings, get_settings
from app.main import app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def test_settings() -> Iterator[Settings]:
    settings = Settings(_env_file=None, env="test")
    app.dependency_overrides[get_settings] = lambda: settings
    yield settings
    app.dependency_overrides.clear()


@pytest.fixture
async def client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

- `Settings(_env_file=None, env="test")` ignores `.env` and sets values directly.
- `app.dependency_overrides[get_settings] = …` tells FastAPI: "wherever an endpoint asks for `get_settings`,
  give it this instead". That's what `Depends` buys you.
- `client` now asks for `test_settings`, so **every** API test gets the override. Fixtures can use other fixtures.

In `tests/test_health.py`, the expected response now includes the environment:

```python
    assert response.json() == {"status": "ok", "service": "repository", "env": "test"}
```

Create `tests/test_config.py` to test the settings themselves:

```python
import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults_without_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENV", raising=False)

    settings = Settings(_env_file=None)

    assert settings.env == "local"
    assert settings.log_level == "INFO"
    assert settings.database_url is None


def test_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv(
        "CORS_ORIGINS", '["https://dev.example.com", "http://localhost:5173"]'
    )
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@host/db")

    settings = Settings(_env_file=None)

    assert settings.env == "dev"
    assert settings.cors_origins == ["https://dev.example.com", "http://localhost:5173"]
    assert "secret" not in repr(settings)
    assert settings.database_url is not None
    assert settings.database_url.get_secret_value().endswith("@host/db")


def test_rejects_unknown_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "production")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
```

`monkeypatch` is a built-in pytest fixture. It sets environment variables for one test and restores them afterwards,
so tests can't affect each other.

```bash
make check            # 8 passed
```

---

## Step 6 – Secrets and variables on GitHub (15 min)

Soon your workflows need configuration too: the Neon URL for migrations (Day 16), AWS role names, URLs.
GitHub stores them in three places (**Settings → Secrets and variables → Actions**):

| Kind | Visible? | Use for | Read in a workflow as |
| --- | --- | --- | --- |
| **Variable** | Yes, anyone with access can read it | Non-secret config: region, bucket name, URLs | `${{ vars.NAME }}` |
| **Secret** | Never, not even to you after saving; masked as `***` in logs | Passwords, tokens, connection strings | `${{ secrets.NAME }}` |
| **Environment** secret/variable | Like the above, but only for jobs that declare `environment: dev` (or `prod`) | Values that differ per deployment target | the same, in an environment job |

A workflow passes them to your code as environment variables, so your `Settings` class reads them without any changes:

```yaml
    env:
      DATABASE_URL: ${{ secrets.DATABASE_URL_DIRECT }}
```

> **Your AWS setup has no secrets in GitHub at all.** The deploy jobs log in with **OIDC**: GitHub proves *which repo
> and branch* is asking, and AWS hands out credentials that last one hour. Nothing long-lived to steal. Look for
> `role-to-assume` in `deploy.yml`.

**Turn on GitHub's own safety net.** Go to **Settings → Advanced Security** (*Code security* on older layouts) and
make sure **Secret Protection** and **Push protection** are enabled. Both are free for public repositories.
GitHub then rejects a `git push` that contains a known secret format. It works on the server, so it catches what
your laptop misses.

---

## Step 7 – pre-commit: checks before every commit (20 min)

**pre-commit** runs small checks on the files you stage, every time you run `git commit`. If a check fails, the
commit isn't made.

```mermaid
flowchart LR
    c["git commit"] --> h{"pre-commit hooks<br/>on staged files"}
    h --> w["whitespace,<br/>end of file"] & y["YAML valid"] & r["ruff check<br/>+ format"] & g["gitleaks:<br/>secrets?"]
    w & y & r & g --> ok{"all passed?"}
    ok -- yes --> done["✅ commit created"]
    ok -- "no / files fixed" --> back["❌ no commit<br/>review, git add, commit again"]
```

Install the tool once per Mac (uv puts it on your `PATH`):

```bash
uv tool install pre-commit
pre-commit --version
```

Create `.pre-commit-config.yaml` in the **repo root**:

```yaml
# Checks that run on `git commit`. Install once per clone: pre-commit install
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-merge-conflict
      - id: check-added-large-files

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.17.7 # keep equal to ruff in backend/services/repository/uv.lock
    hooks:
      - id: ruff-check
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks
```

gitleaks knows hundreds of token formats, but in a test it did **not** catch a Neon connection string with a
password in it, and that's the secret this project will actually have. Teach it with `.gitleaks.toml` in the repo root:

```toml
# gitleaks: the built-in rules, plus one for this project's most likely leak.
[extend]
useDefault = true

[[rules]]
id = "postgres-url-with-password"
description = "PostgreSQL connection string with a real-looking password"
regex = '''postgres(?:ql)?(?:\+\w+)?://[^:@\s/]+:([^@\s]{8,})@'''
secretGroup = 1
```

It flags `postgres…://user:PASSWORD@` when the password has 8 or more characters. Local URLs like
`repo:repo@localhost` stay allowed. Use short, fake passwords for local Docker databases.

Activate the hooks in this clone and run them once on **every** file:

```bash
cd ~/Projects/ea-compass
pre-commit install                  # writes .git/hooks/pre-commit
pre-commit run --all-files
```

The first run downloads the tools (about a minute). Expect a few **Failed – files were modified by this hook**:
missing newlines at the end of `.vscode/*.json`, `src/data/schema.js` and the service README, and trailing spaces in
`backend.yml`. Run it again and everything passes. Look at what changed before committing:

```bash
git diff --stat
pre-commit run --all-files          # second run: all Passed
```

> **Like the Day 2 `pre-push` hook, `.git/hooks/` isn't shared.** Every new clone needs `pre-commit install` once.
> Add that line to the README's setup section in Step 9.

---

## Step 8 – Prove it catches secrets (10 min)

Both values below are **made up** but look real, which is what matters to the scanner. Create a throwaway file:

```bash
cd ~/Projects/ea-compass
cat > leak-test.py <<'EOF'
AWS_ACCESS_KEY_ID = "XXXXXXX"
EOF
git add leak-test.py
git commit -m "This commit must be refused"
```

```text
Detect hardcoded secrets.................................................Failed
Finding:     AWS_ACCESS_KEY_ID = "REDACTED"
RuleID:      aws-access-token
WRN leaks found: 1
```

No commit was created (`git log -1` still shows your previous one). Now the Neon case:

```bash
echo 'URL=xxxxxxneondb_owner:npg_Xk3vQ9mZt7LpR2w@ep-cool-name-123456-pooler.eu-central-1.aws.neon.tech/neondb' > leak-test.py
git add leak-test.py
git commit -m "This commit must be refused"      # RuleID: postgres-url-with-password
```

Clean up:

```bash
git restore --staged leak-test.py && rm leak-test.py
git status --short                               # leak-test.py is gone
```

> **Why not the AWS documentation key `AKIAIOSFODNN7EXAMPLE`?** gitleaks deliberately lets it through: it's
> public, and it appears in thousands of tutorials. Testing with it would make you think gitleaks is broken.

> **`git commit --no-verify` skips every hook.** Hooks protect you from mistakes, not from yourself.
> GitHub's push protection (Step 6) and gitleaks in CI (Day 52) are the next layers.

**If a real secret is ever committed:** removing it in a new commit is **not** enough, because it stays in the history.
If it was pushed, assume it's compromised: **rotate it first** (new password in Neon, new token), and clean up second.

---

## Step 9 – Commit, PR, merge (15 min)

Add a short **Setup** section to `backend/services/repository/README.md`:

```markdown
## Setup

    uv tool install pre-commit && pre-commit install   # once per clone, from the repo root
    cp .env.example .env                                 # then adjust .env
    make install
    make dev
```

Update `docs/backend-plan.md`: tick Day 4 and link this guide on the Day 5 line
(`→ step-by-step: [day-05-config-secrets.md](day-05-config-secrets.md)`).

Commit in three steps. The hooks now run on each commit:

```bash
cd ~/Projects/ea-compass
git status --short

git add .pre-commit-config.yaml .gitleaks.toml .gitignore .vscode src/data/schema.js .github/workflows/backend.yml
git commit -m "Add pre-commit hooks with ruff and gitleaks"

git add backend/services/repository
git diff --staged --stat          # no .env in the list!
git commit -m "Read settings from the environment with pydantic-settings"

git add docs
git commit -m "Add Day 5 guide"

git push -u origin backend/day-05
gh pr create --base main --title "Day 5: settings, .env.example and pre-commit hooks"
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull
```

If a commit is refused because a hook *fixed* something, it isn't an error. Run `git add` on the fixed files and
commit again.

---

## Checklist

- [ ] `app/config.py` with `Settings` and a cached `get_settings()`
- [ ] `.env.example` committed (with the `!.env.example` exception); `.env` exists locally and is **not** in Git
- [ ] `ENV=prod` in `.env` hides `/docs`; `ENV=production` stops the service with a clear error
- [ ] Endpoints get settings via `Depends`; tests override them with `dependency_overrides`
- [ ] `tests/test_config.py`: 8 tests pass with `make check`, locally and in CI
- [ ] Secret Protection and Push protection enabled on GitHub
- [ ] `pre-commit install` done; `pre-commit run --all-files` passes
- [ ] The fake AWS key and the fake Neon URL were both refused
- [ ] Day 5 PR squash-merged

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `.env` changes have no effect | `.env` isn't in the folder you start from, or an environment variable with the same name wins | Keep it in `backend/services/repository`; check `env \| grep -i log_level` |
| Changed `.env`, service shows old values | `@lru_cache` keeps the first read | Restart the server. `--reload` only watches `.py` files |
| `error parsing value for field "cors_origins"` | List not written as JSON | `CORS_ORIGINS=["http://localhost:5173"]` with double quotes |
| Tests fail locally only, with a `ValidationError` | `app/main.py` reads settings at import, so a broken `.env` breaks the test run too | Fix `.env` (the error names the field). CI is unaffected because it has no `.env` |
| `.env.example` doesn't show in `git status` | The `.env.*` rule still hides it | Put `!.env.example` *below* `.env.*` in `.gitignore` |
| `pre-commit: command not found` | uv's tool folder isn't on `PATH` | `uv tool update-shell`, then open a new terminal |
| Hooks don't run on `git commit` | `pre-commit install` not run in this clone | Run it in the repo root |
| Commit refused, "files were modified by this hook" | A hook fixed whitespace or formatting | `git add` the files, commit again |
| ruff passes in pre-commit but fails in CI (or the other way round) | Different ruff versions | Make `rev:` match the ruff version in `uv.lock`; `pre-commit autoupdate` updates all hooks |
| `git push` rejected: "Push cannot contain secrets" | GitHub push protection found something | Don't bypass it. Remove the secret from the commits (`git reset --soft` before pushing), then rotate it if it was real |

---

## Stretch goals (if you have time)

1. **See masking in action.** On a test branch, add a repository secret (`gh secret set DEMO --body hello`) and a
   step `run: echo "${{ secrets.DEMO }}"` to a workflow. The log shows `***`. Delete both afterwards.
2. **Settings for nested config.** Read about `env_nested_delimiter` in the
   [pydantic-settings docs](https://docs.pydantic.dev/latest/concepts/pydantic_settings/), e.g. `DB__POOL_SIZE=5`.
3. **A `/config` endpoint for DEV only.** It returns the settings with secrets masked, and is not registered when
   `ENV=prod`. Write the test first.
4. **Scan the whole history.** Install gitleaks (`brew install gitleaks`) and run `gitleaks git .` in the repo root to
   check every commit ever made, not just new ones.

---

## What you learned

- Configuration lives in the **environment**; the code and the Docker image stay the same everywhere.
- **pydantic-settings** turns environment variables into a validated, typed object, and refuses to start on bad values.
- `SecretStr` keeps secrets out of logs; `.env` stays local; `.env.example` documents the keys.
- **Dependency injection** (`Depends`) lets tests swap in their own settings with `dependency_overrides`.
- GitHub has **variables** (visible), **secrets** (write-only, masked) and **environments** (per target). Your AWS
  login needs none, thanks to OIDC.
- **pre-commit** checks every commit locally. **gitleaks** catches secrets, but only the formats it knows, so you
  taught it yours.
- A leaked secret is **rotated** first and cleaned up second.

**Next:** Day 6 – your first API models: the Capability entity in Pydantic, translated from `src/data/schema.js`.
