# Day 4 – 🔧 Your first GitHub Actions workflow (backend CI)

**Part of:** [backend-plan.md](backend-plan.md) · Phase 0 – Foundations
**Time:** about 1.5–2 hours
**Goal:** on every pull request, GitHub runs `make lint` and `make test` for the backend on a fresh machine,
and a red result blocks the merge.

✅ **Done when** a PR with a failing test cannot be merged, and the same PR, once fixed, can.

---

## What you build today

```mermaid
flowchart LR
    pr["You push to a PR<br/>(or merge to main)"] --> gh["GitHub sees<br/>.github/workflows/backend.yml"]
    gh --> vm["Starts a fresh<br/>Ubuntu VM (runner)"]
    vm --> s1["checkout<br/>your code"] --> s2["install uv"] --> s3["make install"] --> s4["make lint"] --> s5["make test"]
    s5 --> res{"every step<br/>exit code 0?"}
    res -- yes --> ok["✅ check passes<br/>merge allowed"]
    res -- no --> bad["❌ check fails<br/>merge blocked by the ruleset"]
```

Yesterday `make check` told **you** whether the backend works. Today the same commands run on GitHub for
**every** change, whether or not you remembered to run them.

| Term | What it is | In today's file |
| --- | --- | --- |
| **Workflow** | A YAML file in `.github/workflows/`. GitHub runs it when an event happens | `backend.yml` |
| **Event** | What starts it: a push, a PR, a tag, a button click | `on: pull_request` |
| **Job** | A group of steps on **one** fresh machine. Several jobs run in parallel unless one `needs:` another | `lint-and-test` |
| **Runner** | The machine: a new Ubuntu VM per job, deleted afterwards | `runs-on: ubuntu-latest` |
| **Step** | One command (`run:`) or one ready-made action (`uses:`) | `make test` |
| **Action** | A reusable step someone published, pinned to a version | `actions/checkout@v7` |
| **Check** | A job's result as shown on the PR | "Backend lint & test" |

---

## Step 1 – Start today's branch (5 min)

```bash
cd ~/Projects/ea-compass
git status -sb
```

If it lists changed files you want to keep, put them on their own branch first, or set them aside with
`git stash` (`git stash pop` brings them back later). Then:

```bash
git switch main
git pull
git switch -c backend/day-04
```

---

## Step 2 – Read the workflow you already have (20 min)

Open `.github/workflows/deploy.yml`. It has run on every PR since Day 2 as the "Test & build" check.
Find each item in the file:

| In the file | Meaning |
| --- | --- |
| `on: push: branches: [main]` / `tags: ['v*']` / `pull_request` | Three events start the workflow. `workflow_dispatch` adds a *Run workflow* button |
| `permissions: contents: read` | The automatic `GITHUB_TOKEN` may only **read** the repo. Start from the minimum |
| `concurrency:` | Two runs for the same branch never deploy at the same time |
| `env:` | Variables every job can read (`$DEV_BUCKET`) |
| `jobs: build:` | The job id. `name: Test & build` is what you see on the PR |
| `runs-on: ubuntu-latest` | A fresh Ubuntu VM with git, make, Node and Python pre-installed |
| `uses: actions/checkout@v4` | The VM starts **empty**: this step downloads your code onto it |
| `uses: actions/setup-node@v4` + `with:` | An action configured with inputs |
| `run: npm ci` | A plain shell command |
| `deploy-dev: needs: build` | Waits for `build`, and only runs if it succeeded |
| `if: github.event_name == 'push' && github.ref == 'refs/heads/main'` | Skips the job on PRs: PRs only test, `main` deploys |
| `upload-artifact` / `download-artifact` | Each job has its own VM, so `build` hands `dist/` to the deploy jobs this way |
| `permissions: id-token: write` (on deploy jobs) | Only those jobs may ask AWS for credentials (OIDC, Day 35) |

Now look at a real run:

```bash
gh run list --limit 5                 # recent runs of all workflows
gh run view                           # pick one: jobs, steps, timings
gh run view --log | head -50          # the raw log
```

Or in the browser: **Actions** tab → a run → a job → expand a step. Notice the PR runs that show
**deploy-dev: skipped**: that's the `if:` at work.

---

## Step 3 – Write `backend.yml` (20 min)

Create `.github/workflows/backend.yml`:

```yaml
# Lint and test the backend on every pull request and on main.
name: Backend

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lint-and-test:
    name: Backend lint & test
    runs-on: ubuntu-latest
    timeout-minutes: 10
    defaults:
      run:
        working-directory: backend/services/repository
    steps:
      - name: Check out the code
        uses: actions/checkout@v7

      - name: Install uv
        uses: astral-sh/setup-uv@v10
        with:
          working-directory: backend/services/repository
          enable-cache: true

      - name: Install dependencies (exactly as in uv.lock)
        run: make install

      - name: Lint
        run: make lint

      - name: Test
        run: make test
```

Line by line, the parts that are new compared to `deploy.yml`:

| Line | Why |
| --- | --- |
| no `paths:` filter | Runs on **every** PR, even docs-only ones. It takes under a minute. Filtering by path while the check is *required* makes docs-only PRs wait forever; Day 19 shows how to do both |
| `workflow_dispatch:` | Adds a *Run workflow* button, handy for testing |
| `timeout-minutes: 10` | A stuck job stops after 10 min instead of the default 6 hours (and doesn't use up your minutes) |
| `defaults: run: working-directory:` | Every `run:` step starts in the service folder, like your `cd` |
| `setup-uv` `working-directory:` | `defaults` only applies to `run:` steps, so actions need the folder separately. uv reads `.python-version` there and installs Python 3.13 itself |
| `enable-cache: true` | Downloaded packages are kept between runs, so the second run is faster |
| `run: make install` | `uv sync --locked`: fails if `uv.lock` doesn't match `pyproject.toml` |
| `make lint`, `make test` | **The same commands as on your laptop.** When CI fails, you rerun the same command locally |

> **YAML basics:** indentation is meaning (always spaces, never Tabs, the opposite of your Makefile);
> `key: value`; `- ` starts a list item. Most "invalid workflow" errors are one wrongly indented line.
> The **GitHub Actions** extension for VS Code (`github.vscode-github-actions`) underlines mistakes as you type.

Check locally that the commands it will run pass:

```bash
cd backend/services/repository && make install && make lint && make test && cd -
```

---

## Step 4 – Open the PR and watch it run (15 min)

```bash
git add .github/workflows/backend.yml
git commit -m "Add backend CI workflow"
git push -u origin backend/day-04
gh pr create --base main --title "Day 4: backend CI with GitHub Actions"
```

A new workflow runs in the PR that adds it. Watch it:

```bash
gh pr checks --watch
```

```text
Backend lint & test   pass   35s   https://github.com/…
Test & build          pass   48s   https://github.com/…
```

Open the run in the browser (`gh run view --web`) and expand each step. Find:

- **Set up job:** the runner image and the permissions the token got (`Contents: read`).
- **Install uv:** the cache restored, or "No cache found" on the very first run.
- **Install dependencies:** uv downloading Python 3.13 and your packages.
- **Test:** the same `5 passed` you see locally.
- **Post Install uv:** the cache being saved for next time.

Rerun it with `gh run rerun`, then compare the times of the two runs. The second one should be faster because of the cache.

---

## Step 5 – Make the checks required (10 min)

GitHub only lets you pick a check that has already run, which is why the PR came first.

**Settings → Rules → Rulesets → protect-main → edit:**

- ✅ **Require status checks to pass**
  - **Add checks**, then search and add **`Backend lint & test`** and **`Test & build`**
    (both from *GitHub Actions*).
  - **Require branches to be up to date before merging:** leave **off**. It matters when several people merge at
    once; alone, it only makes you update branches more often.
- **Save changes.**

The check name is the job's `name:`. If you ever rename the job, update the ruleset, or PRs wait for a check
that no longer exists.

---

## Step 6 – Break it on purpose (20 min)

This is the most important step: prove that the safety net catches you.

### 6a – A failing test

In `backend/services/repository/tests/test_health.py`, change the expected `"ok"` to `"OK"`. Then commit and push
to the **same** PR, without running the tests:

```bash
git commit -am "Break a test on purpose"
git push
gh pr checks --watch          # Backend lint & test: fail
```

Read the failure from the terminal:

```bash
gh run view --log-failed
```

It shows only the failing step: the same `AssertionError` as Day 3, now from GitHub's machine. On the PR page the
merge box says the required check failed, and the merge button is disabled. Try anyway:

```bash
gh pr merge --squash          # refused: the base branch policy prohibits the merge
```

### 6b – Undo it the safe way

The bad commit is already pushed, so don't rewrite history. Add a commit that undoes it instead (Day 2's undo toolbox):

```bash
git revert --no-edit HEAD
git push
gh pr checks --watch          # green again
```

### 6c – A formatting slip

Remove the space after one `:` in `app/main.py`, then commit and push. This time **Lint** fails and **Test** never
runs: the steps run in order and stop at the first failure. Fix it locally with `make format`, then commit and push.

```mermaid
flowchart LR
    a["Check out"] --> b["Install uv"] --> c["make install"] --> d["make lint ❌"] -.-> e["make test<br/>(skipped)"]
```

> **The habit to build:** run `make check` before every `git push`. CI is the safety net, not the place to find
> out whether your code works.

---

## Step 7 – Badge, docs, merge (15 min)

Add a status badge at the top of the repo's `README.md`:

```markdown
[![Backend](https://github.com/ponce81/ea-compass/actions/workflows/backend.yml/badge.svg)](https://github.com/ponce81/ea-compass/actions/workflows/backend.yml)
```

It shows the result of the latest run on `main`.

In `docs/backend-plan.md`, tick Day 3 and point the Day 4 line to this guide:

```markdown
- [ ] **Day 4 – 🔧 Your first GitHub Actions workflow (backend CI)** → step-by-step: [day-04-github-actions-ci.md](day-04-github-actions-ci.md)
```

```bash
git add README.md docs
git commit -m "Add Day 4 guide and backend CI badge"
git push
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull
```

Merging is a `push` to `main`, so `backend.yml` runs once more, on `main`. That run sets the badge:

```bash
gh run list --workflow backend.yml --limit 3
gh run watch
```

---

## Checklist

- [ ] Can explain workflow, event, job, runner, step and action, using `deploy.yml` as the example
- [ ] `.github/workflows/backend.yml` runs `make install`, `make lint` and `make test`
- [ ] Saw the run's steps in the browser and with `gh run view`
- [ ] Second run faster thanks to the uv cache
- [ ] `Backend lint & test` and `Test & build` are required checks in `protect-main`
- [ ] A failing test made the merge impossible; `git revert` fixed it
- [ ] A lint failure stopped the job before the tests
- [ ] Badge in the README is green after the merge

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| No run appears after pushing | File not in `.github/workflows/`, or not `.yml`/`.yaml` | Check the path; `git ls-files .github` |
| "Invalid workflow file" on the Actions tab | A YAML error: indentation, a Tab, or a missing `:` | The error names the line; compare with Step 3 |
| `make: *** No rule to make target 'install'` | Wrong `working-directory` | `backend/services/repository`, without a leading `/` |
| `The lockfile at uv.lock needs to be updated` | Changed `pyproject.toml` without re-locking | Locally `uv lock`, then commit `uv.lock` |
| Passes locally, fails in CI | Something on your Mac that isn't in the repo: a package added with `uv pip install`, a `.env` value, an untracked file | `git status`; add the package with `uv add`, commit the file |
| PR stuck on "Expected – Waiting for status to be reported" | A required check never started: renamed job, or a path filter | Make the check name in the ruleset match the job `name:` exactly |
| The required check isn't in the ruleset's search | It hasn't run in the last 7 days | Run it once (`gh workflow run backend.yml`), then search again |
| `gh pr merge` refused although everything is green | The PR branch is out of date and the up-to-date rule is on | Click *Update branch* on the PR, or turn the rule off (Step 5) |

---

## Stretch goals (if you have time)

1. **Job summary.** Add `run: echo "### ✅ $(uv run pytest -q | tail -1)" >> "$GITHUB_STEP_SUMMARY"` as a last step,
   and see it on the run's summary page.
2. **"Works on my machine".** Locally run `uv pip install cowsay` (not `uv add`!), `import cowsay` in a test, push:
   green on your Mac, red in CI. Then fix it properly with `uv add --dev cowsay`, and remove it again.
3. **Run a workflow by hand.** `gh workflow run backend.yml --ref main`, then `gh run watch`.
4. **Read an action.** Open [actions/checkout](https://github.com/actions/checkout): its `action.yml` lists every
   input you could pass in `with:`.

---

## What you learned

- A **workflow** is a YAML file; **events** start it; each **job** gets a fresh **runner**; **steps** run in order
  and the first failure stops the job.
- CI runs **the same commands** as your laptop (`make …`), so a CI failure can be reproduced locally.
- `uv sync --locked` and a fresh machine catch everything that only works because of your Mac's state.
- A **required check** in the ruleset turns "please run the tests" into "can't merge without passing tests".
- When a broken commit is already pushed, **`git revert`** undoes it without rewriting history.

**Next:** Day 5 – settings with pydantic-settings, a `.env.example`, and pre-commit hooks that catch secrets before they're committed.
