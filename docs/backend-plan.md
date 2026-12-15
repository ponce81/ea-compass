# EA Compass – Backend Build Guide (day by day)

A learning plan for building the EA Compass backend: **Python + FastAPI + Pydantic**, **PostgreSQL on Neon**,
**containerised microservices on AWS**, frontend on **S3 (behind CloudFront)** – and, woven through all of it,
the **DevOps skills** to ship it: **Git & GitHub, pull requests, GitHub Actions, CI/CD pipelines and Docker**.
Each day is one small working unit: finish it, test it, open a pull request, merge it. Tick the boxes as you go.

---

> **Diagrams:** the Mermaid diagrams below render on GitHub, and in VS Code's Markdown preview with the
> *Markdown Preview Mermaid Support* extension (`bierner.markdown-mermaid`).
>
> **Legend:** 🔧 marks a **DevOps day** (a whole day on Git/GitHub, Actions, Docker or pipelines) or a
> **DevOps add-on** (a small extra task inside a regular day, usually 15–30 min). Don't skip the add-ons –
> they are where the pipeline grows a little every day instead of all at once in Phase 5.

## Roadmap at a glance

```mermaid
flowchart LR
    P0["<b>Phase 0</b><br/>Foundations<br/>+ Git, GitHub, first CI<br/><i>days 1–5</i>"]
    P1["<b>Phase 1</b><br/>Pydantic models<br/><i>days 6–8</i>"]
    P2["<b>Phase 2</b><br/>Docker + Postgres on Neon<br/><i>days 9–16</i>"]
    P3["<b>Phase 3</b><br/>Full domain model<br/><i>days 17–26</i>"]
    P4["<b>Phase 4</b><br/>Connect frontend<br/><i>days 27–30</i>"]
    P5["<b>Phase 5</b><br/>Containers, CI/CD & AWS<br/><i>days 31–42</i>"]
    P6["<b>Phase 6</b><br/>Microservices<br/><i>days 43–48</i>"]
    P7["<b>Phase 7</b><br/>Security & polish<br/><i>days 49–53</i>"]
    P0 --> P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7

    M0(["Milestone: every PR<br/>is tested automatically"]):::ms
    M1(["Milestone: API on laptop<br/>with real DB"]):::ms
    M2(["Milestone: UI persists data"]):::ms
    M3(["Milestone: push to main<br/>= running in AWS"]):::ms
    M4(["Milestone: production-ready"]):::ms
    P0 -.- M0
    P2 -.- M1
    P4 -.- M2
    P5 -.- M3
    P7 -.- M4
    classDef ms fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
```

## Target architecture

```mermaid
flowchart LR
    user(["👤 Consultant / client user"])

    subgraph aws["AWS eu-central-1"]
        cf["CloudFront<br/>HTTPS"]
        s3[("S3<br/>Vue build")]
        cog["Cognito<br/>user pool"]
        alb["ALB<br/>api.… HTTPS<br/>path routing"]
        subgraph ecs["ECS Fargate"]
            repo["repository-service<br/>/api/repo/*"]
            port["portfolio-service<br/>/api/portfolio/*"]
            imp["import-service<br/>/api/import/*"]
        end
        sm["Secrets Manager<br/>Neon URL"]
        ecr[("ECR<br/>images")]
        cw["CloudWatch<br/>logs & alarms"]
    end

    subgraph neon["Neon (serverless Postgres)"]
        db[("PostgreSQL<br/>branches: main = prod, dev")]
    end

    gh["GitHub Actions<br/>OIDC"]

    user --> cf --> s3
    user -- "login" --> cog
    user -- "REST + JWT" --> alb
    alb --> repo & port & imp
    repo & port & imp --> db
    port -. "HTTP: app names" .-> repo
    imp -. "validated upserts" .-> repo
    sm -. "injected at start" .-> ecs
    ecs -. logs .-> cw
    gh -- "push image" --> ecr -. pull .-> ecs
    gh -- "sync dist/" --> s3
```

*Phase 0–4 run all of this as **one** service on your laptop; Phase 5 moves it to AWS; Phase 6 splits it into three.*

**Tech stack:** Python 3.12+, `uv` (package manager), FastAPI, Pydantic v2, pydantic-settings,
SQLAlchemy 2.0 (async) + asyncpg, Alembic (migrations), pytest + httpx, ruff, Docker + Docker Compose,
GitHub Actions, Terraform.

**Approach:** start with **one service** (repository-service) and split into microservices in Phase 6.
Boundaries are much easier to cut once you know the domain; splitting on day 1 means learning Docker
networking before FastAPI.

**Repo layout (monorepo next to the frontend):**

```text
.github/
  workflows/
    frontend.yml            # today's deploy.yml, renamed on Day 19
    backend.yml             # created on Day 4, grows every phase
  dependabot.yml            # Day 7
  pull_request_template.md  # Day 2
backend/
  libs/common/            # shared: settings, db session, auth, tenant context, errors
  services/repository/    # capabilities, applications, technologies, data objects, interfaces…
    Dockerfile            # Day 31
  services/portfolio/     # projects, investments, plateaus/roadmap, KPIs
  services/importer/      # Excel import/export
  docker-compose.yml      # local Postgres + services (Day 10, extended Day 32)
infra/terraform/          # extend the existing configuration
```

---

## The DevOps track

You already have a working pipeline: `.github/workflows/deploy.yml` tests and builds the Vue app and
deploys it to S3. This track teaches you how it works by building the same thing for the backend,
one piece at a time.

### The big picture: from your laptop to AWS

```mermaid
flowchart LR
    subgraph laptop["💻 Laptop"]
        code["edit code"] --> commit["git commit<br/>on a branch"]
        dock["docker compose up<br/>(same containers as prod)"]
    end
    subgraph github["GitHub"]
        branch["branch<br/>backend/day-NN"] --> pr["Pull request"]
        pr --> ci{"CI checks<br/>(GitHub Actions)"}
        ci -- "green ✅" --> merge["merge to main"]
        ci -- "red ❌" --> code
        merge --> tag["tag v1.2.0<br/>= release"]
    end
    subgraph cd["CD (GitHub Actions)"]
        dev["deploy to DEV"]
        prod["deploy to PROD<br/>(after approval)"]
    end
    commit -- "git push" --> branch
    merge --> dev
    tag --> prod
```

- **CI – Continuous Integration:** every change is automatically linted, tested and built *before* it is merged.
  The goal: `main` is always working.
- **CD – Continuous Delivery/Deployment:** every merged change is automatically packaged and deployed
  (to DEV automatically, to PROD on a release tag). The goal: deploying is boring and repeatable.
- **Docker** makes "it works on my machine" true everywhere: the same image runs on your laptop, in CI and in AWS.

### Vocabulary you'll meet

| Term | What it is | You learn it on |
| --- | --- | --- |
| **Commit / branch** | A snapshot of the code / a movable line of snapshots | Day 1–2 |
| **Remote (`origin`)** | The copy of the repo on GitHub | Day 2 |
| **Pull request (PR)** | A request to merge a branch into `main`, with review and checks | Day 2 |
| **Branch protection / ruleset** | GitHub rules for `main`: "only via PR", "checks must pass" | Day 2, 4 |
| **Workflow** | A YAML file in `.github/workflows/` that GitHub runs on an event | Day 4 |
| **Event / trigger** | What starts a workflow: `push`, `pull_request`, tag, manual (`workflow_dispatch`) | Day 4, 16 |
| **Job / step / runner** | A job runs on a fresh VM (*runner*); it is a list of steps; jobs run in parallel unless `needs:` | Day 4 |
| **Action** | A reusable step (`uses: actions/checkout@v4`) | Day 4 |
| **Secret / variable** | Encrypted (or plain) values a workflow can read; never in the code | Day 5, 16 |
| **Cache / artifact** | Files kept between runs (speed) / files passed between jobs (results) | Day 8, 19 |
| **Image / container** | A packaged app + OS files / a running instance of an image | Day 9 |
| **Volume / port mapping** | Where a container keeps data / how you reach it from outside | Day 9 |
| **Compose** | Several containers defined in one YAML file, started together | Day 10, 32 |
| **Service container** | A container (e.g. Postgres) that runs next to a CI job | Day 13 |
| **Dockerfile / layer** | The recipe for an image / each recipe step, cached separately | Day 31 |
| **Registry (ECR)** | Where images are stored so servers can pull them | Day 35 |
| **OIDC** | How GitHub proves to AWS who it is – no AWS keys stored in GitHub | Day 35 |
| **Environment** | A GitHub deployment target (`dev`, `prod`) with its own secrets and approval rules | Day 39–40 |
| **Release / semantic version** | A tagged, named version (`v1.2.0`) with release notes | Day 40 |
| **Rollback** | Going back to the previous working version | Day 40 |
| **Matrix / reusable workflow** | One job definition run for many inputs / a workflow other workflows call | Day 48 |

### How the backend pipeline grows

```mermaid
flowchart LR
    d2["Day 2<br/>PRs + protected main"] --> d4["Day 4<br/>CI: lint + test"]
    d4 --> d13["Day 13<br/>CI with real Postgres<br/>+ migration check"]
    d13 --> d19["Day 19<br/>faster, smarter CI<br/>paths · cache · concurrency"]
    d19 --> d33["Day 33<br/>build + scan<br/>Docker image"]
    d33 --> d35["Day 35<br/>push image to ECR<br/>(OIDC)"]
    d35 --> d39["Day 39<br/>auto-deploy to DEV"]
    d39 --> d40["Day 40<br/>releases to PROD<br/>approval + rollback"]
    d40 --> d48["Day 48<br/>one pipeline,<br/>many services"]
    d48 --> d52["Day 52<br/>secure supply chain"]
```

---

## Phase 0 – Foundations (days 1–5)

**How a request travels through FastAPI.** Everything you build in Phases 0–2 is one of these boxes.
`Depends(...)` is FastAPI's dependency injection: each dependency runs before your endpoint and can be swapped in tests.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (Vue)
    participant MW as Middleware<br/>CORS · request-id · logging
    participant R as Router<br/>(path operation)
    participant D as Dependencies<br/>settings · DB session · tenant · user
    participant S as Service<br/>business rules
    participant Repo as Repository<br/>SQLAlchemy queries
    participant DB as Postgres (Neon)

    C->>MW: PATCH /tenants/acme/capabilities/C1.2 {json}
    MW->>R: request
    R->>D: resolve Depends(...)
    D-->>R: session, tenant_id, current_user
    Note over R: Pydantic parses body → CapabilityUpdate<br/>invalid? → 422 automatically
    R->>S: update(tenant_id, id, data)
    S->>Repo: get + apply changes
    Repo->>DB: SELECT … / UPDATE … WHERE tenant_id = :t
    DB-->>Repo: row
    Repo-->>S: ORM object
    S-->>R: ORM object
    Note over R: response_model=CapabilityRead<br/>ORM → Pydantic → camelCase JSON
    R-->>C: 200 {json}
```

- [✅] **Day 1 – Python project setup** → step-by-step: [day-01-fastapi-setup.md](day-01-fastapi-setup.md)
  - Install `uv`, create `backend/services/repository`, Python 3.12+, add FastAPI and uvicorn.
  - A single `GET /health` endpoint; run it with `uvicorn --reload`.
  - Open `/docs` to see the automatically generated Swagger UI.
  - *Learn:* ASGI, path operations, auto-generated OpenAPI.
  - ✅ Done when `curl localhost:8000/health` returns `{"status":"ok"}`.

- [✅] **Day 2 – 🔧 Git & GitHub: your first pull request** → step-by-step: [day-02-git-github.md](day-02-git-github.md)
  - Mental model first: working tree → staging area (`git add`) → commit → branch → remote (`origin`).
    Practise `git status`, `git diff`, `git diff --staged`, `git log --oneline --graph`.
  - Install the GitHub CLI (`brew install gh`, `gh auth login`).
  - Push yesterday's branch (`git push -u origin backend/day-01`) and open a PR (`gh pr create --fill`).
    Read your own diff in the *Files changed* tab like a reviewer would.
  - Merge with **squash** (`gh pr merge --squash --delete-branch`), then `git switch main && git pull`.
  - Add `.github/pull_request_template.md` (what / why / how tested / checklist).
  - Protect `main` (*Settings → Rules → Rulesets*): no direct pushes, changes only through a PR.
    Note: pushing to `main` already deploys the frontend to DEV – one more reason to go through PRs.
    *(On a private repo with a free plan some rules are not enforced; keep the habit anyway.)*
  - From now on: **one branch + one PR per day** (`backend/day-NN`).
  - *Learn:* why small PRs, squash vs merge commits, good commit messages, `git restore` / `git stash` to undo.
  - ✅ Done when Day 1 is merged into `main` through a PR, and a direct `git push origin main` is rejected.

- [✅] **Day 3 – Tooling and tests** → step-by-step:  [day-03-tooling-test.md](day-02-tooling-test.md)
  - Add ruff (lint + format), pytest, httpx `AsyncClient`.
  - Write a test for `/health`; add a `Makefile` or `justfile` with `dev`, `test`, `lint`.
  - *Learn:* FastAPI test client, pytest fixtures.
  - ✅ Done when `make test` passes.

- [✅] **Day 4 – 🔧 Your first GitHub Actions workflow (backend CI)** → step-by-step: [day-04-github-actions-ci.md](day-04-github-actions-ci.md)
  - Read the existing `.github/workflows/deploy.yml` top to bottom and annotate it: `on`, `jobs`, `runs-on`,
    `steps`, `uses` vs `run`, `needs`, `if`, `permissions`, `env`.
  - Create `.github/workflows/backend.yml` that runs the same commands as `make lint test`:

    ```yaml
    name: Backend
    on:
      pull_request:
        paths: ["backend/**", ".github/workflows/backend.yml"]
      push:
        branches: [main]
        paths: ["backend/**", ".github/workflows/backend.yml"]
    permissions:
      contents: read
    jobs:
      test:
        runs-on: ubuntu-latest
        defaults:
          run:
            working-directory: backend/services/repository
        steps:
          - uses: actions/checkout@v4
          - uses: astral-sh/setup-uv@v6     # installs uv; uv installs Python from .python-version
            with:
              enable-cache: true
          - run: uv sync --locked            # fails if uv.lock is out of date
          - run: uv run ruff check .
          - run: uv run ruff format --check .
          - run: uv run pytest
    ```

  - Break it on purpose: push a failing test, watch the red ❌ on the PR, read the log (`gh run view --log-failed`), fix it.
  - Make the `test` job a **required status check** in the `main` ruleset.
  - *Learn:* workflow → job → step; runners are fresh VMs (nothing is installed unless a step installs it);
    `gh run list` / `gh run watch`; re-running a failed job.
  - ✅ Done when a PR with a failing test cannot be merged and a green one can.

```mermaid
flowchart LR
    ev["event<br/>pull_request"] --> wf["workflow<br/>backend.yml"]
    wf --> job["job: test<br/>runs-on: ubuntu-latest<br/>(fresh VM)"]
    job --> s1["step: checkout"] --> s2["step: setup-uv"] --> s3["step: uv sync"] --> s4["step: ruff"] --> s5["step: pytest"]
    s5 --> st{"exit code"}
    st -- "0" --> ok["✅ check passes"]
    st -- "≠ 0" --> bad["❌ check fails<br/>merge blocked"]
```

- [✅] **Day 5 – Configuration with pydantic-settings** → step-by-step: [day-05-config-secrets.md](day-05-config-secrets.md)
  - `Settings` class (`DATABASE_URL`, `ENV`, `CORS_ORIGINS`, `LOG_LEVEL`) read from `.env`; `.env` is already in `.gitignore`.
  - Expose settings through dependency injection (`Depends(get_settings)`).
  - 🔧 *DevOps:* commit a `.env.example` with every key and fake values. Add **pre-commit** hooks
    (ruff + `gitleaks`) so formatting errors and accidentally pasted secrets are caught *before* you commit.
    Read how GitHub *secrets* and *variables* work – the same `Settings` class will read them in CI and AWS.
  - *Learn:* 12-factor config, FastAPI dependencies, why config lives in the environment, not the code.
  - ✅ Done when changing `.env` changes behaviour without a code change, and committing a fake AWS key is blocked.

## Phase 1 – Pydantic models from the frontend's data (days 6–8)

**One entity, four Pydantic models, one ORM model.** Pydantic models describe the *API contract*;
the ORM model describes the *table*. They look similar but change for different reasons, so keep them apart.

```mermaid
classDiagram
    direction LR
    class CapabilityBase {
        name: str
        level: Literal[1, 2]
        parent_id: str | None
        maturity: int 1..5
        target_maturity: int 1..5
        importance: Importance
        owner: str
        description: str
    }
    class CapabilityCreate {
        id: str | None — server generates if empty
    }
    class CapabilityUpdate {
        every field optional
        → PATCH semantics
    }
    class CapabilityRead {
        id: str
        tenant_id: str
        updated_at: datetime
        model_config: from_attributes, camelCase aliases
    }
    class CapabilityORM {
        <<SQLAlchemy table: capabilities>>
        tenant_id PK/FK
        id PK
        parent_id FK
        …columns
    }
    CapabilityBase <|-- CapabilityCreate : request body POST
    CapabilityBase <|-- CapabilityRead : response body
    CapabilityUpdate ..> CapabilityORM : model_dump exclude_unset → setattr
    CapabilityORM ..> CapabilityRead : model_validate orm
```

`schema.js` (frontend) → `CapabilityBase` (validation rules) → `CapabilityORM` (storage) is the mapping you repeat for every entity in Phase 3.

- [✅] **Day 6 – First entity: Capability** → step-by-step: [day-06-capability-models.md](day-06-capability-models.md)
  - Translate the `Capabilities` entry in `src/data/schema.js` into Pydantic models:
    `CapabilityBase`, `CapabilityCreate`, `CapabilityUpdate` (all optional), `CapabilityRead`.
  - Enums (`importance`, `level`) as `Enum`/`Literal`; constraints like `Field(ge=1, le=5)` for maturity.
  - *Learn:* validation; why create, update and read models differ; `model_config`.

- [✅] **Day 7 – camelCase and validators** → step-by-step: [day-07-camelcase-validators.md](day-07-camelcase-validators.md)
  - The frontend uses `parentId`, `targetMaturity`; Python uses snake_case. Configure
    `alias_generator=to_camel` so the JSON matches the frontend exactly.
  - Add a `@model_validator` rule, e.g. a level-1 capability must not have a parent.
  - 🔧 *DevOps:* add `.github/dependabot.yml` for three ecosystems – `uv` (backend), `npm` (frontend) and
    `github-actions` (the actions in your workflows). Dependabot opens PRs; your CI tests them; you merge.
  - ✅ Done when unit tests confirm invalid input is rejected with clear messages.

- [ ] **Day 8 – In-memory CRUD API**
  - `GET/POST/PATCH/DELETE /capabilities` with a dict as temporary storage, organised with `APIRouter`.
  - Proper status codes (201, 404, 422), `HTTPException`.
  - 🔧 *DevOps:* add `pytest-cov`; in CI write the coverage summary to `$GITHUB_STEP_SUMMARY` and upload
    the HTML report as an **artifact** (`actions/upload-artifact`). Download it from the run page once.
  - ✅ Done when you can create, edit and delete capabilities in the Swagger UI.

## Phase 2 – Docker and PostgreSQL on Neon (days 9–16)

**Where your database lives in each environment.** Neon *branches* are copy-on-write clones of a database,
so a dev or per-PR database is created in seconds and costs almost nothing.

```mermaid
flowchart TB
    subgraph laptop["💻 Laptop"]
        app1["FastAPI --reload"]
        pg[("Postgres 17<br/>docker compose")]
        app1 --> pg
    end

    subgraph neon["Neon project: ea-compass (EU region)"]
        main[("branch: main<br/>= PROD")]
        dev[("branch: dev")]
        main -- "branch from" --> dev
    end

    subgraph ci["GitHub Actions"]
        svc[("Postgres 17<br/>service container<br/>(per CI run)")]
        mig["alembic upgrade head<br/>(DIRECT connection)"]
    end

    subgraph ecs["ECS tasks"]
        appdev["services DEV"]
        appprod["services PROD"]
    end

    app1 -. "optional: test against dev" .-> dev
    mig -- "PR checks" --> svc
    mig -- "deploy" --> dev & main
    appdev -- "POOLED connection<br/>(-pooler host, PgBouncer)" --> dev
    appprod -- "POOLED connection" --> main
```

**Multi-tenancy – the path you take.** Start simple (Day 15), harden later (Day 50):

```mermaid
flowchart LR
    A["<b>Step 1 · Day 15</b><br/>Shared tables<br/><code>tenant_id</code> column<br/>filtered by a dependency"]
    B["<b>Step 2a · Day 50</b><br/>+ Row-Level Security<br/>Postgres enforces the filter<br/><code>SET app.tenant_id</code>"]
    C["<b>Step 2b · Day 50</b><br/>Database per tenant<br/>tenant registry →<br/>connection string lookup"]
    A --> B
    A --> C
    A:::now
    classDef now fill:#e3f2fd,stroke:#1565c0
```

| | `tenant_id` column | + RLS | DB per tenant |
| --- | --- | --- | --- |
| Isolation | app code | database | physical |
| A forgotten `WHERE` leaks data? | **yes** | no | no |
| Migrations | 1× | 1× | N× (one per tenant) |
| Cross-tenant consultant view | easy query | `SET` per tenant | N connections |

- [ ] **Day 9 – 🔧 Docker fundamentals**
  - Install a container runtime (Docker Desktop, or OrbStack – lighter on a Mac). `docker run hello-world`.
  - Image vs container: `docker pull`, `docker images`, `docker run`, `docker ps -a`, `docker logs`,
    `docker exec -it … sh`, `docker stop`, `docker rm`.
  - Ports: `docker run -d -p 8080:80 nginx` and open `localhost:8080`. Why `8080:80` and not `80:8080`?
  - Environment variables and **volumes**: run `postgres:17` with `-e POSTGRES_PASSWORD=…` and
    `-v pgdata:/var/lib/postgresql/data`; delete the container, start a new one – the data is still there.
  - Clean up: `docker system df`, `docker system prune`.
  - *Learn:* an image is a read-only template, a container is a running copy; containers are disposable,
    volumes are not; Apple Silicon builds `arm64` images by default (matters on Day 31).
  - ✅ Done when you can explain image / container / volume / port mapping, and data survives a container restart.

```mermaid
flowchart LR
    reg[("Registry<br/>Docker Hub / ECR")] -- "docker pull" --> img["Image<br/>postgres:17<br/>(read-only layers)"]
    img -- "docker run" --> c1["Container A<br/>(running)"]
    img -- "docker run" --> c2["Container B"]
    vol[("Volume<br/>pgdata")] -. "mounted into" .-> c1
    host["Your Mac<br/>localhost:5432"] -- "-p 5432:5432" --> c1
```

- [ ] **Day 10 – Local Postgres with Compose, and a Neon account**
  - `backend/docker-compose.yml` with a `db` service (Postgres 17, named volume, `healthcheck` with `pg_isready`).
    Learn `docker compose up -d`, `ps`, `logs -f`, `exec db psql -U …`, `down`, `down -v`.
  - Create a Neon project in an EU region (close to eu-central-1); create a **`dev` branch**, keep `main` for prod.
  - Learn **pooled** vs **direct** connection strings: the app uses pooled, migrations use direct.
  - ✅ Done when you can connect to both with `psql`.

- [ ] **Day 11 – SQLAlchemy 2.0 async**
  - Async engine and session factory in `libs/common`; inject a session per request with `Depends`.
  - First ORM model: `capabilities`.
  - *Learn:* ORM models vs Pydantic models, and why they stay separate.

- [ ] **Day 12 – Alembic migrations**
  - Initialise Alembic in async mode; first migration with autogenerate.
  - Apply it locally and to the Neon dev branch.
  - *Learn:* never change a schema by hand; how to downgrade.

- [ ] **Day 13 – 🔧 CI with a real database**
  - Tests now need Postgres. Add a **service container** to the `test` job in `backend.yml`
    (`services: postgres: image: postgres:17`, port `5432`, health-check options) and pass `DATABASE_URL` via `env:`.
  - Steps: `alembic upgrade head` → `alembic check` (fails if a model changed without a migration) →
    `alembic downgrade base` → `alembic upgrade head` (proves downgrades work) → `pytest`.
  - *Learn:* every CI run gets a brand-new empty database – tests must create what they need; why a missing
    migration is caught in CI and not in production.
  - ✅ Done when a PR that adds a model column without a migration fails CI.

- [ ] **Day 14 – Repository layer and real CRUD**
  - Replace the dict with a `CapabilityRepository`. Layers: **router → service → repository**.
  - Map ORM → Pydantic with `model_validate(obj, from_attributes=True)`.

- [ ] **Day 15 – Tenants (multi-tenancy, step 1)**
  - `tenants` table and a `tenant_id` column on every entity.
  - A dependency reads the tenant (e.g. `/tenants/{tenant_id}/capabilities`) and filters every query by it.
  - The README plans one Neon database per tenant; start with `tenant_id` columns to learn the concept
    with less operational work, and upgrade on Day 50 if you want to.
  - ✅ Done when a test proves tenant A can never read tenant B's data (mirrors `test:tenants`) –
    and because it runs in CI, nobody can merge code that breaks it.

- [ ] **Day 16 – Seed script**
  - Python script that loads the three mock tenants (Acme, Meridian, Solvara). Easiest: export the JS data to JSON once.
  - Seed the practice library (`src/data/library.js`) as global, non-tenant tables.
  - 🔧 *DevOps:* a **manual workflow** (`on: workflow_dispatch` with an input `confirm`) that runs
    migrations + seed against the Neon `dev` branch. Create a GitHub **Environment** `dev` and store the
    direct connection string as an environment secret `DATABASE_URL_DIRECT`. Run it from the *Actions* tab
    and with `gh workflow run`.
  - ✅ Done when the Neon dev branch holds the same data the frontend shows today – loaded by the pipeline, not your laptop.

## Phase 3 – The full domain model (days 17–26)

Each day follows the same steps: ORM model → migration → Pydantic schemas → repository → router → tests → PR.

```mermaid
flowchart LR
    a["1 · ORM model"] --> b["2 · alembic<br/>revision"] --> c["3 · Pydantic<br/>schemas"] --> d["4 · Repository"] --> e["5 · Router"] --> f["6 · Tests"] --> g["7 · PR<br/>CI green → merge"]
    g -. "next entity" .-> a
```

**Target data model.** Every tenant-scoped table has `tenant_id` as part of its key (omitted below for readability).
Arrays in the mock data (`capabilityIds`, `techIds`, `crud`, `impacts`) become **association tables**.

```mermaid
erDiagram
    TENANT ||--o{ CAPABILITY : owns
    TENANT ||--o{ APPLICATION : owns
    TENANT ||--o{ PLATEAU : owns

    CAPABILITY |o--o{ CAPABILITY : "parent_id (L1 → L2)"
    APPLICATION ||--o{ APP_CAPABILITY : ""
    CAPABILITY  ||--o{ APP_CAPABILITY : ""
    APPLICATION ||--o{ APP_TECHNOLOGY : ""
    TECHNOLOGY  ||--o{ APP_TECHNOLOGY : ""

    APPLICATION ||--o{ INTERFACE : "from / to / via"
    INTERFACE   ||--o{ INTERFACE_DATA : ""
    DATA_OBJECT ||--o{ INTERFACE_DATA : ""
    DATA_OBJECT ||--o{ DATA_CRUD : ""
    APPLICATION ||--o{ DATA_CRUD : "C/R/U/D"
    APPLICATION |o--o{ DATA_OBJECT : "system of record"

    APPLICATION ||--o{ APP_ROADMAP : ""
    PLATEAU     ||--o{ APP_ROADMAP : "state per plateau"

    VALUE_STREAM ||--|{ VS_STAGE : "ordered"
    VS_STAGE     }o--o{ CAPABILITY : ""

    DRIVER ||--o{ GOAL : motivates
    GOAL   }o--o{ INVESTMENT : ""
    INVESTMENT ||--o{ INVESTMENT_BUDGET : "per year"
    INVESTMENT }o--o{ CAPABILITY : ""
    INVESTMENT }o--o{ APPLICATION : ""
    INVESTMENT ||--o| PROJECT : funds
    PROJECT ||--o{ PROJECT_IMPACT : ""
    APPLICATION ||--o{ PROJECT_IMPACT : "introduce / modify / retire"
    PROJECT ||--o{ MILESTONE : ""

    TENANT ||--o{ PRINCIPLE : ""
    TENANT ||--o{ ADR : ""
    TENANT ||--o{ DIAGRAM : "ArchiMate view (JSONB)"

    APPLICATION {
        text id PK
        text name
        text type
        text hosting
        text lifecycle
        text time
        int  business_fit
        int  technical_fit
        numeric annual_cost
    }
    CAPABILITY {
        text id PK
        int  level
        text parent_id FK
        int  maturity
        int  target_maturity
    }
    APP_ROADMAP {
        text app_id PK
        text plateau_id PK
        text state
    }
```

- [ ] **Day 17 – Technologies:** enums in Postgres, date/month fields (end of support).
- [ ] **Day 18 – Applications:** **many-to-many** relationships (`capabilityIds`, `techIds`) via association tables.

- [ ] **Day 19 – 🔧 Faster, smarter CI**
  - Rename `deploy.yml` → `frontend.yml` and add path filters so backend PRs don't run frontend tests (and vice versa).
  - **Gotcha:** a *required* check from a workflow that was skipped by a path filter stays "Expected – waiting" forever.
    Fix: add a small always-running `ci-ok` job that `needs:` the others and make *that* the required check
    (or filter at job level with `dorny/paths-filter`).
  - `concurrency:` with `cancel-in-progress: true` for PR runs – a new push cancels the outdated run.
  - Check the uv and npm **caches** work: compare run times before/after in the *Actions* tab.
  - Add a status badge for `backend.yml` to the README.
  - *Learn:* events and filters, `needs` and `if: always()`, caching vs artifacts, how to read run timings.
  - ✅ Done when a docs-only PR runs no tests but can still be merged, and backend CI is under ~2 minutes.

- [ ] **Day 20 – Interfaces, data objects:** several foreign keys to the same table (`from`/`to`/`via`); CRUD matrix as JSONB vs a table.
- [ ] **Day 21 – Drivers, goals, principles:** simple lookups, quick practice.
- [ ] **Day 22 – Plateaus, app roadmap:** composite keys (app × plateau → state).
- [ ] **Day 23 – Projects, investments, value streams:** nested data (budget per year, ordered stages).
- [ ] **Day 24 – ArchiMate diagrams:** store whole views as JSONB (replaces localStorage).

- [ ] **Day 25 – Delete with re-pointing ("merge")**
  - The frontend can delete a capability or application and move its links to a successor.
    Implement this as **one transaction** (`async with session.begin()`).
  - *Learn:* transactions, `ON DELETE` behaviour, integrity tests.

```mermaid
sequenceDiagram
    participant UI as Editor (Vue)
    participant API as DELETE /applications/A03?successor=A04
    participant DB as Postgres

    UI->>API: delete A03, move links to A04
    API->>DB: BEGIN
    API->>DB: UPDATE app_capability SET app_id='A04' WHERE app_id='A03' (skip duplicates)
    API->>DB: UPDATE interface SET from/to/via='A04' …
    API->>DB: UPDATE data_crud, data_object.master_app_id, project_impact, investment_app …
    API->>DB: DELETE FROM application WHERE id='A03'
    alt every statement OK
        API->>DB: COMMIT
        API-->>UI: 204 No Content
    else any error (FK, conflict)
        API->>DB: ROLLBACK – nothing changed
        API-->>UI: 409 Conflict + reason
    end
```

- [ ] **Day 26 – Query endpoints**
  - Rebuild key helpers from `src/store.js` as SQL/endpoints: `appsForCap`, `related()` (Impact Explorer), dashboard KPIs.
  - Learn `EXPLAIN ANALYZE` and add indexes.

## Phase 4 – Connect the frontend (days 27–30)

**`store.js` keeps its interface; only where the data comes from changes.** The views don't notice.

```mermaid
flowchart LR
    subgraph before["Today"]
        v1["Views (.vue)"] --> s1["store.js<br/>reactive db"]
        s1 --> js["tenants/*.js<br/>mock data"]
        s1 --> ls[("localStorage<br/>diagrams")]
    end
    subgraph after["After Phase 4"]
        v2["Views (.vue)"] --> s2["store.js<br/>reactive db (cache)"]
        s2 --> api["api.js<br/>fetch + JWT"]
        api -- "GET /tenants/{id}/repository<br/>(bulk load on tenant switch)" --> be["FastAPI"]
        api -- "POST / PATCH / DELETE<br/>(per edit)" --> be
        be --> pg[("Neon")]
    end
    before ==> after
```

- [ ] **Day 27 – CORS and API client**
  - `CORSMiddleware` with the dev URL and `localhost:5173`.
  - In Vue: `VITE_API_URL` and a small `api.js` wrapper around `fetch`.

- [ ] **Day 28 – Swap store.js step by step**
  - Load the tenant list and the active tenant's data from the API instead of the JS files.
  - Tip: one bulk endpoint `GET /tenants/{id}/repository` returning everything keeps the frontend almost unchanged.
  - 🔧 *DevOps:* every merge to `main` deploys the frontend to DEV – but there is no API in AWS until Phase 5.
    Keep the mock-data path when `VITE_API_URL` is empty (a simple **feature flag**), so `main` stays deployable.

- [ ] **Day 29 – Write operations from the UI**
  - Wire the editors (capability, application, value stream, …) to POST/PATCH/DELETE.
  - Show 422 validation messages in the editor.

- [ ] **Day 30 – Types from OpenAPI (optional)**
  - Generate a JS/TS client from `/openapi.json` so frontend and backend stay in sync.
  - 🔧 *DevOps:* a CI step regenerates the client and runs `git diff --exit-code` – the PR fails if someone
    changed the API but forgot to regenerate the client.
  - ✅ Done when a reload no longer loses data.

## Phase 5 – Containers, CI/CD and AWS (days 31–42)

**Network layout (Days 36–38).** No NAT gateway: tasks get a public IP for outbound traffic (Neon, ECR, Secrets Manager),
but their security group only accepts traffic from the ALB.

```mermaid
flowchart TB
    internet(("Internet"))
    subgraph vpc["VPC 10.0.0.0/16"]
        subgraph aza["Public subnet AZ-a"]
            t1["Fargate task<br/>repository-service"]
        end
        subgraph azb["Public subnet AZ-b"]
            t2["Fargate task<br/>repository-service"]
        end
        alb["ALB<br/>SG-alb: 443 from 0.0.0.0/0"]
    end
    acm["ACM certificate"]
    neon[("Neon<br/>TLS, outside AWS")]
    sm["Secrets Manager"]
    ecr["ECR"]

    internet -- 443 --> alb
    acm -.- alb
    alb -- "8000<br/>SG-task: only from SG-alb" --> t1 & t2
    t1 & t2 -- "outbound 5432 / 443" --> neon
    t1 & t2 -. "at start" .-> sm & ecr
```

**The complete backend pipeline (Days 33, 35, 39, 40).** Build the image **once**; the exact same image goes to DEV and later to PROD.

```mermaid
flowchart TB
    subgraph pr["On every pull request"]
        direction LR
        l["ruff + pytest<br/>(Postgres service container)"] --> b["docker build"] --> sc["Trivy scan<br/>+ smoke test /health"]
    end
    subgraph main["On merge to main → DEV"]
        direction LR
        b2["docker build"] --> p["push to ECR<br/>tag = git sha"] --> m1["alembic upgrade head<br/>Neon dev"] --> d1["ECS DEV<br/>rolling update"] --> h1{"/health OK?"}
        h1 -- no --> rb1(["↩ circuit breaker<br/>rolls back"])
    end
    subgraph tag["On tag v* → PROD"]
        direction LR
        ap["👤 approval<br/>(environment: prod)"] --> rt["re-tag the tested image<br/>sha → v1.2.0<br/>(no rebuild)"] --> m2["alembic upgrade head<br/>Neon main"] --> d2["ECS PROD"] --> h2{"/health OK?"}
    end
    pr --> main --> tag
    fe["frontend.yml: npm test + build<br/>→ S3 + CloudFront invalidation"]
```

- [ ] **Day 31 – 🔧 A Dockerfile for the service**
  - Multi-stage build: a **builder** stage (`uv sync --locked --no-dev`) and a slim **runtime** stage that copies only `.venv` and `app/`.
  - Layer caching: copy `pyproject.toml` + `uv.lock` and install dependencies *before* copying your code,
    so a code change doesn't reinstall every package. Add a `.dockerignore` (`.venv`, `__pycache__`, `.env`, tests).
  - Non-root `USER`, `EXPOSE 8000`, `CMD` in exec form (`["uvicorn", "app.main:app", "--host", "0.0.0.0", …]`),
    a `HEALTHCHECK` (slim images have no `curl` – use a Python one-liner).
  - Build and run: `docker build -t repository-service .`, `docker run --rm -p 8000:8000 --env-file .env repository-service`.
    Inspect with `docker history` and `docker image ls`.
  - *Learn:* layers and the build cache; why `0.0.0.0` inside a container; `arm64` vs `amd64`
    (tip: run Fargate on **ARM64/Graviton** – cheaper, and it matches your Mac).
  - ✅ Done when the image is under ~200 MB, runs as non-root, and a code-only change rebuilds in seconds.

```mermaid
flowchart TB
    subgraph builder["Stage 1 · builder (python + uv)"]
        a1["COPY pyproject.toml uv.lock"] --> a2["uv sync --no-dev<br/>(cached unless the lock changes)"] --> a3["COPY app/"]
    end
    subgraph runtime["Stage 2 · runtime (python slim)"]
        b1["COPY --from=builder .venv + app/"] --> b2["USER app (non-root)"] --> b3["CMD uvicorn …"]
    end
    builder --> runtime
    runtime --> img[("final image<br/>only stage 2 ships")]
```

- [ ] **Day 32 – 🔧 The full local stack with Docker Compose**
  - Extend `docker-compose.yml`: `db` → `migrate` (one-shot container running `alembic upgrade head`) → `api` (your image).
  - Ordering with `depends_on` conditions: `migrate` waits for `db: service_healthy`;
    `api` waits for `migrate: service_completed_successfully`.
  - `env_file`, a compose network (the API reaches the DB at host `db`, not `localhost`), `docker compose up --build`,
    `docker compose watch` for live reload.
  - *Learn:* service names as DNS names inside a compose network; one-shot vs long-running containers.
  - ✅ Done when `docker compose down -v && docker compose up --build` gives a migrated, seeded, working API from zero.

- [ ] **Day 33 – 🔧 Build and scan the image in CI**
  - New job in `backend.yml` (PRs only, no push yet): `docker/setup-buildx-action` + `docker/build-push-action`
    with `push: false`, `load: true` and the GitHub Actions build cache (`cache-from/to: type=gha`).
  - Smoke test: `docker run -d -p 8000:8000 …`, then `curl --retry 10 --retry-connrefused localhost:8000/health`.
  - Lint the Dockerfile with **hadolint**; scan the image with **Trivy** and fail on `CRITICAL` vulnerabilities.
  - ✅ Done when a PR shows three green checks: tests, image build + smoke test, scan.

- [ ] **Day 34 – HTTPS for the frontend (CloudFront)**
  - CloudFront with Origin Access Control in front of the S3 buckets (Terraform).
  - Required: an HTTPS API and authentication need an HTTPS frontend.
  - 🔧 *DevOps:* add a CloudFront **invalidation** of `/index.html` to the frontend deploy jobs, and extend the
    deploy roles in Terraform with `cloudfront:CreateInvalidation`.

- [ ] **Day 35 – ECR, and pushing images from CI**
  - ECR repository in Terraform: **immutable tags**, scan on push, a **lifecycle policy** (keep the last ~20 images – storage costs money).
  - Push manually once: `aws ecr get-login-password | docker login …`, `docker tag`, `docker push`.
  - 🔧 *DevOps:* then automate it. Extend the DEV deploy role (OIDC, `main` branch only) with ECR push permissions;
    on merge to `main` the workflow logs in with `aws-actions/amazon-ecr-login` and pushes the image tagged with the **git SHA**.
  - *Learn:* how OIDC works – GitHub issues a short-lived token, AWS checks *which repo and branch* it came from
    (the `sub` claim in `infra/terraform/main.tf`), and no AWS keys are stored anywhere.
  - ✅ Done when every merge to `main` produces an image in ECR whose tag matches the commit in GitHub.

```mermaid
sequenceDiagram
    participant W as Workflow job (main)
    participant G as GitHub OIDC provider
    participant S as AWS STS
    participant E as ECR
    W->>G: request ID token (permissions: id-token: write)
    G-->>W: JWT: sub = repo:owner/ea-compass:ref:refs/heads/main
    W->>S: AssumeRoleWithWebIdentity(role, JWT)
    Note over S: trust policy: is the issuer GitHub?<br/>does "sub" match main?
    S-->>W: temporary AWS credentials (1 h)
    W->>E: docker push …:3f9c2ab
```

- [ ] **Day 36 – Network basics**
  - VPC, public subnets, security groups in Terraform.
  - *Learn:* why Fargate tasks sit behind an ALB; NAT costs. Tip: tasks in public subnets with a public IP but
    inbound only from the ALB avoids a NAT gateway (~$35/month).

- [ ] **Day 37 – ECS Fargate and ALB**
  - Cluster, task definition, service, ALB with HTTPS listener (ACM certificate), health check on `/health`.
  - Enable the **deployment circuit breaker with rollback** on the ECS service.
  - 🔧 *DevOps:* in Terraform, `lifecycle { ignore_changes = [task_definition] }` on the ECS service –
    from Day 39 the **pipeline** owns which image runs, Terraform owns the infrastructure. Otherwise every
    `terraform apply` rolls back to an old image.

- [ ] **Day 38 – Secrets**
  - Neon connection string in Secrets Manager, injected via `secrets` in the task definition, never as plain text.
  - 🔧 *DevOps:* map out where every secret lives: `.env` (laptop), GitHub environment secrets (CI/CD migrations),
    Secrets Manager (running tasks). One table in the README; no secret in two places without a reason.

- [ ] **Day 39 – 🔧 Continuous deployment to DEV**
  - Extend `backend.yml` with a `deploy-dev` job (`needs:` the push job, only on `main`, `environment: dev`):
    1. `alembic upgrade head` against Neon `dev` (direct URL from the `dev` environment secret),
    2. `aws-actions/amazon-ecs-render-task-definition` – put the new image SHA into the task definition,
    3. `aws-actions/amazon-ecs-deploy-task-definition` with `wait-for-service-stability: true`,
    4. smoke test `https://api-dev…/health`, and write the deployed SHA + URL to the job summary.
  - **OIDC gotcha:** a job with `environment: dev` gets the token subject `repo:…:environment:dev` instead of
    `…:ref:refs/heads/main` – add that subject to the dev role's trust policy in Terraform first.
  - Migrations run *before* the new code: every migration must work with the old *and* the new version
    (**expand/contract**: add a column now, remove the old one in a later release).
  - Break it on purpose: deploy an image whose `/health` returns 500 and watch the circuit breaker roll back.
  - ✅ Done when merging a PR changes what `https://api-dev…/health` returns within ~10 minutes, with no manual step.

- [ ] **Day 40 – 🔧 Releases to PROD: approvals, promotion, rollback**
  - Create the GitHub Environment `prod` with a **required reviewer** (you) and "only tags `v*`" as deployment rule.
    *(Private repo on a free plan: if required reviewers aren't available, use `workflow_dispatch` as the manual gate.)*
  - `deploy-prod` job on tag `v*`: wait for approval → **re-tag** the already-tested image (`sha` → `v1.2.0`, no rebuild)
    → migrate Neon `main` → deploy to PROD ECS → smoke test. Add the `environment:prod` subject to the prod role's trust policy.
  - Releases: semantic versioning (`MAJOR.MINOR.PATCH`), `gh release create v0.1.0 --generate-notes`.
    One tag can release frontend and backend together.
  - **Rollback drill:** redeploy the previous release (re-run its workflow, or point the service at the previous
    task definition revision). Time it; write the steps in a `RUNBOOK.md`.
  - *Learn:* build once, deploy many; why you never rebuild for prod; why a database migration can't simply be rolled back.
  - ✅ Done when `v0.1.0` is live in PROD after your approval, and you've rolled back and forward once.

- [ ] **Day 41 – Observability**
  - Structured JSON logs, CloudWatch Logs, request-ID middleware, a simple alarm on 5xx errors.
  - 🔧 *DevOps:* expose the running version (`GIT_SHA` build arg → env var → `/health` response), so you can always
    tell which commit is live. Optionally send the alarm to an email/SNS topic.

- [ ] **Day 42 – 🔧 Terraform in the pipeline (optional)**
  - Today the Terraform state lives only on your laptop. Move it to an **S3 backend** with locking (`use_lockfile = true`)
    and versioning on the bucket.
  - PR workflow for `infra/**`: `terraform fmt -check`, `validate`, `plan` – post the plan to the job summary.
    Apply stays manual (or on `main` with approval), using a separate, read-only OIDC role for `plan`.
  - ✅ Done when an infra PR shows the exact AWS changes before anyone applies them.

## Phase 6 – Split into microservices (days 43–48)

**Service boundaries and data ownership.** Each service writes only to its own schema; reading
another service's data goes through its API (or a read-only view you choose deliberately).

```mermaid
flowchart TB
    alb["ALB path routing"]
    subgraph svc_repo["repository-service"]
        r_api["/api/repo/*"]
    end
    subgraph svc_port["portfolio-service"]
        p_api["/api/portfolio/*"]
    end
    subgraph svc_imp["import-service"]
        i_api["/api/import/*"]
    end
    common[["libs/common<br/>settings · db · auth · tenant · errors<br/>+ shared Pydantic schemas"]]

    subgraph pg["Neon database"]
        s_repo[("schema repo<br/>capabilities · applications · technologies<br/>data objects · interfaces · value streams")]
        s_port[("schema portfolio<br/>plateaus · roadmap · projects<br/>investments · milestones")]
        s_lib[("schema library<br/>practice principles<br/>reference capabilities")]
    end

    alb --> r_api & p_api & i_api
    r_api -- "read/write" --> s_repo
    r_api -- read --> s_lib
    p_api -- "read/write" --> s_port
    p_api -. "GET app/capability names" .-> r_api
    i_api -. "bulk upsert API" .-> r_api
    i_api -. "bulk upsert API" .-> p_api
    common -. "pip install -e" .- svc_repo & svc_port & svc_imp
```

- [ ] **Day 43 – Plan the boundaries**
  - **repository**: business, application, data and technology entities.
  - **portfolio**: projects, investments, plateaus, roadmap.
  - **import**: Excel.
  - Rule: **a service only writes to its own tables.** One Neon database, **one Postgres schema per service** (`repo`, `portfolio`).

- [ ] **Day 44 – Shared library**
  - Move settings, DB session, tenant dependency and error handling into `libs/common` as a local package each service installs.
  - 🔧 *DevOps:* the Dockerfile now needs files outside the service folder – change the **build context** to `backend/`
    (`docker build -f services/repository/Dockerfile backend/`) and update compose and CI to match.

- [ ] **Day 45 – portfolio-service**
  - Second container; ALB path routing for `/api/portfolio/*`.
  - Needs application names? HTTP call (httpx) to the repository service vs a read-only view – weigh the trade-offs.

- [ ] **Day 46 – import-service**
  - Excel with `openpyxl` on the server: upload (`UploadFile`) → validate with the **same Pydantic models** → preview → commit.
  - Moves logic out of `src/utils/excel.js`; the frontend becomes thinner.

- [ ] **Day 47 – Contract tests and local stack**
  - All services locally behind a small reverse proxy (Caddy or Traefik) in `docker-compose.yml`, using the same paths as the ALB.

- [ ] **Day 48 – 🔧 One pipeline, many services**
  - Turn the per-service jobs into a **reusable workflow** (`.github/workflows/_service.yml`, `on: workflow_call`
    with inputs `service` and `path`): test → build → scan → push → deploy.
  - A `changes` job (`dorny/paths-filter`) detects which services changed; a **matrix** runs `_service.yml` only for those.
    A change in `libs/common` triggers all services.
  - One ECR repository and one ECS service per service (Terraform `for_each`). Keep the `ci-ok` aggregator as the single required check.
  - ✅ Done when a PR touching only `services/importer` builds and deploys only the import service.

```mermaid
flowchart LR
    push["push / PR"] --> ch["changes job<br/>which folders changed?"]
    ch -- "['repository','portfolio']" --> mx{"matrix"}
    mx --> r["_service.yml<br/>service=repository"]
    mx --> p["_service.yml<br/>service=portfolio"]
    r & p --> ok["ci-ok<br/>(required check)"]
```

## Phase 7 – Security and polish (days 49–53)

**Login and authorisation (Day 49).** Cognito issues the token; each service validates it on its own,
with no call back to Cognito per request (public keys are cached).

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser (Vue)
    participant C as Cognito hosted UI
    participant A as FastAPI service
    participant K as Cognito JWKS

    U->>C: redirect to login (Authorization Code + PKCE)
    C-->>U: code → exchange → ID + access token (JWT)
    U->>A: GET /tenants/acme/applications<br/>Authorization: Bearer JWT
    A->>K: fetch public keys (cached for hours)
    Note over A: verify signature, expiry, audience<br/>read groups: consultant / client:acme
    alt user may access tenant "acme"
        A-->>U: 200 data
    else
        A-->>U: 403 Forbidden
    end
```

- [ ] **Day 49 – Authentication with Cognito**
  - Cognito user pool, login via the hosted UI in the frontend, JWT validation (JWKS) in a FastAPI dependency.
  - Roles: a consultant can access several tenants; a client user only their own.

- [ ] **Day 50 – Tenant isolation, step 2**
  - Option A: Postgres **Row-Level Security** with `SET app.tenant_id` per request.
  - Option B: the original plan – one Neon database per tenant, with a tenant registry and connection-string lookup.

- [ ] **Day 51 – Hardening**
  - Rate limiting, pagination, optimistic locking (`updated_at`/version so two editors don't overwrite each other),
    audit columns (`created_by`, `updated_at`).

- [ ] **Day 52 – 🔧 A secure supply chain**
  - Least privilege: `permissions:` set per job (`contents: read` by default, `id-token: write` only where AWS is needed).
  - Pin third-party actions to a full **commit SHA** instead of `@v4` (Dependabot keeps the SHAs up to date).
  - **CodeQL** code scanning for Python and JavaScript; `gitleaks` in CI as well as pre-commit;
    `pip-audit` / `npm audit` for known-vulnerable dependencies; Trivy gate already in place since Day 33.
  - **Preview databases:** a Neon branch per PR (`neondatabase/create-branch-action`, deleted when the PR closes),
    so migrations are also tested against a copy of real data.
  - ✅ Done when the repo's *Security* tab shows CodeQL, Dependabot and secret scanning all active with no open alerts.

- [ ] **Day 53 – Retrospective and documentation**
  - Update the README; architecture diagram; ADRs for your choices (recorded in your own Governance module).
  - 🔧 *DevOps:* finish `RUNBOOK.md`: how to release, roll back, rotate the Neon password, read logs, and scale DEV to zero.
    Draw your final pipeline as a diagram next to the architecture.

---

## Learning tips

- **One PR per day** (from Day 2), with a test that proves the day's goal. CI must be green before you merge.
- **Read the red ❌ before you guess.** `gh run view --log-failed` shows only the failing step. Most CI failures are
  "it worked on my machine" – something installed locally but not declared in `pyproject.toml`, or an env var
  set in `.env` but not in the workflow.
- **If it doesn't work in Docker, it won't work in AWS.** From Day 32, test the container locally before pushing.
- Days 17–24 repeat the same pattern on purpose – by day 21 you should build an entity without looking anything up.
- **Costs:** the Neon free tier is enough. The ALB is ~$18/month, Fargate ~$10–15/month per small service.
  Scale dev to 0 tasks when you aren't using it. GitHub Actions is free for public repos; private repos include
  a monthly quota of free minutes – enough for this project if caching works (Day 19).
- **Neon tip:** create a short-lived Neon branch per pull request in CI so migrations are tested against real data (Day 52).
