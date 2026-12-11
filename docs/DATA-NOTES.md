# Data notes

All standings, scores, brackets, drafts and trades on this site are taken from the public Sleeper API (`https://api.sleeper.app/v1`). Nothing is invented.

## Official points versus weekly sums

For completed seasons (2023–2025), official roster `fpts` equals the sum of weekly matchup points for regular-season weeks 1–14.

For the 2026 season (in progress), official roster `fpts` and the sum of the scored weekly matchup points match for nine of twelve rosters. Three discrepancies are left as warnings, not silently corrected. They have kept the same size at every refresh, so Sleeper has not corrected them:

| Roster | rc2 (through week 12, refreshed Dec 3, 2026) | rc3 (through week 13, refreshed Dec 9, 2026) | Difference |
|---|---|---|---|
| 1 | official 1829.96 vs weekly sum 1829.46 | official 1926.70 vs weekly sum 1926.20 | +0.50 |
| 2 | official 1923.35 vs weekly sum 1924.35 | official 2050.51 vs weekly sum 2051.51 | −1.00 |
| 5 | official 1816.03 vs weekly sum 1815.53 | official 1961.35 vs weekly sum 1960.85 | +0.50 |

How validation treats them (rc5, SEN-LOEF-001):
- The regular-season length comes from the league settings (playoff_week_start minus 1), not a fixed number.
- Only these exact differences (2026: roster 1 +0.50, roster 2 -1.00, roster 5 +0.50; official minus weekly sum) are known warnings. Any other difference, or a change in the size of one of these, is an error once Sleeper marks the season complete.
- While the season is in progress, an undocumented difference is a warning, because Sleeper may not yet have processed the latest week into the official totals. It becomes an error when the season is complete.
- Official values are never changed. Test: scripts/tests/test_season_complete.py and Sentinel scenario S10 (scripts/qa/sentinel_adapter.py).

Standings always display official roster `fpts`. Weekly results and rivalries use matchup points.

## Week 18

Completed seasons include week 18 files with points but no paired `matchup_id`. Those points are not part of official PF and are not used in records or head-to-head.

## Head-to-head

Rivalries count only regular-season games in which exactly two rosters share a numeric `matchup_id`. Playoff and consolation games are stored separately in bracket and weekly files.

## Privacy

User notification flags (`allow_sms`, `allow_pn`, and related metadata) are stripped from the public archive. Failed waiver bids are omitted from `data/raw` transactions. Public trade lists include completed trades only. Player extracts include name, position and NFL team — not birth, school, or injury fields.

## Franchise logos

Current team uploads (`metadata.avatar` on Sleeper) are preferred. A unique Sleeper user avatar is used only when no team upload exists and the avatar hash is not shared with another current franchise. Franchises 11 (jasonsmith6) and 12 (hillzi420) had no unique original and use a temporary monogram, marked as such in `data/branding/franchises.json`. Managers may replace branding through a reviewed pull request.

## Names

Display names and team names come from Sleeper. Leading or trailing spaces and embedded newlines are preserved in raw fields and normalized for display only.


## Playoff brackets

Each season’s playoff tree is derived from that season’s Sleeper `winners_bracket` and league settings, not from a hard-coded 6-team template.

Settings observed in every Sleeper season on file (2023–2026):

- `playoff_teams` = 6
- `playoff_week_start` = 15
- `playoff_type` = 1 (a winners bracket and a losers/consolation bracket are both present; the tree uses the winners bracket only)
- `playoff_round_type` = 0, and each winners-bracket round occupies a single week (15, 16, 17)
- `playoff_seed_type` = 0, with no other seed or reseed flag in the league object

Seeds are regular-season standing ranks 1–6 (sort: wins, then ties, then official PF). In every completed season, ranks 1–2 are the sides that first appear in round 2 with no `t1_from`/`t2_from` (first-round byes). Ranks 3–6 play in round 1.

Later-round pairings follow each game’s `t1_from` / `t2_from` pointers (`w` = winner of match `m`, `l` = loser of match `m`). Validation requires those pointers to match the actual `t1`/`t2` of completed games. They are not assumed from seed numbers, so a reseed would be picked up automatically. In 2023–2025 the pointers keep each quarterfinal winner in the same half as the corresponding bye (no reseeding was observed).

Scores attach only when a scored paired matchup in weeks 15–17 contains both rosters, and only for weeks at or before `last_scored_leg`. Unscored 0–0 placeholders are ignored. For 2026, weeks 15–18 exist as 0–0 pairings that do **not** match the projected winners bracket; those files are not used on the provisional tree.

All three completed seasons, and the 2026 projection, infer the same structural layout (`six_team_byes`): two quarterfinals, two semifinals that each include a bye, a championship (`p = 1`), and a third-place game (`p = 3`). The fifth-place game (`p = 5`) is stored in the JSON and omitted from the title-path tree. The losers-bracket consolation title is not the league championship.

A reference layout mockup lives at `docs/design/playoff-bracket-reference.svg`.

## Matchup pages and URL scheme

Every official paired game (regular season and playoffs, including scored 2026 weeks) has a shareable page. Week 18 unpaired rows are not pages.

Canonical URL, keyed only on season, week, and roster IDs (sorted ascending, never team names):

`/seasons/{season}/week-{week}/roster-{lowId}-vs-roster-{highId}.html`

Example: the 2025 championship is `/seasons/2025/week-17/roster-1-vs-roster-8.html`. Public JSON for the same week is `data/public/matchups/2025/week-17.json`.

Sections labeled **Official Sleeper result** copy `points`, `starters`, `starters_points`, and `players_points`. Sections labeled **Calculated by LOEF Lorekeeper** (offensive/defensive slot split, optimal lineup and missed points, head-to-head entering the game) are derived and are omitted when a required input is missing.

Optimal lineup is the highest-scoring assignment of that week’s matchup `players` list to official starter slots, using catalog `fantasy_positions` (and `position` as fallback). FLEX accepts RB/WR/TE; SUPER_FLEX also accepts QB; IDP_FLEX accepts DL/LB/DB and common aliases (DE, DT, CB, S, and similar). Weekly taxi and IR lists are **not** present on Sleeper matchup files, so those players cannot be excluded week by week. Validation flags any game whose `starters_points` sum does not equal official matchup points.

## Player profiles

A profile is built when a player appears in a draft, a completed trade, or a weekly matchup `players` list. Profiles are explicitly marked **incomplete/unverified**. A listed week proves only that the player was on that matchup roster; gaps do not prove the player was unowned, and the files do not reconstruct taxi, IR, or waiver timing. NFL name, position, and team come from the catalog snapshot at build time (and draft metadata when present), not from a weekly historical record. Point totals on a profile add only the listed weeks and are not a complete career record.

## Closest and highest-scoring games

These lists use official Sleeper paired-matchup points for every scored regular-season and playoff game in the archive (weeks 1–17, including in-progress seasons). Week 18 unpaired points are excluded. Current verified values are recorded on the records page and in the public `records.json`.


## Player career summaries

Player profiles add a career timeline and ownership table from completed drafts and completed transactions (trades, successful waiver claims, free-agent adds and drops, commissioner moves). Failed waiver bids remain omitted from the public archive, so a rejected claim will not appear.

The 2026 franchise on a profile is the current Sleeper roster snapshot (including taxi and reserve when listed). It is not a weekly historical roster.

Playoff point splits count winners-bracket games only. Losers-bracket games are labeled consolation. First-round bye weeks often have official `players_points` with a null `matchup_id` and no opponent; those weeks are included in point totals and labeled unpaired. Week 18 unpaired points are still excluded, consistent with official PF.

Scoring notes on season tables:

- 2023: no kickoff or punt return yards; 16-man bench
- 2024 and 2025: kr_yd and pr_yd at 0.1; 20-man bench
- 2026: kr_yd 0.04 and pr_yd 0.05; 20-man bench

Point totals are sums of official `players_points` for listed weeks 1–17 only. They are not a Sleeper-published career line, and they are incomplete if a player is missing from a week’s matchup file.
