# LOEF QA scripts

All QA scripts live in the repository and use paths relative to the repository root (derived from the
script location). There are no machine-specific absolute paths. Run them from any checkout.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd scripts/qa && npm install && cd ../..          # puppeteer-core + axe-core
```

Browser-based checks use an installed Chrome/Chromium. Set `CHROME_PATH` if it is not at
`/usr/bin/google-chrome` (for example `CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`).

## Build the site to test

```bash
python scripts/build_site.py                                   # local base path "/", output _site/
python -m http.server 8765 --directory _site &                 # serve at http://127.0.0.1:8765/

SITE_BASE_PATH=/leof/ SITE_OUT=/tmp/site-leof python scripts/build_site.py   # production base path
mkdir -p /tmp/srv && ln -sfn /tmp/site-leof /tmp/srv/leof
python -m http.server 8766 --directory /tmp/srv &              # serve at http://127.0.0.1:8766/leof/
```

(`/tmp/...` above is only an example output folder; any folder works.)

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `LEOF_ROOT` | repository root | two levels above `scripts/qa/` |
| `LEOF_SITE` | built site directory | `<root>/_site` |
| `LEOF_RAW_DUMP` | flat Sleeper dump for accuracy checks | `<root>/tmp-sleeper-dump` if present, else a temporary view built from `data/raw/<season>/` |
| `LEOF_QA_OUT` | where result files are written | `scripts/qa/results/` (git-ignored) |
| `CHROME_PATH` | Chrome/Chromium executable | `/usr/bin/google-chrome` |

## Checks

Python (data accuracy; compares public datasets with the allowlisted Sleeper archive):

```bash
python scripts/validate.py
python scripts/check_links.py _site /
python scripts/check_links.py /tmp/site-leof /leof/
python scripts/click_depth.py
python scripts/public_allowlist.py --check
python scripts/repo_guard.py                 # repository guard (also runs in the PR check)
cd scripts/qa
python accuracy.py
python accuracy_cards.py
python accuracy_story.py
python accuracy_rivalry.py
```

Browser (Node; pass the site origin as the first argument):

```bash
cd scripts/qa
node overflow.js http://127.0.0.1:8765        # horizontal overflow at several widths
node axe.js http://127.0.0.1:8765             # axe-core accessibility
node kb.js http://127.0.0.1:8765              # keyboard navigation and search
node anchor.js http://127.0.0.1:8765          # sticky-header anchor offsets
node bracket.js http://127.0.0.1:8765         # playoff bracket rendering
node cards_align.js http://127.0.0.1:8765     # matchup card alignment
node cards_container.js http://127.0.0.1:8765 # card layout chosen by card width
node journeys.js http://127.0.0.1:8765        # visitor journeys (see visitor-journeys.md)
node rc2_targeted.js http://127.0.0.1:8765    # rc2 targeted checks: motto centring, score colours/contrast/underline, VS centring, decimal alignment, winner marker, zero player images
node shots2.js '[{"url":"http://127.0.0.1:8765/","out":"results/home.png","w":1440}]'
```

Repeat the browser checks with `http://127.0.0.1:8766/leof` to test the production base path.

## One command: run_all (rc3)

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: py -3.12 -m venv .venv  then  .venv\Scripts\activate
pip install -r requirements.txt                    # pinned: Jinja2 3.1.6, MarkupSafe 3.0.4, Pillow 13.0.0
python scripts/qa/run_all.py                       # Windows, macOS, Linux (same script)
scripts/qa/run_all.sh                              # Linux/macOS wrapper around the same script
python scripts/qa/run_all.py --browser             # adds browser QA on both bases
```

run_all.py runs, in deploy order: validate, repository guard, public-data allowlist, gitleaks (history), approved images, build for base / and /leof/, internal links for both, built-site guard, acronym check on both sites, click depth, the unit tests (scripts/tests/), the four accuracy suites and actionlint. With --browser it serves both builds on free local ports and runs overflow, axe, keyboard, bracket, cards_align, journeys, anchor, cards_container, rc2_targeted and the accessibility-tree walkthrough on each. Output: scripts/qa/results/run_all/SUMMARY.md plus one log per step (override with LEOF_QA_OUT). Missing optional tools are reported as SKIP, never PASS; any FAIL gives exit code 1. A separate PowerShell script is not needed: the Python entry point is the Windows equivalent.

Pinned tool versions:

| Tool | Version | How to get it |
|---|---|---|
| Python packages | requirements.txt (exact pins) | pip install -r requirements.txt |
| fontTools (emblem regeneration only) | 4.65.0 | pip install -r scripts/qa/requirements-qa.txt |
| puppeteer-core / axe-core | 26.0.0 / 4.14.1 (package.json + package-lock.json) | cd scripts/qa && npm ci |
| gitleaks | 8.30.1, linux_x64 tarball SHA-256 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb | github.com/gitleaks/gitleaks releases; set GITLEAKS_PATH |
| actionlint | 1.7.12, linux_amd64 tarball SHA-256 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 | github.com/rhysd/actionlint releases; set ACTIONLINT_PATH (shellcheck 0.11.0 on PATH enables shell checks) |
| Chrome / Chromium | any current stable (rc3 used 156) | set CHROME_PATH |

Other rc3 checks: scripts/qa/acronym_check.py (official LOEF acronym), scripts/qa/a11y_tree.js (accessibility-tree dump; not a screen-reader test), scripts/approved_images_check.py, scripts/tests/test_logo_blocklist.py, scripts/tests/test_refresh_guard.py.
