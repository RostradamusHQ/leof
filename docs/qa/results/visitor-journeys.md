# Visitor journeys (real clicks, headless Chrome, `qa/journeys.js`)
Result: **11/11 checks pass**. Log: `journeys-result.txt`.

| # | Journey | Steps | Clicks from home |
|---|---|---|---|
| J1 | Manager: this week's result to another franchise via a player's trade | home, whole scoreboard card (box score), a lineup player, "Trade record", franchise in the trade card, `/franchises/4.html` | 4 |
| J2 | Fan: 2025 champion's path to its top player | home, champion section "2025 bracket", bracket's championship game, "Top starter" callout, Bijan Robinson | 3 |
| J3 | Rivalry: pair to a specific game | home, Rivalries link, pair (header shows 4-2), meeting card, `2023 week 8` box score | 3 |
| J4 | Draft research | home, Drafts, 2025 draft, filter pos=RB + round=1 ("Showing 6 of 60") and sort by Franchise, a pick's player, current franchise | 4 |
| J4b | Trades filter | deep link `?season=2025` ("Showing 28 of 126"), scroll 500px, open a trade, Back | n/a |
| J5 | Mobile 390px | "Standings" quick link, sideways-scroll to PA column (reachable, no page overflow), search "Bonitto", select result, Bonitto profile; header stays sticky | 2 + search |

Back-button checks: after two Backs on J4 the URL query, both selects, the count text, `aria-sort` and scrollY (260 to 260) were restored; on J4b the filters and scrollY (500 to 500) were restored.

## Friction found and fixed
- Finding the standout player of a championship game meant scanning two lineups: added a "Top starter" callout (calculated, labelled) on every matchup page. J2 went from a lineup scan to 1 click.
- `search.html` was unreachable by links (only via the search form): added a footer link. Click-depth: 1631 of 1632 pages reachable before, 1632 of 1632 after.
- Rivalry, season and franchise pages had no way back to filtered trades: added `trades.html?season=` and `?franchise=` links.
- Standings and week results were buried below the champion on the homepage: reordered, plus a quick-links row.
- Test artefact (not a site bug): Puppeteer's auto-scroll before `click()` altered scroll in J4b, so the test now clicks a link already in view.
