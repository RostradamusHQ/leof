# Acronym inventory — LOEF (rc3, owner directive t23u section 2)

The official name is the **League of Extraordinary Footballers (LOEF)**: L–O–E–F, in word order. Earlier releases used "LEOF" / "L.E.O.F."; that form is withdrawn. The repository (`RostradamusHQ/leof`) and the Pages path (`/leof/`) keep the legacy spelling as technical identifiers until the owner separately approves a rename.

## Method

1. `git grep` for `LEOF`, `L.E.O.F`, `Leof` and lowercase `leof` over every tracked file, plus a scan of both built sites (visible text, `title`, `alt`, `content`/meta/OG, `aria-label`, search index).
2. Each hit classified as **display text** (corrected) or **technical identifier** (kept).
3. Raster and SVG artwork inspected visually for baked-in lettering.
4. Guard: `scripts/qa/acronym_check.py` (also run by `repo_guard.py` check 8, so it is part of deploy gate 2 and the built-site guard) fails on any display `LEOF`, `L.E.O.F.` or `Leof` in the repository or a built site.

## Display text corrected (54 replacements in 34 files, plus regenerated data)

| Area | Examples | Files |
|---|---|---|
| Header wordmark | `L.E.O.F.` → **`L.O.E.F.`** "League Archive"; crest alt text "LOEF crest" | `templates/base.html` |
| Page titles / meta | "… — LOEF" on franchise, page, week, matchup titles (and therefore OG/meta titles) | `templates/franchise.html`, `page.html`, `week.html`, `matchup.html` |
| Attribution labels | "Calculated by LOEF", "Calculated by LOEF Lorekeeper", "Season totals by LOEF" | `templates/components.html`, `index.html`, `matchup.html`, `player.html`, `rivalry.html`, `season.html`, `week.html` |
| Championship graphics | "{season} LOEF Champion" (bracket champion node) | `templates/macros.html` |
| Player pages | "Original LOEF draft", "No LOEF draft pick …" | `templates/player.html` |
| Generated recaps / datasets | notes and method strings ("Calculated by LOEF Lorekeeper …") — 732 occurrences in `data/public/matchups/**` regenerated from the corrected generator | `scripts/boxscores.py`, `storylines.py`, `rivalry_stats.py` |
| Docs | design system, data notes, image rights, deployment guide, maintainer access, allowlist, pre-deployment report, QA README | `docs/*.md`, `THIRD-PARTY.md`, `scripts/qa/README.md` |
| Code comments / docstrings | CSS and JS headers, VS shield comment, script docstrings, workflow header | `assets/css/leof.css`, `assets/js/site.js`, `scripts/*.py`, `.github/workflows/deploy.yml` |
| Design reference SVG | "LEOF CHAMPION" → "LOEF CHAMPION" (SVG text) | `docs/design/playoff-bracket-reference.svg` |
| Release package names | `loef-v1.0.0-rc5-source.zip`, `loef-v1.0.0-rc5-site.zip`, `loef-historical-datasets-v1.0.0-rc5.zip`, `LOEF-v1.0.0-rc5-COMPLETE.zip` | `scripts/release/package_release.py` |

Workflow display names ("Publish site to GitHub Pages", "Validate and build", "Refresh Sleeper data") never contained the acronym. Search index: 0 occurrences before and after.

## Technical identifiers kept (not display text)

| Identifier | Count (tracked text) | Why kept |
|---|---|---|
| Repository `RostradamusHQ/leof`, Pages URL `https://rostradamushq.github.io/leof/`, base path `/leof/` | 65 in 18 files | Live deployment address; changing it needs a separate owner-approved rename. |
| File names: `assets/css/leof.css`, `assets/brand/leof-crest*.png/.webp`, `leof-vs-shield.svg`, `scripts/leofdata.py` | 60 in 18 files | Renaming would change asset URLs and imports for no visible benefit (not zero-risk). |
| QA environment variables `LEOF_ROOT`, `LEOF_SITE`, `LEOF_RAW_DUMP`, `LEOF_QA_OUT` | 20 in 5 files | Programmatic names used by existing QA scripts; never shown to visitors. |
| CSS class names | none contain the acronym | — |
| `docs/qa/results/*` (rc1/rc2 QA output, e.g. "Playoff Watch Calculated by LEOF") | historical evidence | Verbatim records of earlier runs; not regenerated, exempt from the check. |
| rc1/rc2 release files and tags (`leof-v1.0.0-rc2-*.zip`) | outside the repo | Preserved baselines; never renamed. |

## Artwork lettering

| Asset | Lettering | Finding |
|---|---|---|
| `assets/brand/leof-crest*.png/.webp` (all sizes), `favicon.ico`, `apple-touch-icon.png` | "THE LEAGUE OF EXTRAORDINARY FOOTBALLERS" | No acronym baked in. **No change needed.** |
| `og-share.png/.webp` | same crest on black | No acronym. No change. |
| `leof-vs-shield.svg` | SVG text "VS" | No acronym. No change. |
| Trophy / championship art | none as images; champion labels are HTML text (corrected above) | — |
| Franchise emblems (rc3) | team initials only | — |

Result: `acronym_check.py` — 0 display occurrences in the repository and in both built sites (`/` and `/leof/`).
