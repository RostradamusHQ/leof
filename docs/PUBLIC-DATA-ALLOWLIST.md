# Public-data field allowlists (rc2)

Public data uses explicit allowlists per entity instead of copying raw Sleeper responses. The allowlists live in `scripts/public_allowlist.py`, which is re-applied after every data refresh (`pull_sleeper.py`) and checked by the repository guard in the pull-request check (`python scripts/public_allowlist.py --check` fails if any field outside the lists is present).

## Where data lives

| Location | Contents | Published? |
|---|---|---|
| `data/raw/<season>/` | Allowlisted copy of the Sleeper archive (build input, so refreshes and checks can rebuild and compare) | **No** — excluded from the generated site and from the historical datasets zip |
| `data/public/` | Derived public datasets (standings, matchups, brackets, drafts, trades, players, records…) built from `data/raw` | Yes (site downloads page and datasets zip) |
| `data/branding/` | Franchise names, colours, approved-logo flags and logo provenance | Yes (branding) |

## Allowed fields in `data/raw`

| Entity (file) | Allowed top-level fields | Allowed `metadata` keys |
|---|---|---|
| league (`league.json`) | league_id, name, season, status, total_rosters, previous_league_id, draft_id, sport, season_type, roster_positions, scoring_settings, settings, metadata | auto_continue, continued, keeper_deadline, latest_league_winner_roster_id |
| users (`users.json`) | user_id, display_name, is_owner, is_bot, league_id, metadata | team_name (rc5: `avatar` removed, SEN-LOEF-011) |
| rosters (`rosters.json`) | roster_id, owner_id, league_id, players, starters, reserve, taxi, keepers, settings, metadata | record, streak |
| matchups (`matchups/week-NN.json`) | roster_id, matchup_id, points, custom_points, starters, starters_points, players, players_points | — |
| brackets (`winners_bracket.json`, `losers_bracket.json`) | r, m, t1, t2, w, l, t1_from, t2_from, p | — |
| draft (`draft.json`) | draft_id, type, status, season, season_type, league_id, start_time, last_picked, created, settings, metadata | name, scoring_type, description |
| draft picks (`draft_picks.json`) | draft_id, pick_no, round, draft_slot, roster_id, player_id, is_keeper, metadata | first_name, last_name, position, team, player_id, status |
| transactions (`transactions/week-NN.json`) | transaction_id, type, status, leg, roster_ids, adds, drops, draft_picks, waiver_budget, created, status_updated | — |
| traded picks (`traded_picks.json`) | season, round, roster_id, owner_id, previous_owner_id | — |
| `fetch-meta.json` | fetched_at_utc | — |

## Removed personal / user-level fields

| Removed | Why |
|---|---|
| `transactions.creator`, `transactions.consenter_ids` | User IDs of who created/approved a transaction; not needed |
| `draft_picks.picked_by` | User ID of the picker; `roster_id` is kept |
| `rosters.co_owners` | User-level co-owner IDs |
| `users.avatar` | Personal Sleeper profile avatar (a person's image). Team logos come from `users.metadata.avatar` |
| `rosters.metadata.p_nick_*` | Personal player nicknames |
| `league.avatar`, `seasons.json` `avatar` | Sleeper league avatar ID; the league crest is the approved LOEF crest |
| bracket `t1_original`, `t2_original` | Losers-bracket references not used by any build script or template |

`owner_id` / `user_id` are Sleeper's public numeric identifiers used to link a franchise across seasons; they are not contact details. No emails, phone numbers or notification settings are stored (metadata keys starting with `allow_pn`, `restrict_pn`, `allow_sms` are dropped).

## Derived public datasets (`data/public`)

The derived datasets are produced by `build_data.py` from the allowlisted archive and contain league results and derived statistics. The same script removes the passthrough keys above wherever they appear in `data/public`. Player records contain NFL player facts (name, position, team, stats) only — no photographs.
