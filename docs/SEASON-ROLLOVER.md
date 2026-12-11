# Annual transition to a new Sleeper league ID

Each Sleeper season is a separate league with its own league ID. When the league continues into a new season, Sleeper creates a new league whose `previous_league_id` points to the previous season's league. Following that chain backwards reaches every earlier season.

| Season | League ID | previous_league_id |
|---|---|---|
| 2023 | 986064785181601792 | — |
| 2024 | 1048688520887455744 | 986064785181601792 |
| 2025 | 1181074642106073088 | 1048688520887455744 |
| 2026 | 1312484971373412352 | 1181074642106073088 |

## Where the current league ID is configured

`scripts/pull_sleeper.py`:

```python
CURRENT_LEAGUE_ID = os.environ.get("SLEEPER_LEAGUE_ID", "1312484971373412352")
```

The environment variable `SLEEPER_LEAGUE_ID` overrides it for a one-off run. The committed default is the current season.

## What happens on a refresh

`pull_sleeper.py` starts at the current league ID and follows `previous_league_id` until there is none, writing `season-chain.json` and one set of files per season. `build_data.py` rebuilds the public datasets for **all** seasons in that chain, so earlier seasons are rebuilt from Sleeper each time and stay in the archive.

## When a new season starts (for example 2027)

1. In Sleeper, open the new season's league and copy its league ID (in the URL: `sleeper.com/leagues/<league_id>/...`).
2. Check that the new league's `previous_league_id` is the previous season's ID (the Sleeper API `https://api.sleeper.app/v1/league/<new_id>` shows it).
3. Change the default in `scripts/pull_sleeper.py` to the new ID, through a change package / pull request.
4. Run a manual refresh (**Actions → Refresh Sleeper data → Run workflow**) and review the pull request: the new season appears as "in progress", and earlier seasons keep their results.
5. Merge.

## How history is preserved

- Every season's allowlisted Sleeper archive stays in `data/raw/<season>/` in the repository (build input; not published).
- Derived public datasets in `data/public/` include all seasons (`seasons.json` lists the chain).
- Season-specific team and manager names come from that season's Sleeper data.
- Documented scoring discrepancies (for example the 2026 PF differences in `docs/DATA-NOTES.md`) are kept as recorded and shown with their warnings; refreshes do not silently change official historical results.
- A refresh regenerates `data/raw/` from the live Sleeper chain. If a past season were ever removed from Sleeper, do not merge the refresh PR that drops it: the committed `data/raw/<season>/` copy (and the rc releases) still hold it.

## Refresh details that do not change at rollover (rc3)

- The refresh uses only the public Sleeper API (no login). The latest complete week is never taken from the calendar: a week counts as scored when the league's `settings.last_scored_leg` has reached it and its matchups carry points (rc3 evidence, Dec 9, 2026: `last_scored_leg` 13, NFL state week 14, week 14 matchups all 0 points, so week 13 is the latest complete week).
- Each refresh run opens its PR on a unique branch (`data/sleeper-refresh-<date>-<ISO week>-r<run_id>-a<attempt>`); see `docs/WORKFLOWS.md`.
- Locked franchise emblems (`data/branding/logo-blocklist.json`) and approved logos carry over automatically. If a roster number changes in a new league, update the blocklist and the colours in `scripts/leofdata.py` through a reviewed PR.
- `data/raw/fetch-meta.json` and `data/public/refresh.json` record the fetch time.
