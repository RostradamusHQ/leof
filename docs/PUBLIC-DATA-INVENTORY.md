# Public data inventory (rc4; first written in rc3, owner directive t23u section 6)

The repository is public, so everything committed is readable by anyone, even files the website never publishes. This page lists what is stored, what is published, and why each manager identifier is kept. Enforcement: `scripts/public_allowlist.py` (explicit allowlists; `--check` is deploy gate 3) and `scripts/repo_guard.py` (gate 2).

## 1. Stored in the repository but NOT published on the website — `data/raw/<season>/`

Allowlisted copies of public Sleeper API responses for 2023–2026 (4 seasons). They are build inputs only; `build_site.py` never copies `data/raw` into the site, and the built-site guard fails if it appears.

| File(s) | Count | Fields kept (everything else is removed) |
|---|---|---|
| `league.json` | 4 | league_id, name, season, status, total_rosters, previous_league_id, draft_id, sport, season_type, roster_positions, scoring_settings, settings; metadata: auto_continue, continued, keeper_deadline, latest_league_winner_roster_id |
| `users.json` | 4 | user_id, display_name, is_owner, is_bot, league_id; metadata: team_name. **No avatar field** (rc5, SEN-LOEF-011: all 14 `metadata.avatar` URLs removed; logos are resolved and locked in data/branding) |
| `rosters.json` | 4 | roster_id, owner_id, league_id, players, starters, reserve, taxi, keepers, settings; metadata: record, streak |
| `matchups/week-NN.json` | 84 | roster_id, matchup_id, points, custom_points, starters, starters_points, players, players_points |
| `winners_bracket.json`, `losers_bracket.json` | 8 | r, m, t1, t2, w, l, t1_from, t2_from, p |
| `draft.json` | 4 | draft_id, type, status, season, season_type, league_id, start_time, last_picked, created, settings; metadata: name, scoring_type, description |
| `draft_picks.json` | 4 | draft_id, pick_no, round, draft_slot, roster_id, player_id, is_keeper; metadata: first_name, last_name, position, team, player_id, status (NFL player info, no manager data; `picked_by` removed) |
| `transactions/week-NN.json` | 64 | transaction_id, type, status, leg, roster_ids, adds, drops, draft_picks, waiver_budget, created, status_updated (`creator`, `consenter_ids` removed) |
| `traded_picks.json` | 4 | season, round, roster_id, owner_id, previous_owner_id (all roster numbers) |
| `fetch-meta.json` | 1 | fetched_at_utc (time of the last Sleeper fetch) |

Removed everywhere (any depth, raw and public): email/phone/contact/address fields, notification preferences (`allow_pn*`, `restrict_pn*`, `allow_sms*`), nicknames (`p_nick_*`), `creator`, `consenter_ids`, `picked_by`, `co_owners`, tokens/sessions, user avatar ids, league avatar id, and the 12 retired Sleeper team-photo URLs (`data/branding/logo-blocklist.json`). No private messages, chats or credentials were ever stored.

## 2. Retained manager identifiers and why

| Identifier | Where | Why it is necessary |
|---|---|---|
| `user_id` | users.json; `owner_id` in rosters.json | Sleeper creates a new league (new roster/league ids) each season; `user_id` is the only stable link that keeps one manager's franchise continuous across 2023–2026. |
| `display_name` | users.json, public datasets, site | Public Sleeper handle; shown as the manager name and used where no team name exists (owner-approved, e.g. roster 10). |
| `metadata.team_name` | users.json, public datasets, site | The franchise name for each season (historical names are preserved). |
| `owner_id` | rosters.json | Joins each roster to its manager (`user_id`). |
| `roster_id` | everywhere | The franchise number used for every join (matchups, brackets, drafts, trades, URLs). Not personal. |
| `metadata.avatar` | users.json | **Removed in rc5** (SEN-LOEF-011). Not needed by the site; the logos are resolved and locked. Kept identifiers: `user_id`, `league_id`, `roster_id`, `owner_id` (joins and history across seasons). |
| `is_owner`, `is_bot` | users.json | League-role flags; keep bots out of the franchise list. |

No real names, contact details or account metadata of managers are stored. The co-commissioners' names appear only where the owner supplied them.

## 3. Published on the website — `data/public/`, `data/branding/franchises.json` and the HTML pages

| Dataset | Content |
|---|---|
| `seasons.json`, `current.json`, `refresh.json` | season chain, status, settings, last refresh time |
| `standings/`, `weekly/`, `matchups/`, `brackets/`, `champions.json` | official Sleeper results and derived tables (calculated values are labelled) |
| `h2h.json`, `h2h-alltime.csv`, `records.json`, `headlines-auto.json` | calculated rivalry and record tables |
| `drafts/`, `trades/`, `players/`, `players-used.json` | draft boards, completed trades, NFL player usage (names, positions, points; no images) |
| `franchises.json/.csv`, `data/branding/franchises.json` | roster id, display name, team name, monogram, colours, logo path, logo source, `logo_temporary`, `logo_label`, name history |

**`logo_temporary: true`** (owner-confirmed) marks a franchise whose logo is temporary: `logo_source: temporary_monogram` (rosters 11, 12) or `logo_source: temporary_original_emblem` (rosters 2, 3, 5, 6, 8, `logo_label: "Temporary original emblem"`). Managers may later submit original artwork. `data/branding/logo-blocklist.json` (retired photo URLs and hashes) is a repository-only control file and is **not** published on the site.

## 4. Verification (rc3, newly run)

- `public_allowlist.py --check`: 1,256 files checked, 0 fields outside the allowlists.
- `repo_guard.py` (repository) and `repo_guard.py --site` (both builds): pass.
- Accuracy scripts rerun against the fresh Sleeper dump after the allowlists were applied: see VALIDATION-REPORT.md (results unchanged by the privacy filtering).

## 5. Branding control files (rc4)

Stored in the repository, **not published** on the website (excluded when the site is built): `data/branding/branding-lock.json` (checksums of the owner-approved logos, colours and league branding), `data/branding/logo-blocklist.json` and, only when a refresh found something to review, `data/branding/pending-logo-changes.json` (roster, the manager's Sleeper avatar URL or team name as Sleeper reports it, status). Nothing in them is applied automatically. See `docs/BRANDING-ADMIN.md`.

## rc5 notes (SEN-LOEF-005 and SEN-LOEF-011)

- **Approved Sleeper logo URLs (kept, owner decision):** `data/public/franchises.json` and `data/branding/franchises.json` keep `sleeper_source_url` for the five approved Sleeper-uploaded logos only (rosters 1, 4, 7, 9 and 10). These are the approved, locked branding shown on the site. They are **not** retired photographs. They are recorded as approved and not retired in docs/CORRECTION-REGISTER.md.
- **Retired photographs (rosters 2, 3, 5, 6, 8):** no avatar id or URL of a retired photograph appears in any repository file, the built site or the datasets. `data/branding/logo-blocklist.json` (version 2) stores only SHA-256 hashes of the 12 retired avatar ids, the 12 URLs and the 15 image files; `scripts/avatar_hash.py` does the matching. The repository guard, the public-data allowlist, the refresh-path and branding-lock checks and the release audit all scan by hash, including every blob of the release commit.
- **Pending branding changes:** `data/branding/pending-logo-changes.json` (not published on the site) records the roster, team name, manager, change type and SHA-256 fingerprints of the new avatar. It never stores an avatar URL or id, and older records are converted to hashes.
