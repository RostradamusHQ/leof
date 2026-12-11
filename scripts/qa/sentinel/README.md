# Sentinel LOEF rc4 test scripts

Requirements: Python 3.12+, Jinja2 3.1.6, MarkupSafe 3.0.4, Pillow 13.0.0. For the browser script, node, playwright-core, axe-core 4.14.1 and Chrome at /usr/bin/google-chrome.

The scripts never modify the given repo. The refresh harness works in temporary copies.

- python sentinel_accuracy.py --api <sleeper-api capture dir> --site <built site dir> --repo <repo dir> [--out results.md]
  Uses the capture layout of evidence/sleeper-api. Completed weeks are derived from the data, so the checks grow as weeks complete.
- python sentinel_players.py --api <capture> --repo <repo> --site <site> [--n 40 --seed 7]
- python sentinel_refresh_tests.py --repo <repo> --dump <pull_sleeper-layout dump> --players <players-nfl.json> --out <dir> [scenario ...]
  Scenarios S00-S13 are defined in the script. Its changed-file counts are inflated by the copy method. Judge history changes by content (see the report, section 12).
- node sentinel_browser.js http://127.0.0.1:PORT/<base>/ <outdir>
  Produces screenshots plus axe, overflow, keyboard and search results.

Expected behaviour after the corrections:
- S10: validate passes.
- S09: Week 14 rows appear in the developer accuracy suites.
- S11: lock bypasses are detected.
- S01-S04: each fails early with a plain message.
