# GitHub workflows and required checks (rc4)

All workflow files are in `.github/workflows/`. They were checked with **actionlint 1.7.12** (with shellcheck 0.11.0): 0 findings.

| Workflow file | Name shown in Actions | Starts when | What it does |
|---|---|---|---|
| `pr-check.yml` | **Validate and build** | pull requests targeting `main`; manual | The seven gates below, the built-site guard and the unit tests. Does not deploy. |
| `deploy.yml` | **Publish site to GitHub Pages** | **manual only** (`workflow_dispatch`) with the required input `confirm` typed exactly `PUBLISH`. Never on push, merge, pull request, schedule or refresh. | Job **Owner confirmation** (`authorize`) checks the typed word, `github.actor` = repository owner (or the `PUBLISH_ACTOR` variable) and branch `main`. Job **Gates and build** (`needs: authorize`) runs every gate in order, then the built-site guard, then uploads the artifact. Job **Deploy** (`needs: [authorize, build]`, environment `github-pages`) publishes to Pages and waits for the owner if Required reviewers is set. If any gate fails nothing is published. Needs Pages source = GitHub Actions. |
| `sleeper-refresh.yml` | **Refresh Sleeper data** | manual only (schedule commented out) | Schedule guard → pull public Sleeper data → allowlist → branding sync (approved logos and locked emblems) → the seven gates → built-site guard → opens a pull request on a unique branch if data changed. Never pushes to `main`. |

## The hard gates (same order in all three workflows; gate 5b added in rc4)

| # | Gate | Command | Fails when |
|---|---|---|---|
| 1 | Validate | `python scripts/validate.py` | dataset inconsistency (standings, matchups, champions, brackets, branding, locked emblems). Known 2026 PF discrepancies are warnings. |
| 2 | Repository guard | `python scripts/repo_guard.py` | path/file type not allowed; image not approved; player image reference; allowlist breach; machine path; retired logo (sha256) or retired Sleeper avatar id; display use of the withdrawn acronym (acronym check); gitleaks working tree (when installed) |
| 3 | Public allowlist | `python scripts/public_allowlist.py --check` | any field outside the explicit allowlists in `data/raw` or `data/public`, personal keys at any depth, retired avatar URLs |
| 4 | gitleaks | gitleaks 8.30.1 (pinned SHA-256), `gitleaks git .` over the full history | any secret in any commit |
| 5 | Approved images | `python scripts/approved_images_check.py` | image not in `scripts/approved-images.txt`, or matching a retired photo hash |
| 5b | Branding lock | `python scripts/branding_lock.py --check` | a locked logo, franchise colour, crest, VS shield, favicon, font, palette, motto or wordmark differs from `data/branding/branding-lock.json` |
| 6 | Build | `SITE_BASE_PATH=/leof/ python scripts/build_site.py` | build error |
| 7 | Internal links | `python scripts/check_links.py _site /leof/` | any broken internal link, fragment, CSS url() or search-index URL |

After gate 7, `python scripts/repo_guard.py --site _site` re-checks the built output (images, retired logos, player imagery, acronym, no `data/raw`).

## Required check for the ruleset

The ruleset itself is defined in `docs/GITHUB-SETTINGS.md` (authoritative, part A5). Add exactly one required status check to the `main` ruleset: **`Validate and build`** (the job name in `pr-check.yml`). The publish workflow is not a pull-request check; it is started by hand and repeats every gate itself before it can deploy.

## Refresh pull requests and checks

The refresh workflow pushes its branch and opens its PR with the run's built-in `GITHUB_TOKEN`. Per GitHub's documentation (checked Dec 10, 2026): the push creates no workflow run. The PR's `pull_request` run of **Validate and build** is created in an **approval-required** state: it does not start by itself, and someone with write access must click **Approve workflows to run**. `workflow_dispatch` runs always start, so the owner can also run **Validate and build** by hand on the refresh branch. None of this has been tested on GitHub yet. The refresh job itself runs all gates before opening the PR and says so in the PR text. The owner's review procedure and the conditions for using the admin bypass are in `docs/GITHUB-SETTINGS.md` part C, the authoritative configuration.

## Unique refresh branches (rc3)

Branch name: `data/sleeper-refresh-<YYYY-MM-DD>-<ISO year>W<ISO week>-r<run_id>-a<run_attempt>`, for example `data/sleeper-refresh-2026-12-09-2026W50-r1234567-a1`. Two runs on the same day, or a re-run of the same run, always get different names. Tested by `scripts/tests/test_refresh_guard.py`, which includes a local git simulation (two same-day pushes to a temporary bare repository succeed; the rc2 date-only name collides on the second push).

## Schedule (disabled) and daylight saving time

GitHub cron is UTC only, and scheduled runs can start late. The intended time is **Wednesday 10:00 AM Toronto time**:
- `0 14 * * 3` = 14:00 UTC = 10:00 AM EDT (summer)
- `0 15 * * 3` = 15:00 UTC = 10:00 AM EST (winter)

Both lines are commented out. When the owner enables them, the guard step (`scripts/refresh_guard.py`) lets a scheduled run continue only on a Wednesday between **10:00 and 13:59 America/Toronto** (the target plus up to 4 hours of GitHub delay) and only if no refresh branch exists yet for the same ISO week. The `sleeper-refresh` concurrency group runs them one at a time, so the second cron of the day sees the first one's branch and skips. Manual runs always proceed.

## First-publication protection (rc4)

- **Only `deploy.yml` can deploy**, and only by `workflow_dispatch` + the typed word `PUBLISH` + the owner as actor + `github-pages` environment (add the owner as Required reviewer: public repositories on the free plan can use it, per GitHub's "Managing environments for deployment").
- `pr-check.yml` runs checks on pull requests and has no Pages permissions. `sleeper-refresh.yml` only opens a pull request; it has no Pages permissions, no `id-token` and no deploy step. Neither can deploy.
- `scripts/qa/workflow_publish_check.py --selftest` (run by `run_all`) fails if any workflow could deploy without `workflow_dispatch` and the confirmation, if a gate is missing or comes after the deploy step, or if a non-publishing workflow requests Pages permissions; its self-test plants 11 violations and requires each to be caught.
- A push to `main` (including the very first upload) therefore publishes nothing.

## Branding lock (rc4)

`scripts/branding_lock.py --check` (gate 5b) compares 76 locked files, the CSS palette, the motto, the wordmark and the colour and logo fields of all 12 franchises with `data/branding/branding-lock.json`. The refresh workflow runs it after the refresh, so a refresh pull request that touched branding would fail. `scripts/qa/branding_lock_check.py` proves it by simulating a refresh in which every Sleeper avatar changes. See `docs/BRANDING-ADMIN.md`.
