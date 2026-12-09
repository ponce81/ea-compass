# Day 1 – Python project setup and your first FastAPI endpoint

**Part of:** [backend-plan.md](backend-plan.md) · Phase 0 – Foundations
**Time:** about 1.5–2 hours
**Goal:** a FastAPI service in `backend/services/repository` that answers `GET /health` and shows its own API docs.

✅ **Done when** `curl localhost:8000/health` returns `{"status":"ok"}` and `http://localhost:8000/docs` shows the Swagger UI.

---

## What you build today

```mermaid
flowchart LR
    subgraph tools["Tooling (installed once)"]
        uv["uv<br/>Python + packages + venv"]
    end
    subgraph project["backend/services/repository"]
        venv[".venv<br/>Python 3.13 + FastAPI"]
        code["app/main.py<br/>your code"]
    end
    subgraph runtime["When it runs"]
        server["Uvicorn<br/>ASGI server, port 8000"]
        fa["FastAPI app object"]
        ep["health()<br/>your function"]
    end
    uv -- "creates & fills" --> venv
    venv -- "uv run …" --> server
    server -- "hands each request to" --> fa
    fa -- "routes GET /health to" --> ep
    code -. "defines" .-> fa
```

Three pieces work together, and it helps to keep them apart in your head:

| Piece | Role | Comparable to (Node world) |
| --- | --- | --- |
| **uv** | Installs Python, creates the virtual env, manages dependencies and the lock file | `nvm` + `npm` |
| **Uvicorn** | The web server: listens on a port, speaks HTTP, passes requests to your app (the ASGI standard) | the `vite` dev server / `node` http server |
| **FastAPI** | The framework: routing, validation, docs, serialisation | Express / Vue Router for the backend |

---

## Step 1 – Check your tools (5 min)

You already have uv (0.9.x) and Python 3.12. uv can install other Python versions for you, so the system Python doesn't matter.

```bash
uv --version            # uv 0.9.x
uv python list          # versions uv can use / has installed
uv python install 3.13  # downloads a managed Python 3.13 (once, ~30 s)
```

> **Why 3.13?** It's current and fully supported by FastAPI, Pydantic and SQLAlchemy. Anything ≥ 3.12 works for this guide.

---

## Step 2 – Create the service folder (10 min)

From the repo root, on a new branch:

```bash
cd ~/Projects/ea-compass
git switch -c backend/day-01
mkdir -p backend/services/repository
cd backend/services/repository
uv init --app --name repository-service --python 3.13 --vcs none
```

`--vcs none` stops uv from creating a nested Git repository – the folder already belongs to the ea-compass repo.

Look at what uv created:

```bash
ls -a
# .python-version  README.md  main.py  pyproject.toml
```

| File | Purpose |
| --- | --- |
| `pyproject.toml` | Project metadata and dependencies – Python's `package.json` |
| `.python-version` | Pins the Python version uv uses here (3.13) |
| `main.py` | A hello-world sample – you replace it in Step 4 |
| `README.md` | Service readme |

Open `pyproject.toml` and read it – it is short. Note `requires-python = ">=3.13"`.

---

## Step 3 – Add FastAPI (5 min)

```bash
uv add "fastapi[standard]"
```

What just happened:

```mermaid
flowchart LR
    cmd["uv add fastapi[standard]"] --> py["pyproject.toml<br/>dependency added"]
    cmd --> lock["uv.lock<br/>exact versions of everything"]
    cmd --> venv[".venv/<br/>packages installed"]
    py -. "commit" .-> git[(git)]
    lock -. "commit" .-> git
    venv -. "never commit" .-x git
```

- `[standard]` is an *extra*: it brings Uvicorn, the `fastapi` CLI and a few helpers along with FastAPI.
- **`uv.lock`** pins every package version – like `package-lock.json`. Commit it.
- **`.venv/`** is the virtual environment – like `node_modules`. Never commit it.

Check the installed versions:

```bash
uv pip list | grep -Ei "fastapi|uvicorn|pydantic|starlette"
```

You'll see **Starlette** (the web toolkit FastAPI is built on) and **Pydantic** (validation – your main topic on days 6–8) came along automatically.

---

## Step 4 – Write the app (15 min)

Remove the sample and create a package folder:

```bash
rm main.py
mkdir app
touch app/__init__.py
```

> **Why a folder `app/` instead of one `main.py`?** From Day 8 you'll add `routers/`, `models/`, `db.py` … A package from day one means imports like `from app.routers import capabilities` work without restructuring later.

Create `app/main.py`:

```python
from fastapi import FastAPI

app = FastAPI(
    title="EA Compass – Repository Service",
    version="0.1.0",
    description="Capabilities, applications, data objects and technologies.",
)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness check for load balancers and monitoring."""
    return {"status": "ok"}
```

Line by line:

| Code | Meaning |
| --- | --- |
| `app = FastAPI(...)` | The application object. Uvicorn looks for it by name (`app.main:app` = module `app/main.py`, variable `app`). Title/version/description appear in the docs. |
| `@app.get("/health")` | A **path operation decorator**: "when a GET request for `/health` arrives, call the function below". |
| `tags=["ops"]` | Groups the endpoint in the Swagger UI. |
| `-> dict[str, str]` | A return type hint. FastAPI uses hints to validate and document – this habit pays off on Day 6. |
| `return {...}` | FastAPI converts the dict to JSON and sets `Content-Type: application/json`. |
| The docstring | Shows up as the endpoint description in `/docs`. |

---

## Step 5 – Run it (10 min)

```bash
uv run fastapi dev app/main.py
```

`uv run` executes the command inside `.venv` – no need to "activate" anything. `fastapi dev` starts Uvicorn with **auto-reload** on port 8000.

The equivalent "raw" Uvicorn command (good to know – containers use this form on Day 31):

```bash
uv run uvicorn app.main:app --reload --port 8000
```

You should see something like:

```text
INFO     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO     Started reloader process …
INFO     Application startup complete.
```

---

## Step 6 – Call it (10 min)

In a **second terminal**:

```bash
curl -i localhost:8000/health
```

```text
HTTP/1.1 200 OK
content-type: application/json
…
{"status":"ok"}
```

Now try what *isn't* there:

```bash
curl -i localhost:8000/nothing          # 404 {"detail":"Not Found"}
curl -i -X POST localhost:8000/health   # 405 {"detail":"Method Not Allowed"}
```

Notice FastAPI already answers 404 and 405 correctly – and with JSON, not HTML.

What happens on each request:

```mermaid
sequenceDiagram
    participant C as curl
    participant U as Uvicorn (port 8000)
    participant F as FastAPI router
    participant H as health()

    C->>U: GET /health HTTP/1.1
    U->>F: ASGI call (scope, receive, send)
    F->>F: match path + method → health
    F->>H: call function
    H-->>F: {"status": "ok"}
    F->>F: serialise dict → JSON bytes
    F-->>U: 200 + headers + body
    U-->>C: HTTP response
    Note over F: no match → 404<br/>path matches, wrong method → 405
```

---

## Step 7 – Explore the generated docs (15 min)

Open in the browser:

| URL | What it is |
| --- | --- |
| <http://localhost:8000/docs> | **Swagger UI** – try endpoints interactively ("Try it out" → "Execute") |
| <http://localhost:8000/redoc> | **ReDoc** – a read-only, nicer-to-read view of the same API |
| <http://localhost:8000/openapi.json> | The raw **OpenAPI** spec both UIs are built from |

```mermaid
flowchart LR
    code["your code<br/>decorators + type hints + docstrings"] --> spec["/openapi.json<br/>generated at startup"]
    spec --> sw["/docs<br/>Swagger UI"]
    spec --> rd["/redoc<br/>ReDoc"]
    spec -. "Day 30" .-> gen["generated JS client<br/>for the Vue frontend"]
```

Exercise: in `openapi.json`, find your title, the `/health` path, the `ops` tag and the docstring. Everything you wrote is there – you never wrote the spec by hand.

---

## Step 8 – Watch auto-reload (5 min)

With the server still running, change the response in `app/main.py`:

```python
    return {"status": "ok", "service": "repository"}
```

Save. The server terminal prints `WatchFiles detected changes … Reloading`. Run `curl localhost:8000/health` again – the new field is there. The return type `dict[str, str]` still fits, so nothing else changes.

---

## Step 9 – VS Code setup (15 min, optional but recommended)

1. Install the **Python** extension (`ms-python.python`) – it includes debugging (debugpy) and Pylance.
2. `Cmd+Shift+P` → **Python: Select Interpreter** → choose `backend/services/repository/.venv/bin/python`.
   Imports like `from fastapi import FastAPI` should no longer be underlined.
3. Add a debug configuration to `.vscode/launch.json` (next to the existing Chrome one):

   ```json
   {
     "name": "Repository service (FastAPI)",
     "type": "debugpy",
     "request": "launch",
     "module": "uvicorn",
     "args": ["app.main:app", "--port", "8000"],
     "cwd": "${workspaceFolder}/backend/services/repository",
     "python": "${workspaceFolder}/backend/services/repository/.venv/bin/python",
     "jinja": true
   }
   ```

4. Stop the terminal server (Ctrl+C), set a breakpoint on the `return` line in `health()`, press **F5** with this configuration, then `curl localhost:8000/health`. VS Code stops at the breakpoint – inspect variables, then continue.

> The debug configuration runs **without** `--reload`: the reloader starts a child process, and breakpoints in it are unreliable.

---

## Step 10 – Git hygiene and commit (10 min)

Add Python entries to the **root** `.gitignore`:

```gitignore
# Python
.venv/
__pycache__/
*.pyc
.pytest_cache/
.ruff_cache/
```

Check that only the right files are staged:

```bash
cd ~/Projects/ea-compass
git status
```

Expected new files:

```text
backend/services/repository/.python-version
backend/services/repository/README.md
backend/services/repository/app/__init__.py
backend/services/repository/app/main.py
backend/services/repository/pyproject.toml
backend/services/repository/uv.lock
```

…and **no** `.venv/` or `__pycache__/`. Then:

```bash
git add .gitignore .vscode/launch.json backend/
git commit -m "Day 1: repository service skeleton with /health"
```

Final layout:

```text
ea-compass/
├── backend/
│   └── services/
│       └── repository/
│           ├── .python-version     # 3.13
│           ├── .venv/              # ignored
│           ├── README.md
│           ├── app/
│           │   ├── __init__.py
│           │   └── main.py         # FastAPI app + /health
│           ├── pyproject.toml
│           └── uv.lock
├── docs/
└── src/                            # Vue frontend (unchanged)
```

---

## Checklist

- [ ] `uv python install 3.13` done
- [ ] `backend/services/repository` created with `uv init --app … --vcs none`
- [ ] `fastapi[standard]` added; `uv.lock` exists
- [ ] `app/main.py` with `GET /health`
- [ ] `curl localhost:8000/health` → `{"status":"ok"}`
- [ ] Tried a 404 and a 405
- [ ] Opened `/docs`, `/redoc`, `/openapi.json`
- [ ] Saw auto-reload pick up a change
- [ ] (optional) Hit a breakpoint in VS Code
- [ ] `.gitignore` updated, committed on `backend/day-01`

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `[Errno 48] Address already in use` | Something already runs on port 8000 (often a forgotten server) | `lsof -i :8000` then `kill <PID>`, or use `--port 8001` |
| `ModuleNotFoundError: No module named 'app'` | Command started from the wrong folder | `cd backend/services/repository` first – `app.main` is resolved from the current directory |
| `Error loading ASGI app. Attribute "app" not found` | Variable isn't called `app`, or typo in `app.main:app` | The part after `:` must match the variable name in `main.py` |
| `fastapi: command not found` | Ran `fastapi` without `uv run`, or installed `fastapi` without `[standard]` | Use `uv run fastapi dev …`; re-run `uv add "fastapi[standard]"` |
| VS Code underlines `fastapi` import | Wrong interpreter selected | *Python: Select Interpreter* → the service's `.venv` |
| zsh: `no matches found: fastapi[standard]` | zsh treats `[ ]` as a glob | Keep the quotes: `uv add "fastapi[standard]"` |

---

## Stretch goals (if you have time)

1. **`async def` vs `def`** – change `def health()` to `async def health()`. Both work. Read FastAPI's
   ["Concurrency and async / await"](https://fastapi.tiangolo.com/async/) page; you'll need `async` from Day 11 (async database calls).
2. **A version endpoint** – add `GET /version` returning `{"version": app.version}`. Where does it appear in `/docs`?
3. **A path parameter preview** – add `GET /echo/{word}` with `def echo(word: str)`. Then try `def echo(word: int)` and call `/echo/abc`. You'll get a **422** – your first look at Pydantic validation, the topic of Day 6.

---

## What you learned

- **uv** manages Python versions, virtual environments, dependencies and the lock file in one tool.
- **Uvicorn** is the server; **FastAPI** is the framework; they connect through the **ASGI** standard.
- A **path operation** = HTTP method + path + Python function.
- FastAPI turns your code into an **OpenAPI** spec and interactive docs automatically.
- `.venv` stays local; `pyproject.toml` + `uv.lock` go into Git.

**Next:** Day 2 – Git & GitHub: push this branch, open your first pull request and protect `main`.
