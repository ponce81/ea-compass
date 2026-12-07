# EA Compass – Backend Build Guide (day by day)

A learning plan for building the EA Compass backend: **Python + FastAPI + Pydantic**, **PostgreSQL on Neon**,
**containerised microservices on AWS**, frontend on **S3 (behind CloudFront)**.
Each day is one small working unit: finish it, test it, commit it. Tick the boxes as you go.

---

> **Diagrams:** the Mermaid diagrams below render on GitHub, and in VS Code's Markdown preview with the
> *Markdown Preview Mermaid Support* extension (`bierner.markdown-mermaid`).

## Roadmap at a glance

```mermaid
flowchart LR
    P0["<b>Phase 0</b><br/>Foundations<br/><i>days 1–3</i>"]
    P1["<b>Phase 1</b><br/>Pydantic models<br/><i>days 4–6</i>"]
    P2["<b>Phase 2</b><br/>Postgres on Neon<br/><i>days 7–12</i>"]
    P3["<b>Phase 3</b><br/>Full domain model<br/><i>days 13–21</i>"]
    P4["<b>Phase 4</b><br/>Connect frontend<br/><i>days 22–25</i>"]
    P5["<b>Phase 5</b><br/>Containers & AWS<br/><i>days 26–33</i>"]
    P6["<b>Phase 6</b><br/>Microservices<br/><i>days 34–38</i>"]
    P7["<b>Phase 7</b><br/>Security & polish<br/><i>days 39–42</i>"]
    P0 --> P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7

    M1(["Milestone: API on laptop<br/>with real DB"]):::ms
    M2(["Milestone: UI persists data"]):::ms
    M3(["Milestone: running in AWS"]):::ms
    M4(["Milestone: production-ready"]):::ms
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
SQLAlchemy 2.0 (async) + asyncpg, Alembic (migrations), pytest + httpx, ruff, Docker, Terraform.

**Approach:** start with **one service** (repository-service) and split into microservices in Phase 6.
Boundaries are much easier to cut once you know the domain; splitting on day 1 means learning Docker
networking before FastAPI.

**Repo layout (monorepo next to the frontend):**

```text
backend/
  libs/common/            # shared: settings, db session, auth, tenant context, errors
  services/repository/    # capabilities, applications, technologies, data objects, interfaces…
  services/portfolio/     # projects, investments, plateaus/roadmap, KPIs
  services/importer/      # Excel import/export
  docker-compose.yml      # local Postgres + services
infra/terraform/          # extend the existing configuration
```

---

## Phase 0 – Foundations (days 1–3)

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

- [ ] **Day 1 – Python project setup**
  - Install `uv`, create `backend/services/repository`, Python 3.12, add FastAPI and uvicorn.
  - A single `GET /health` endpoint; run it with `uvicorn --reload`.
  - Open `/docs` to see the automatically generated Swagger UI.
  - *Learn:* ASGI, path operations, auto-generated OpenAPI.
  - ✅ Done when `curl localhost:8000/health` returns `{"status":"ok"}`.

- [ ] **Day 2 – Tooling and tests**
  - Add ruff (lint + format), pytest, httpx `AsyncClient`.
  - Write a test for `/health`; add a `Makefile` or `justfile` with `dev`, `test`, `lint`.
  - *Learn:* FastAPI test client, pytest fixtures.
  - ✅ Done when `make test` passes.

- [ ] **Day 3 – Configuration with pydantic-settings**
  - `Settings` class (`DATABASE_URL`, `ENV`, `CORS_ORIGINS`, `LOG_LEVEL`) read from `.env`; add `.env` to `.gitignore`.
  - Expose settings through dependency injection (`Depends(get_settings)`).
  - *Learn:* 12-factor config, FastAPI dependencies.
  - ✅ Done when changing `.env` changes behaviour without a code change.

## Phase 1 – Pydantic models from the frontend's data (days 4–6)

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

- [ ] **Day 4 – First entity: Capability**
  - Translate the `Capabilities` entry in `src/data/schema.js` into Pydantic models:
    `CapabilityBase`, `CapabilityCreate`, `CapabilityUpdate` (all optional), `CapabilityRead`.
  - Enums (`importance`, `level`) as `Enum`/`Literal`; constraints like `Field(ge=1, le=5)` for maturity.
  - *Learn:* validation; why create, update and read models differ; `model_config`.

- [ ] **Day 5 – camelCase and validators**
  - The frontend uses `parentId`, `targetMaturity`; Python uses snake_case. Configure
    `alias_generator=to_camel` so the JSON matches the frontend exactly.
  - Add a `@model_validator` rule, e.g. a level-1 capability must not have a parent.
  - ✅ Done when unit tests confirm invalid input is rejected with clear messages.

- [ ] **Day 6 – In-memory CRUD API**
  - `GET/POST/PATCH/DELETE /capabilities` with a dict as temporary storage, organised with `APIRouter`.
  - Proper status codes (201, 404, 422), `HTTPException`.
  - ✅ Done when you can create, edit and delete capabilities in the Swagger UI.

## Phase 2 – PostgreSQL on Neon (days 7–12)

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
        pr[("branch: pr-123<br/>short-lived, CI only")]
        main -- "branch from" --> dev
        dev -- "branch from" --> pr
    end

    subgraph ci["GitHub Actions"]
        mig["alembic upgrade head<br/>(DIRECT connection)"]
    end

    subgraph ecs["ECS tasks"]
        appdev["services DEV"]
        appprod["services PROD"]
    end

    app1 -. "optional: test against dev" .-> dev
    mig --> pr & dev & main
    appdev -- "POOLED connection<br/>(-pooler host, PgBouncer)" --> dev
    appprod -- "POOLED connection" --> main
```

**Multi-tenancy – the path you take.** Start simple (Day 11), harden later (Day 40):

```mermaid
flowchart LR
    A["<b>Step 1 · Day 11</b><br/>Shared tables<br/><code>tenant_id</code> column<br/>filtered by a dependency"]
    B["<b>Step 2a · Day 40</b><br/>+ Row-Level Security<br/>Postgres enforces the filter<br/><code>SET app.tenant_id</code>"]
    C["<b>Step 2b · Day 40</b><br/>Database per tenant<br/>tenant registry →<br/>connection string lookup"]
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

- [ ] **Day 7 – Local Postgres and Neon account**
  - Postgres 17 in Docker locally (`docker-compose.yml`) for fast offline development.
  - Create a Neon project in an EU region (close to eu-central-1); create a **`dev` branch**, keep `main` for prod.
  - Learn **pooled** vs **direct** connection strings: the app uses pooled, migrations use direct.
  - ✅ Done when you can connect to both with `psql`.

- [ ] **Day 8 – SQLAlchemy 2.0 async**
  - Async engine and session factory in `libs/common`; inject a session per request with `Depends`.
  - First ORM model: `capabilities`.
  - *Learn:* ORM models vs Pydantic models, and why they stay separate.

- [ ] **Day 9 – Alembic migrations**
  - Initialise Alembic in async mode; first migration with autogenerate.
  - Apply it locally and to the Neon dev branch.
  - *Learn:* never change a schema by hand; how to downgrade.

- [ ] **Day 10 – Repository layer and real CRUD**
  - Replace the dict with a `CapabilityRepository`. Layers: **router → service → repository**.
  - Map ORM → Pydantic with `model_validate(obj, from_attributes=True)`.

- [ ] **Day 11 – Tenants (multi-tenancy, step 1)**
  - `tenants` table and a `tenant_id` column on every entity.
  - A dependency reads the tenant (e.g. `/tenants/{tenant_id}/capabilities`) and filters every query by it.
  - The README plans one Neon database per tenant; start with `tenant_id` columns to learn the concept
    with less operational work, and upgrade on Day 40 if you want to.
  - ✅ Done when a test proves tenant A can never read tenant B's data (mirrors `test:tenants`).

- [ ] **Day 12 – Seed script**
  - Python script that loads the three mock tenants (Acme, Meridian, Solvara). Easiest: export the JS data to JSON once.
  - Seed the practice library (`src/data/library.js`) as global, non-tenant tables.
  - ✅ Done when the Neon dev branch holds the same data the frontend shows today.

## Phase 3 – The full domain model (days 13–21)

Each day follows the same steps: ORM model → migration → Pydantic schemas → repository → router → tests.

```mermaid
flowchart LR
    a["1 · ORM model"] --> b["2 · alembic<br/>revision"] --> c["3 · Pydantic<br/>schemas"] --> d["4 · Repository"] --> e["5 · Router"] --> f["6 · Tests"]
    f -. "next entity" .-> a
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

- [ ] **Day 13 – Technologies:** enums in Postgres, date/month fields (end of support).
- [ ] **Day 14 – Applications:** **many-to-many** relationships (`capabilityIds`, `techIds`) via association tables.
- [ ] **Day 15 – Interfaces, data objects:** several foreign keys to the same table (`from`/`to`/`via`); CRUD matrix as JSONB vs a table.
- [ ] **Day 16 – Drivers, goals, principles:** simple lookups, quick practice.
- [ ] **Day 17 – Plateaus, app roadmap:** composite keys (app × plateau → state).
- [ ] **Day 18 – Projects, investments, value streams:** nested data (budget per year, ordered stages).
- [ ] **Day 19 – ArchiMate diagrams:** store whole views as JSONB (replaces localStorage).

- [ ] **Day 20 – Delete with re-pointing ("merge")**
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

- [ ] **Day 21 – Query endpoints**
  - Rebuild key helpers from `src/store.js` as SQL/endpoints: `appsForCap`, `related()` (Impact Explorer), dashboard KPIs.
  - Learn `EXPLAIN ANALYZE` and add indexes.

## Phase 4 – Connect the frontend (days 22–25)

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

- [ ] **Day 22 – CORS and API client**
  - `CORSMiddleware` with the dev URL and `localhost:5173`.
  - In Vue: `VITE_API_URL` and a small `api.js` wrapper around `fetch`.

- [ ] **Day 23 – Swap store.js step by step**
  - Load the tenant list and the active tenant's data from the API instead of the JS files.
  - Tip: one bulk endpoint `GET /tenants/{id}/repository` returning everything keeps the frontend almost unchanged.

- [ ] **Day 24 – Write operations from the UI**
  - Wire the editors (capability, application, value stream, …) to POST/PATCH/DELETE.
  - Show 422 validation messages in the editor.

- [ ] **Day 25 – Types from OpenAPI (optional)**
  - Generate a JS/TS client from `/openapi.json` so frontend and backend stay in sync.
  - ✅ Done when a reload no longer loses data.

## Phase 5 – Containers and AWS (days 26–33)

**Network layout (Days 29–31).** No NAT gateway: tasks get a public IP for outbound traffic (Neon, ECR, Secrets Manager),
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

**CI/CD pipeline (Day 32)** – the frontend job you already have, plus a backend job:

```mermaid
flowchart LR
    push["git push main<br/>or tag v*"] --> test["pytest + ruff<br/>(against Neon PR branch)"]
    test --> build["docker build"]
    build --> ecrp["push to ECR<br/>tag = git sha"]
    ecrp --> mig["alembic upgrade head<br/>dev or prod branch"]
    mig --> deploy["ECS: new task definition<br/>rolling update"]
    deploy --> health{"/health OK?"}
    health -- yes --> done(["✅ live"])
    health -- no --> rb(["↩ circuit breaker<br/>rolls back"])
    push --> fe["npm test + build<br/>→ S3 + CloudFront invalidation"]
```

- [ ] **Day 26 – Dockerfile**
  - Multi-stage build (uv builder → slim runtime), non-root user, `HEALTHCHECK`.
  - `docker compose up` runs Postgres + service locally.

- [ ] **Day 27 – HTTPS for the frontend (CloudFront)**
  - CloudFront with Origin Access Control in front of the S3 buckets (Terraform).
  - Required: an HTTPS API and authentication need an HTTPS frontend.

- [ ] **Day 28 – ECR**
  - ECR repository in Terraform; push the image manually once.

- [ ] **Day 29 – Network basics**
  - VPC, public subnets, security groups in Terraform.
  - *Learn:* why Fargate tasks sit behind an ALB; NAT costs. Tip: tasks in public subnets with a public IP but
    inbound only from the ALB avoids a NAT gateway (~$35/month).

- [ ] **Day 30 – ECS Fargate and ALB**
  - Cluster, task definition, service, ALB with HTTPS listener (ACM certificate), health check on `/health`.

- [ ] **Day 31 – Secrets**
  - Neon connection string in Secrets Manager, injected via `secrets` in the task definition, never as plain text.

- [ ] **Day 32 – CI/CD for the backend**
  - Extend `.github/workflows/deploy.yml`: test → build image → push to ECR → run Alembic migration → deploy to ECS.
  - dev on `main` → Neon `dev` branch; prod on tag `v*` → Neon `main` branch (same pattern and OIDC roles as the frontend).

- [ ] **Day 33 – Observability**
  - Structured JSON logs, CloudWatch Logs, request-ID middleware, a simple alarm on 5xx errors.

## Phase 6 – Split into microservices (days 34–38)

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

- [ ] **Day 34 – Plan the boundaries**
  - **repository**: business, application, data and technology entities.
  - **portfolio**: projects, investments, plateaus, roadmap.
  - **import**: Excel.
  - Rule: **a service only writes to its own tables.** One Neon database, **one Postgres schema per service** (`repo`, `portfolio`).

- [ ] **Day 35 – Shared library**
  - Move settings, DB session, tenant dependency and error handling into `libs/common` as a local package each service installs.

- [ ] **Day 36 – portfolio-service**
  - Second container; ALB path routing for `/api/portfolio/*`.
  - Needs application names? HTTP call (httpx) to the repository service vs a read-only view – weigh the trade-offs.

- [ ] **Day 37 – import-service**
  - Excel with `openpyxl` on the server: upload (`UploadFile`) → validate with the **same Pydantic models** → preview → commit.
  - Moves logic out of `src/utils/excel.js`; the frontend becomes thinner.

- [ ] **Day 38 – Contract tests and local stack**
  - All services locally behind a small reverse proxy (Caddy or Traefik) using the same paths as the ALB.

## Phase 7 – Security and polish (days 39–42)

**Login and authorisation (Day 39).** Cognito issues the token; each service validates it on its own,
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

- [ ] **Day 39 – Authentication with Cognito**
  - Cognito user pool, login via the hosted UI in the frontend, JWT validation (JWKS) in a FastAPI dependency.
  - Roles: a consultant can access several tenants; a client user only their own.

- [ ] **Day 40 – Tenant isolation, step 2**
  - Option A: Postgres **Row-Level Security** with `SET app.tenant_id` per request.
  - Option B: the original plan – one Neon database per tenant, with a tenant registry and connection-string lookup.

- [ ] **Day 41 – Hardening**
  - Rate limiting, pagination, optimistic locking (`updated_at`/version so two editors don't overwrite each other),
    audit columns (`created_by`, `updated_at`).

- [ ] **Day 42 – Retrospective and documentation**
  - Update the README; architecture diagram; ADRs for your choices (recorded in your own Governance module).

---

## Learning tips

- **One commit per day**, with a test that proves the day's goal.
- Days 13–19 repeat the same pattern on purpose – by day 16 you should build an entity without looking anything up.
- **Costs:** the Neon free tier is enough. The ALB is ~$18/month, Fargate ~$10–15/month per small service.
  Scale dev to 0 tasks when you aren't using it.
- **Neon tip:** create a short-lived Neon branch per pull request in CI so migrations are tested against real Postgres.
