> **rc1-era report.** Kept for history. See the rc2 validation report in the rc2 release folder for current results. **Do not upload v1.0.0-rc1** (its history contains NFL player headshots).

# LOEF Archive — Pre-deployment report

Status: **local only.** Nothing committed, pushed or published. `origin` push URL is `DISABLED-do-not-push`.
Approved colour scheme, typography and visual direction were preserved; changes are refinements only.
Raw evidence for every check is in `docs/qa/` (scripts + saved outputs; they need `puppeteer-core`, `axe-core` and Chrome, installed outside the repo).

## 1. What was fixed
1. Homepage stat cards: 4-column grid, centred, max 1100px; 2 columns under 800px.
2. Bracket cards widened (fluid columns, min 300/330px), names wrap instead of truncating. 312 name labels checked, 0 truncated.
3. Champion trophy card vs final/third-place cards no longer overlap (auto/minmax rows). 24 bracket trees (4 seasons x championships page and season page, desktop and mobile widths): 0 problems.
4. Numbered playoff summary is now a collapsed `<details>` "Road to the Championship"; bracket stays the centrepiece.
5. Mobile hamburger: `<button>` with `aria-expanded`, `aria-controls="site-nav"`, Escape closes and refocuses; with JS disabled the full 12-link nav list is visible.
6. Mobile standings: horizontal scroll (focusable wrapper), sticky team column, scroll hint. PF and PA reachable.
7. Season Notes: duplicated weekly results removed. Replaced with labelled "Calculated by LOEF" storylines (highest score, closest game, biggest victory, top player, playoff picture). 2026 weeks 15–18 excluded.
   Playoff rule (tiebreaker-agnostic): *clinched* = at most N-1 other teams could finish with at least this team's current wins; *eliminated* = at least N other teams already have more wins than its maximum possible. N=6. Sleeper does not publish its seeding tiebreaker (`playoff_seed_type` = 0), so **seed order, byes and ties are deliberately not reported**; the page says so.
8. Last-refresh timestamp (footer + home hero): "Dec 1, 2026, 11:05 PM EST" from `data/public/refresh.json` (`fetched_at_utc` 2026-12-02T04:05:45Z).
9. Global search: combobox with listbox (arrow keys, Enter, Escape) plus `search.html?q=`. Static index `assets/search-index.json`: **1,569 entries, 156,509 bytes (~153 KB; 27,004 bytes gzipped)**, lazy-loaded; no external services.
10. Verification (below). Link checker `scripts/check_links.py` added and wired into `deploy.yml` and `pr-check.yml` (production base).

## 2. Verification results
| Check | Result |
|---|---|
| Validation (`scripts/validate.py`) | `OK: validation passed with 3 warning(s)` (known 2026 PF discrepancies R1, R2, R5) |
| Links, base `/` | 1569 pages; 170,929 internal references (1,798 fragments); 7 css url(); 1,569 search-index URLs; **BROKEN: 0** |
| Links, `SITE_BASE_PATH=/leof/` to a separate output folder | identical counts; **BROKEN: 0** |
| Overflow, 21 key pages x 390 / 768 / 1440 | 63 combos, 0 failures; every page scrollWidth = viewport (390=390, 768=768) |
| Bracket overlap/truncation | 24 trees, 312 labels, 0 problems |
| Keyboard (`kb.js`) | 18 pass / 0 fail on `/` and on `/leof/` base: skip link, 3px #f5cf63 focus ring, search combobox, search page, details with Enter and Space, menu open/Tab/Escape, no-JS fallback |
| axe-core (wcag2a/2aa/21a/21aa/best-practice), 20 page runs | **No violations** |
| Contrast | all pairs pass, incl. 19 new v2.1 pairs; lowest 6.30:1 (`docs/DESIGN-CONTRAST.md`) |
| Accuracy vs raw Sleeper JSON | 37/37 (table in `docs/qa/accuracy-result.md`) |
| Storyline accuracy | 20/20, incl. brute-force proof of week 11/12 implications |

Data spot-check highlights (raw vs site): champions 2023 R12, 2024 R1, 2025 R8; title games 128.64–209.92, 204.06–145.42, 155.96–214.98; all 12 standings rows W/L/T/PF/PA for 2023–2026; closest game 0.62 (2025 wk1), highest combined 442.86 (2025 wk15), highest team score 259.08 (2025 wk12); 12 random matchups; player totals for Burrow 943.66, Allen 1435.96, Bonitto 77.50, Dissly 64.70, Taylor 26.00, James 324.00.

Screenshots: `local-preview/screenshots/prelaunch/` (homepage, hero stat cards, brackets 2023/2024/2025 desktop, 2025 mobile, Road to the Championship open, season notes, search dropdown, search page, footer timestamp, mobile nav open, mobile standings left and scrolled to PF/PA).

## 3. Known issues and data caveats
- 3 known 2026 PF discrepancies (official vs sum of weeks); week 18 not in official PF; bye-week points unpaired.
- Failed waiver bids omitted; offseason ownership inferred; career records cover completed seasons only.
- Playoff implications are conservative: seeds, byes and tiebreaks are not stated.
- Search requires JS (a noscript message is shown).
- 7 of 975 players have no Sleeper headshot (initials fallback).
- Inter font is the Latin subset only.
- Bracket tree is 1120px wide and scrolls sideways on narrow screens (focusable, labelled region).
- Nav has no per-page `aria-current`.
- Refresh timestamp for the current dump is derived from raw file times; future pulls write `fetch-meta.json` at fetch time.
- Temporary monograms for R11 (jasonsmith6) and R12 (hillzi420).
- Axe cannot judge everything; no manual screen-reader pass was done.

## 4. Open decisions
1. **Headshots**: ~~Sleeper images are NFL-licensed; 3.9 MB self-hosted in `assets/players`. Publish, or remove and use initials?~~ **Decided for rc2: all NFL player imagery removed; players shown by initials and position.**
2. `docs/REVIEW-QUESTIONS.md`: (1) temp monograms R11/R12; (2) R10 team name; (3) failed waiver bids omitted; (4) career records completed seasons only; (5) consolation winners on homepage timeline; (6) production URL; (7) refresh workflow at first publish; (8) FAAB in trade lists.
3. **R10 Amused2death** has no team name — supply one or keep the manager name.
4. **Refresh workflow timing**: cron `0 15 * * 3` (Wed 15:00 UTC), disabled until approved; merge at first publish or later?
5. **Custom domain** vs `https://rostradamushq.github.io/leof/`.

## 5. Deployment steps (not yet done) — superseded in rc2

The rc1 text here proposed creating a fine-grained PAT for the Lorekeeper bot. **That model is withdrawn.** In rc2 the owner performs the initial deployment personally and gives no credential to the Lorekeeper bot. Follow `docs/DEPLOYMENT-GUIDE.md` (owner-performed) and `docs/MAINTAINER-ACCESS.md` (change packages by default; optional GitHub App proposed, not set up).
