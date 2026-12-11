# LOEF Website Design and Usability Standard

Permanent standard for all current and future development. It builds on the approved branding (palette, Inter + Cinzel, crest, motto), which must not change. CSS lives at the end of `assets/css/leof.css` ("v3 DESIGN SYSTEM"); components are Jinja macros in `templates/components.html`.

## 1. Four presentation tiers
A tier is a CSS class (`tier-ceremonial`, `tier-competitive`, `tier-analytical`, `tier-administrative`) set on `<body>` (via `{% block body_class %}`) or on a `<section>`. It sets tokens `--tier-bg`, `--tier-border`, `--tier-radius`, `--tier-glow`; components read them. `.tier-card` applies them. Use emphasis selectively.

| Tier | Purpose | Look | Page types |
|---|---|---|---|
| CEREMONIAL | championships, trophies, history | gold border and glow, crest and trophy, 18px radius; sparingly | `championships.html`, championship matchup page, homepage champion and championship-history sections |
| COMPETITIVE | matchups, rivalries, trades, brackets, franchise identity | purple cards, logos, VS shield, 14px radius | homepage week results and season notes, week pages, matchup pages, rivalry pages, trades, franchise pages and grid, brackets |
| ANALYTICAL | standings, stats, drafts, player comparison | dense readable tables, minimal decoration, 8px radius, sortable and filterable | standings, draft boards, players, leaders, records, player profiles |
| ADMINISTRATIVE | rules, methodology, data | plain, no card chrome, sans headings | `rules.html`, `data/index.html`, method notes |

## 2. Components
- **VS shield** `vs_shield(size)`: original inline-SVG shield (also `assets/brand/leof-vs-shield.svg`). Decorative; visible-to-screen-reader text "versus".
- **Matchup card** `match_card`, `scoreboard`: whole card is ONE `<a>` (no nested links); logos, names, scores, Final/Scheduled status, margin, "Full box score". Winner: entire score in gold, weight 800, plus a "W" chip and screen-reader text "winner" (not colour alone); loser score muted but AA readable; decimal points aligned by fixed digit columns. DOM order reads naturally (accessible name comes from content). Grid: 2 columns desktop and tablet, 1 on mobile.
- **Achievement cards** `achievement_cards`: Highest Team Score, Closest Battle, Biggest Victory, Player of the Week. Labelled "Calculated by LOEF". **Player of the Week = the highest-scoring started player that week, official starter points; bench not counted; ties all counted.**
- **Playoff Watch** `playoff_watch`: clinched and eliminated only, true under any tiebreaker; caveat in a collapsed note.
- **Trade card** `trade_card`: two sides, each showing what that franchise receives.
- **Rivalry header**: logos, VS shield, H2H record and split bar.
- Also: `stat_card`, `chip`, `player_marker` (rc2: initials badge + position tag; replaces the removed player headshot), `bar_chart`, `method_note`, `crumbs`, `prev_next`.

## 3. Usability rules (apply to every new page)
1. Homepage leads with current-season information (week results, notes, standings), then the defending champion, franchises and history.
2. Navigation: 5 grouped dropdowns (button, `aria-expanded`, `aria-controls`, Escape closes and refocuses, arrow keys, click-outside and focus-out close); no-JS shows all links; header sticky on every viewport; search always visible (own row on mobile).
3. Breadcrumbs on every non-home page (`crumbs`). Historical pages (season, week, matchup, player, franchise, trade, draft, rivalry) also get prev/next (`prev_next`).
4. Cards that represent a destination (matchup, franchise) are one `<a>`; never nest links.
5. Cross-link people, teams, trades, drafts, rivalries, championships and records wherever they are named. Filtered views are linkable by query string (`trades.html?season=2025`).
6. Tables: `class="data sortable"` gives button headers with `aria-sort`; filters are a `form.filters[data-filter-target]` (hidden until JS runs) whose items carry `data-<name>` attributes. State lives in the URL; scroll position in `sessionStorage`; Back restores both. Everything works (unsorted, unfiltered) without JS.
7. 12-franchise grids: 4x3 desktop, 3x4 tablet, 2x6 mobile, never orphaned.
8. Long methodology is collapsed (`method_note`, `<details>`).
9. Prose capped at 72ch. Tables scroll sideways inside a focusable wrapper with a sticky name column on mobile.
10. Calculated values carry a "Calculated by LOEF" label; unplayed or placeholder games are never shown as final; 2026 weeks 15-18 are never used.
11. **Three-click target**: every major information area is reachable within 3 clicks from home (header-menu links count as 2 because the menu must be opened). Verify with `scripts/click_depth.py _site /`.
12. Contrast: text 4.5:1, UI and graphics 3:1; record new colour pairs in `docs/DESIGN-CONTRAST.md`.

## 4. Required checks before any release
`scripts/validate.py`; `scripts/check_links.py` for `/` and `/leof/`; overflow at 390/768/1024/1440; keyboard; axe; click depth; accuracy scripts; visitor journeys (`docs/qa/visitor-journeys.md`). Scripts are in `scripts/qa/` (see `scripts/qa/README.md`); saved results are in `docs/qa/results/` and `scripts/qa/results/`.

## 5. Permanent quality standard: five criteria (added rc2)

Every development revision must be evaluated against all five criteria, and the validation report for each release is organised by them:

| Criterion | Question | Typical evidence |
|---|---|---|
| **Accuracy** | Is the information correct? | Accuracy scripts against the allowlisted Sleeper archive; `validate.py`; documented discrepancies preserved and labelled |
| **Functionality** | Does everything work as intended? | Internal links at `/` and `/leof/`, keyboard, search, filters, sort, anchor offsets, bracket rendering, workflows |
| **Visibility** | Is the information comfortably readable? | Contrast (text 4.5:1), font sizes, no unintended underlines, muted-but-readable loser scores |
| **Usability** | Can visitors naturally find and navigate the information? | Visitor journeys, click depth, breadcrumbs, prev/next, overflow at mobile/tablet/desktop |
| **Presentation** | Does each component have the appropriate amount of visual character and polish? | Visual inspection of screenshots at desktop, tablet and mobile; alignment, symmetry, spacing, centring, dead space; tier consistency |

**A successful automated test does not necessarily mean that a page is visually correct or enjoyable to use. Visual inspection remains a necessary part of quality assurance.** Every release therefore includes screenshots of the key pages at desktop, tablet and mobile widths, each looked at by a person (or reviewer) and findings recorded per criterion. Corrections are made through shared styles and reusable components, preserving the four presentation tiers, and never at the cost of readability or ease of use.
