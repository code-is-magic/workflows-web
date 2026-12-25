# workflows-web

Reusable GitHub Actions workflows for the node stacks (`web`) of repos generated from [template-core](https://github.com/Richard-Lynch/template-core). Callers pin an exact tag (`@vX.Y.Z`). The python stacks' counterpart is [workflows-python](https://github.com/code-is-magic/workflows-python).

| ID | Workflow | What |
| --- | --- | --- |
| W1 | `web.yml` | `make <stack>-lint`, `-types`, `-test`, `-build` and `-audit` in the caller's devcontainer, one job each |

Every step runs inside the caller's committed `.devcontainer/devcontainer.json` via `devcontainers/ci`, the same build path the editor uses (RULE-0077). `CI=true` makes pnpm install with a frozen lockfile and `UV_LOCKED=1` does the same for uv (a python stack can share the devcontainer), so a stale lockfile fails rather than being rewritten.

## Inputs

| Input | Type | Default | What |
| --- | --- | --- | --- |
| `stack` | string | `web` | The stack's directory and make-target prefix (`web`) |
| `audit` | boolean | `true` | Run the `audit` job (`make <stack>-audit`) |
| `image` | boolean | `true` | Cache the devcontainer image on pushes to main; one caller per repo sets it |
| `fetch-depth` | number | `1` | Commits the lint, types, test and build jobs fetch; `0` = full history |

`stack` reaches the container as env (`make "$STACK-lint"`), never spliced into a shell command. The jobs are named after the targets they run, so the required-check names follow `stack`:

| Job | Check name (`stack: web`) |
| --- | --- |
| `lint` | `make web-lint (devcontainer)` |
| `typecheck` | `make web-types (devcontainer)` |
| `test` | `make web-test (devcontainer)` |
| `build` | `make web-build (devcontainer)` |
| `audit` | `make web-audit (devcontainer)` |
| `image` | `devcontainer image (cache)` (push to main only; not a required check) |

## One caller per stack

A template-core repo calls `web.yml` once per node stack, each with its own `stack`. The image cache is pushed once per merge: template-core's `core.yml` (its workflows-python caller) owns it, so every `web.yml` caller sets `image: false`. The caller grants `contents: read, packages: write`; each job keeps only what it needs, and only `image` (merged code on main) holds the write token.

```yaml
jobs:
  web:
    uses: code-is-magic/workflows-web/.github/workflows/web.yml@vX.Y.Z
    permissions:
      contents: read
      packages: write
    with:
      stack: web
      image: false
```

Compose-based devcontainers (`dockerComposeFile`) are supported: `devcontainer-run` runs `python3 tools/dev.py env` first when that file exists, and passes `imageName` and `push` to `devcontainers/ci`, never `cacheTo` (which breaks compose configs).

## Versioning

Callers pin EXACT tags (`@vX.Y.Z`); Renovate bumps them. There are no floating major tags. A release is two PRs: the change, then a `chore` PR repointing the self-pins (below) at the change's commit on main; the tag goes on that second commit.

## Visibility

Public: generic workflow config, no secrets. Callers' online zizmor audits (run with their own read-only token) must be able to resolve the pinned tag here.

## Pins

Third-party actions are SHA-pinned (version in a comment). `web.yml` pins this repo's own `devcontainer-run` action by SHA too (its self-pin), at the last commit that changed the action; `zizmor.yml` allows ref-pins only for `code-is-magic/*`, for callers' exact tags. Check: `make workflows-check`.

## Owner

The GitHub owner is named in one place, `OWNER` in `tools/owner.py`, and spelt out only in the files
its `FILES` list holds (`web.yml`'s self-pins, `REPO.md`, this README) and in template-core's files, which follow its answer `repo_owner`.
`make workflows-check` fails on an owner literal anywhere else. Actions does not follow repo redirects for
`uses:`, so moving the repo to another owner is `python3 tools/owner.py set <new-owner>` in a PR
merged right after the transfer, then a release.

This repository is the organisation's working copy of the original, which stays in place until its
callers have moved (`MIGRATED_FROM.md`). Repos that have not been copied stay under the personal
account: `EXTERNAL` in `tools/owner.py` lists them (here the link to template-core in this README); the check does not
count those coordinates and `set` leaves them alone.

## Working here

The repository follows [template-core](https://github.com/Richard-Lynch/template-core); [REPO.md](REPO.md) maps it and lists the
required checks. `make` lists the targets. `make check` is the gate: the template's hooks, then `make workflows-check`
(actionlint, zizmor, the owner check), which CI's `lint` job also runs. `make repo-check` and
`make repo-apply` diff and apply the rulesets and settings in `.github/`.
