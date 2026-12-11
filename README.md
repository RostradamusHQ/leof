# leof

Official website and historical archive of the League of Extraordinary Footballers.

Motto: *Championships Are Won. Legacies Are Built.*

This repository holds the public static site, sanitized Sleeper datasets, and branding assets. Statistics are copied from the public Sleeper API and are not invented.

## Local build

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# With an existing dump (development):
export SLEEPER_ARCHIVE=/path/to/raw-json
export SLEEPER_PLAYERS=/path/to/players-nfl.json
python scripts/build_data.py
python scripts/validate.py
python scripts/build_site.py
python3 -m http.server -d _site 8000
```

The production site is intended for GitHub Pages at `https://rostradamushq.github.io/leof/` (`SITE_BASE_PATH=/leof/`).

Do not commit secrets, tokens, or notification metadata. See `docs/MAINTAINER-ACCESS.md` and `docs/DATA-NOTES.md`.
