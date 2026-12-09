# Day 2 – 🔧 Git & GitHub: your first pull request

**Part of:** [backend-plan.md](backend-plan.md) · Phase 0 – Foundations
**Time:** about 1.5–2 hours
**Goal:** Day 1 reaches `main` through a reviewed, squash-merged pull request; `main` is protected; you can undo
the usual Git mistakes without panic.

✅ **Done when** Day 1 is merged through a PR, a second PR (today's work) is merged too, and a direct
`git push origin main` is rejected.

---

## What you build today

```mermaid
flowchart LR
    subgraph laptop["💻 Your Mac"]
        wt["Working tree<br/>files you edit"]
        st["Staging area<br/>(index)"]
        lr[("Local repo<br/>commits + branches")]
        wt -- "git add" --> st -- "git commit" --> lr
        lr -- "git restore / switch" --> wt
    end
    subgraph gh["☁️ GitHub (origin)"]
        rb["branch<br/>backend/day-NN"]
        pr["Pull request<br/>diff · checks · review"]
        main[("main<br/>🔒 protected")]
        rb --> pr -- "squash merge" --> main
    end
    lr -- "git push" --> rb
    main -- "git pull" --> lr
```

Four places your code can be – most Git confusion is losing track of which one you're looking at:

| Place | What lives there | See it with |
| --- | --- | --- |
| **Working tree** | The files on disk, as you edit them | your editor, `git status` |
| **Staging area** | The changes you've chosen for the *next* commit | `git diff --staged` |
| **Local repo** | Your commits and branches (only on your Mac until you push) | `git log --oneline --graph` |
| **Remote (`origin`)** | The copy on GitHub; what CI, AWS and other people see | `git fetch`, `git log origin/main` |

| Concept | Comparable to |
| --- | --- |
| **Commit** | A saved game – a full snapshot with a message, never changed afterwards |
| **Branch** | A sticky note pointing at a commit; it moves forward when you commit |
| **Pull request** | "Please move `main`'s sticky note to include my work" – with a review page and automatic checks |
| **Squash merge** | All commits of the PR become **one** new commit on `main` |

---

## Step 1 – Check your Git setup (10 min)

```bash
git --version                           # any 2.40+ is fine
git config --global user.name           # should print your name
git config --global user.email          # the email GitHub knows (or your GitHub noreply address)
```

Three settings that prevent surprises:

```bash
git config --global pull.ff only        # `git pull` never silently creates merge commits
git config --global fetch.prune true    # branches deleted on GitHub disappear locally too
git config --global init.defaultBranch main
```

> **Why `pull.ff only`?** If your `main` and GitHub's `main` have both moved, `git pull` now *stops* with
> "Not possible to fast-forward" instead of guessing. Stopping is good: it tells you something unexpected happened.

Two aliases you'll use every day:

```bash
git config --global alias.st "status -sb"
git config --global alias.lg "log --oneline --graph --decorate -15"
```

Try them: `git st` (first line = **which branch you are on** – always check it before anything destructive) and `git lg`.

---

## Step 2 – Install and log in to the GitHub CLI (10 min)

```bash
brew install gh
gh auth login
```

Answer the prompts:

| Prompt | Answer | Why |
| --- | --- | --- |
| Where do you use GitHub? | **GitHub.com** | |
| Preferred protocol for Git operations? | **SSH** | your `origin` is `git@github.com:…` – SSH already works |
| Upload your SSH public key? | **Skip** | it's already on GitHub (pushing works) |
| How would you like to authenticate? | **Login with a web browser** | copy the one-time code, approve in the browser |

```bash
gh auth status        # ✓ Logged in to github.com account …
gh repo view --web    # opens the repo in the browser
```

`gh` talks to the GitHub *website* features (PRs, Actions runs, releases); `git` talks to the *repository*.
You need both.

---

## Step 3 – Set up the repository's merge rules (10 min)

Open **Settings → General**, scroll to **Pull Requests**:

- [ ] **Allow squash merging** ✅ – default commit message: **Pull request title and description**
- [ ] **Allow merge commits** ☐ (uncheck)
- [ ] **Allow rebase merging** ☐ (uncheck)
- [ ] **Automatically delete head branches** ✅

```mermaid
gitGraph
    commit id: "e3fa048"
    commit id: "66a7067 docs (#1)"
    branch day-01
    checkout day-01
    commit id: "f46c785 Day 1"
    commit id: "7ea9451 vscode"
    commit id: "1eddbae guide"
    checkout main
    commit id: "Day 1 (#2)" type: HIGHLIGHT
```

*Squash merge:* the three commits on the branch stay on the branch (which then gets deleted); `main` gets **one**
highlighted commit with the PR title. Result: `main`'s history reads like a list of finished features –
"Docs: …", "Day 1: …", "Day 2: …" – and every commit on `main` passed CI and can be reverted as a unit.

> **Why did PR #1 end up as "Docs/backend plan (#1)"?** GitHub used the branch name as the title. With the setting
> above, the squash commit takes the **PR title** – so write good PR titles from now on.

---

## Step 4 – Open the pull request for Day 1 (15 min)

`backend/day-01` is already pushed. (On any later day you'd first run `git push -u origin backend/day-NN`.)

```bash
git switch backend/day-01
git st                        # ## backend/day-01...origin/backend/day-01  – in sync
git lg                        # three Day 1 commits on top of "Docs/backend plan (#1)"
gh pr create --base main --title "Day 1: repository service skeleton with /health"
```

`gh` opens your editor for the description. Write it like a reviewer will read it – four short sections:

```markdown
## What
FastAPI service in backend/services/repository with GET /health, plus the Day 1 guide.

## Why
First step of the backend plan: a running service to build everything else on.

## How I tested it
`uv run fastapi dev app/main.py`, then `curl localhost:8000/health` → {"status":"ok", …}; checked /docs.

## Notes
No automated tests yet – they come on Day 3, CI on Day 4.
```

Save and close the editor. `gh` prints the PR URL (`…/pull/2`).

> Prefer the browser? `gh pr create --web` fills in the branch and opens the form.

---

## Step 5 – Review your own PR like a stranger would (15 min)

```bash
gh pr view --web
```

On the PR page, go through the tabs:

| Tab | What to look for |
| --- | --- |
| **Conversation** | Title and description make sense to someone who wasn't there |
| **Commits** | The three commits; after squash they become one |
| **Checks** | **"Test & build"** – the *frontend* workflow (`deploy.yml`) runs on every PR to `main`. Your first CI check, for free. |
| **Files changed** | Every line. Anything that shouldn't be there? (`.DS_Store`, secrets, `.venv`, debug prints) |

In **Files changed**, leave yourself one review comment (click the `+` next to a line) – e.g. a question for Day 3.
Then check the same things from the terminal:

```bash
gh pr checks          # wait until "Test & build" is ✓
gh pr diff            # the full diff
gh pr view            # summary in the terminal
```

> You can't **approve** your own PR on GitHub – that's why the rule you add in Step 8 requires **0** approvals.
> The review is still worth it: reading a diff on the PR page catches things your editor hides.

---

## Step 6 – Squash-merge and sync (10 min)

```bash
gh pr merge --squash --delete-branch
```

`gh` merges on GitHub, deletes the branch on GitHub **and** locally, and switches you to `main`. Then:

```bash
git switch main       # (if gh didn't already)
git pull              # fast-forwards to the squash commit
git lg                # top commit: "Day 1: repository service skeleton with /health (#2)"
git branch -a         # backend/day-01 is gone, locally and as origin/backend/day-01
```

Merging to `main` **triggers a deployment**: open the **Actions** tab (`gh run list`) – the "Build & deploy" workflow
runs again and deploys the frontend to DEV. Nothing changed for the frontend, but this is why `main` must always work.

```bash
gh run watch          # follow the run live
```

Also clean up the leftover branch from PR #1 (created before auto-delete was on):

```bash
git push origin --delete docs/backend-plan
```

---

## Step 7 – Start today's branch (10 min)

Every day starts the same way – memorise this:

```bash
git switch main
git pull
git switch -c backend/day-02
```

Today's changes (all small, but real):

1. **A PR template** – create `.github/pull_request_template.md`:

   ```markdown
   ## What

   ## Why

   ## How I tested it

   ## Checklist
   - [ ] Tests pass locally
   - [ ] No secrets, `.env` or `.venv` in the diff
   - [ ] Docs / plan updated if needed
   ```

   GitHub pre-fills every new PR description with it.

2. **Tick Day 1** in `docs/backend-plan.md` (`- [ ]` → `- [x]`) and add the link to this guide on the Day 2 line:
   `- [ ] **Day 2 – 🔧 Git & GitHub: your first pull request** → step-by-step: [day-02-git-github.md](day-02-git-github.md)`

3. **This guide** – `docs/day-02-git-github.md` (it's already in your working tree as an untracked file).

Commit in two steps, to practise staging selectively:

```bash
git st                                        # what changed?
git add .github/pull_request_template.md
git diff --staged                             # exactly what goes into this commit
git commit -m "Add pull request template"

git add docs/
git commit -m "Day 2 guide; tick Day 1 in the plan"
git lg
```

**Commit message rules** – they become the history you'll read in a year:

| Rule | ✅ | ❌ |
| --- | --- | --- |
| Imperative, like a command | `Add pull request template` | `added template`, `adding stuff` |
| Subject ≤ ~50 chars, no period | `Validate maturity range 1–5` | `Fixed the bug where maturity could be 7 and then…` |
| Body (optional) explains **why** | blank line, then the reason | repeating the diff |

---

## Step 8 – Protect `main` with a ruleset (15 min)

**Settings → Rules → Rulesets → New ruleset → New branch ruleset**

| Field | Value |
| --- | --- |
| Ruleset name | `protect-main` |
| Enforcement status | **Active** |
| Bypass list | *empty* – not even you can skip the rules |
| Target branches | **Add target → Include default branch** |
| ✅ Restrict deletions | on (default) |
| ✅ Block force pushes | on (default) |
| ✅ Require a pull request before merging | on – **Required approvals: 0** |
| Require status checks to pass | *leave off today* – you add your backend check on Day 4 |

Click **Create**.

> **Private repo on GitHub Free?** Rulesets on private repositories need a paid plan (GitHub Pro). GitHub then shows
> a banner that the ruleset *won't be enforced*. Options: make the repo public (nothing secret in it – the AWS account
> ID in `deploy.yml` isn't a secret, but decide consciously), upgrade to Pro, or use the local safety net below.

**Local safety net (works on any plan)** – a Git hook that refuses pushes to `main` from your Mac:

```bash
cat > .git/hooks/pre-push <<'EOF'
#!/bin/sh
# Refuse direct pushes to main – go through a pull request.
while read local_ref local_sha remote_ref remote_sha; do
  if [ "$remote_ref" = "refs/heads/main" ]; then
    echo "✋ Direct push to main blocked – open a pull request instead." >&2
    exit 1
  fi
done
EOF
chmod +x .git/hooks/pre-push
```

Hooks live in `.git/hooks/` and are **not** committed or shared – they protect only this clone.

---

## Step 9 – Prove the protection works (10 min)

Try to sneak a commit onto `main`:

```bash
git switch main
git commit --allow-empty -m "Test: this push must be rejected"
git push origin main
```

Expected (ruleset):

```text
remote: error: GH013: Repository rule violations found for refs/heads/main.
remote: - Changes must be made through a pull request.
 ! [remote rejected] main -> main (push declined due to repository rule violations)
```

…or, with the local hook: `✋ Direct push to main blocked`.

Now throw the test commit away – **check the branch first**:

```bash
git st                          # ## main...origin/main [ahead 1]   ← must say main!
git reset --hard origin/main    # main back to exactly what GitHub has
git st                          # ## main...origin/main
```

> **The golden rule of `reset --hard`:** it moves *the branch you are on* and throws away uncommitted changes.
> Read the first line of `git st` before you run it, every time.

---

## Step 10 – Open and merge today's PR (10 min)

```bash
git switch backend/day-02
git push -u origin backend/day-02
gh pr create --base main --title "Day 2: PR template and Git/GitHub guide"
```

The editor now opens **pre-filled with your template** – fill it in. Then repeat the loop:

```bash
gh pr checks --watch            # wait for ✓
gh pr merge --squash --delete-branch
git switch main && git pull
git lg
```

That loop – **branch → commit → push → PR → checks → squash → pull** – is every remaining day of this plan.

```mermaid
flowchart LR
    a["git switch main<br/>git pull"] --> b["git switch -c<br/>backend/day-NN"] --> c["code +<br/>commits"] --> d["git push -u"] --> e["gh pr create"] --> f{"checks ✓<br/>diff OK?"}
    f -- "no" --> c
    f -- "yes" --> g["gh pr merge<br/>--squash --delete-branch"] --> a
```

---

## Step 11 – The undo toolbox (15 min, practise in a sandbox)

Make a throw-away repo so nothing can go wrong:

```bash
cd /tmp && rm -rf git-sandbox && mkdir git-sandbox && cd git-sandbox
git init && echo "one" > a.txt && git add a.txt && git commit -m "First"
```

Then cause and fix each mistake:

| Oops | Fix | Safe after pushing? |
| --- | --- | --- |
| Edited a file, want the old version back | `git restore a.txt` | – (nothing committed) |
| Staged a file by mistake | `git restore --staged a.txt` | – |
| Typo in the last commit message / forgot a file | `git add …` then `git commit --amend` | ❌ only before pushing |
| Need to switch branches but have half-done work | `git stash` … later `git stash pop` | – |
| A commit on `main` broke something | `git revert <sha>` – a *new* commit that undoes it | ✅ the safe way on shared branches |
| Committed on the wrong branch | `git switch -c right-branch`, then on the wrong one `git reset --hard HEAD~1` | ❌ only before pushing |
| "I reset/deleted something and it's gone!" | `git reflog` – lists every position `HEAD` had; `git reset --hard <sha>` or `git switch -c rescue <sha>` | – |

> **Real story from this project:** during the docs PR, a `git reset --hard origin/main` ran while the
> `docs/backend-plan` branch was checked out (not `main`) – the branch jumped back and `docs/` vanished.
> `git reflog` showed the lost commit; `git reset --hard origin/docs/backend-plan` brought it back. Commits are
> almost never really lost for ~90 days – **`git reflog` first, panic later.**

---

## Checklist

- [ ] `pull.ff only`, `fetch.prune`, aliases `st` and `lg` configured
- [ ] `gh auth status` shows you logged in
- [ ] Repo settings: squash only, PR title as commit message, auto-delete head branches
- [ ] Day 1 PR opened with a proper description, reviewed in *Files changed*, squash-merged
- [ ] Saw the "Test & build" check on the PR and the DEV deploy after the merge
- [ ] `docs/backend-plan` deleted on GitHub
- [ ] `.github/pull_request_template.md` committed; Day 1 ticked in the plan
- [ ] `protect-main` ruleset active (or local `pre-push` hook if the ruleset isn't enforced)
- [ ] Direct push to `main` rejected; test commit removed with a *checked* `reset --hard`
- [ ] Day 2 PR merged using the template
- [ ] Practised every row of the undo toolbox in `/tmp/git-sandbox`

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `gh: command not found` | Homebrew's bin not on `PATH`, or install failed | `brew install gh`; open a new terminal |
| `git pull` → `fatal: Not possible to fast-forward` | Your local branch and GitHub's both have new commits (e.g. after a squash merge) | On `main`: `git st` to confirm the branch, then `git reset --hard origin/main` (local-only commits on `main` are already in the squash) |
| `gh pr create` → "a pull request already exists" | You opened it earlier (maybe in the browser) | `gh pr view --web` |
| `gh pr create` → "must first push the current branch" | Branch exists only locally | `git push -u origin <branch>` |
| PR shows changes you didn't make | Branch was created from an old `main` | `git switch main && git pull`, then `git switch <branch> && git rebase main`, resolve, `git push --force-with-lease` |
| `error: Your local changes would be overwritten by checkout` | Uncommitted edits to files that differ on the other branch | Commit them, or `git stash`, switch, `git stash pop` |
| `git branch -d` → "not fully merged" after a squash merge | Squash created a *new* commit, so Git can't see the branch was merged | If the PR is merged: `git branch -D <branch>` |
| Push rejected with `GH013` on your own branch | The ruleset targets more than the default branch | Edit the ruleset: target only *default branch* |
| Ruleset page shows "won't be enforced" | Private repo on GitHub Free | See Step 8: public repo, Pro, or local hook |

---

## Stretch goals (if you have time)

1. **Draft PRs** – `gh pr create --draft` for work in progress; `gh pr ready` when it's reviewable. Useful once CI is slow.
2. **Check out someone's PR** – `gh pr checkout 2` (works for your own old PRs too) – how reviewers test a PR locally.
3. **Signed commits** – sign with your existing SSH key (`git config --global gpg.format ssh`,
   `user.signingkey ~/.ssh/id_ed25519.pub`, `commit.gpgsign true`), add the key on GitHub as a *signing* key,
   and watch commits get the **Verified** badge.
4. **Read the frontend pipeline** – open `.github/workflows/deploy.yml` and find which job ran on your PR and which ran
   after the merge, and why (`if:` conditions). That's the warm-up for Day 4.

---

## What you learned

- Code lives in four places – working tree, staging area, local repo, remote – and `git st` tells you where you are.
- A **pull request** is the gate to `main`: description, diff review, automatic checks, then merge.
- **Squash merge** keeps `main` as one clean commit per finished piece of work.
- A **ruleset** (or a local hook) makes "only through PRs" a rule instead of a good intention.
- Most mistakes are undoable: `restore`, `stash`, `amend`, `revert`, and `reflog` as the last resort.
- Merging to `main` deploys – which is exactly why `main` is protected.

**Next:** Day 3 – ruff, pytest and your first automated test for `/health`.
