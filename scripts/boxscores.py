"""Box scores, calculated matchup metrics, and player appearance histories.

Official Sleeper results are never altered. Derived figures are labeled so they
can be omitted when a required input is missing.
"""
from __future__ import annotations

from collections import defaultdict

from leofdata import matchup_path, player_label, player_path, rounded

# Slot eligibility uses Sleeper roster_positions labels and catalog fantasy_positions.
# Unknown slot names fall back to an exact position match only.
OFFENSE_SLOTS = {
    "QB", "RB", "WR", "TE", "K", "DEF", "FLEX", "SUPER_FLEX",
    "REC_FLEX", "WRRB_FLEX", "WRRB_WR", "Q/W/R/T", "W/R/T", "W/T", "W/R",
}
IDP_SLOTS = {
    "DL", "LB", "DB", "IDP_FLEX", "DE", "DT", "NT", "CB", "S", "FS", "SS",
    "IDP", "EDGE", "ILB", "OLB",
}
SLOT_ELIGIBILITY = {
    "QB": {"QB"},
    "RB": {"RB"},
    "WR": {"WR"},
    "TE": {"TE"},
    "K": {"K"},
    "DEF": {"DEF", "DST"},
    "FLEX": {"RB", "WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"},
    "REC_FLEX": {"WR", "TE"},
    "WRRB_FLEX": {"WR", "RB"},
    "WRRB_WR": {"WR", "RB"},
    "W/R/T": {"WR", "RB", "TE"},
    "W/T": {"WR", "TE"},
    "W/R": {"WR", "RB"},
    "Q/W/R/T": {"QB", "WR", "RB", "TE"},
    "IDP_FLEX": {"DL", "LB", "DB", "DE", "DT", "NT", "EDGE", "EDG", "ILB", "OLB", "CB", "S", "FS", "SS", "IDP"},
    "DL": {"DL", "DE", "DT", "NT", "EDGE", "EDG"},
    "LB": {"LB", "ILB", "OLB"},
    "DB": {"DB", "CB", "S", "FS", "SS"},
    "DE": {"DE", "DL", "EDGE", "EDG"},
    "DT": {"DT", "DL", "NT"},
    "CB": {"CB", "DB"},
    "S": {"S", "FS", "SS", "DB"},
    "IDP": {"DL", "LB", "DB", "DE", "DT", "NT", "EDGE", "EDG", "ILB", "OLB", "CB", "S", "FS", "SS", "IDP"},
}
EMPTY_IDS = {None, "", "0", 0}


def starter_slots(roster_positions: list | None) -> list[str]:
    slots = []
    for p in roster_positions or []:
        if p in {"BN", "IR", "TAXI", "RESERVE"}:
            continue
        slots.append(p)
    return slots


def player_positions(player_id, catalog: dict) -> list[str] | None:
    if not catalog:
        return None
    entry = catalog.get(str(player_id))
    if not isinstance(entry, dict):
        return None
    fps = list(entry.get("fantasy_positions") or [])
    pos = entry.get("position")
    if pos and pos not in fps:
        fps.append(pos)
    return fps or None


def eligible_for(slot: str, positions: list[str] | None) -> bool:
    if not positions:
        return False
    allowed = SLOT_ELIGIBILITY.get(slot)
    if allowed is None:
        return slot in positions
    return bool(allowed.intersection(positions))


def is_empty_pid(pid) -> bool:
    return pid in EMPTY_IDS


def lineup_rows(matchup: dict, slots: list[str], catalog: dict) -> list[dict]:
    starters = matchup.get("starters") or []
    sp = matchup.get("starters_points") or []
    rows = []
    for i, slot in enumerate(slots):
        pid = starters[i] if i < len(starters) else None
        pts = sp[i] if i < len(sp) else None
        if is_empty_pid(pid):
            rows.append({
                "slot": slot,
                "player_id": None,
                "player_name": None,
                "position": None,
                "nfl_team": None,
                "points": rounded(pts) if pts is not None else None,
                "empty": True,
                "path": None,
            })
            continue
        lab = player_label(pid, catalog)
        rows.append({
            "slot": slot,
            "player_id": str(pid),
            "player_name": lab["full_name"],
            "position": lab["position"],
            "nfl_team": lab["team"],
            "points": rounded(pts) if pts is not None else None,
            "empty": False,
            "path": player_path(pid),
        })
    return rows


def bench_rows(matchup: dict, catalog: dict) -> list[dict]:
    starters = {str(p) for p in (matchup.get("starters") or []) if not is_empty_pid(p)}
    pts_map = matchup.get("players_points") or {}
    rows = []
    for pid in matchup.get("players") or []:
        if is_empty_pid(pid) or str(pid) in starters:
            continue
        lab = player_label(pid, catalog)
        raw_pts = pts_map.get(str(pid), pts_map.get(pid))
        rows.append({
            "player_id": str(pid),
            "player_name": lab["full_name"],
            "position": lab["position"],
            "nfl_team": lab["team"],
            "points": rounded(raw_pts) if raw_pts is not None else None,
            "path": player_path(pid),
        })
    rows.sort(key=lambda r: (-(r["points"] if r["points"] is not None else -9999), r["player_name"] or ""))
    return rows


def highest_scorers(matchup: dict, catalog: dict) -> list[dict] | None:
    pts_map = matchup.get("players_points") or {}
    if not pts_map:
        return None
    best = None
    for pid, pts in pts_map.items():
        if pts is None or is_empty_pid(pid):
            continue
        val = float(pts)
        if best is None or val > best:
            best = val
    if best is None:
        return None
    out = []
    for pid, pts in pts_map.items():
        if pts is None or is_empty_pid(pid):
            continue
        if abs(float(pts) - best) < 0.001:
            lab = player_label(pid, catalog)
            out.append({
                "player_id": str(pid),
                "player_name": lab["full_name"],
                "position": lab["position"],
                "nfl_team": lab["team"],
                "points": rounded(pts),
                "path": player_path(pid),
            })
    out.sort(key=lambda r: r["player_name"] or "")
    return out or None


def official_split(lineup: list[dict]) -> dict | None:
    if not lineup:
        return None
    off = 0.0
    defense = 0.0
    other = 0.0
    missing = False
    for row in lineup:
        pts = row.get("points")
        if pts is None and not row.get("empty"):
            missing = True
            continue
        pts = pts or 0
        slot = row.get("slot")
        if slot in OFFENSE_SLOTS:
            off += pts
        elif slot in IDP_SLOTS:
            defense += pts
        else:
            other += pts
    if missing and off == 0 and defense == 0:
        return None
    return {
        "offense": rounded(off),
        "defense": rounded(defense),
        "other": rounded(other) if other else 0.0,
        "method": (
            "Sum of official starters_points grouped by official starter slot. "
            "QB/RB/WR/TE/FLEX/SUPER_FLEX count as offense; DL/LB/DB/IDP_FLEX as defensive (IDP)."
        ),
    }


def starters_points_sum(matchup: dict) -> float | None:
    sp = matchup.get("starters_points")
    if not isinstance(sp, list) or not sp:
        return None
    return rounded(sum(p or 0 for p in sp))


def optimal_lineup(matchup: dict, slots: list[str], catalog: dict) -> dict | None:
    """Highest-scoring legal assignment of this week's matchup players to starter slots.

    Weekly taxi/IR lists are not in Sleeper matchup payloads, so they cannot be
    excluded reliably. Players missing fantasy_positions and position are skipped.
    The metric is omitted when the catalog is missing or not every slot can be filled.
    """
    if not catalog or not slots:
        return None
    pts_map = matchup.get("players_points") or {}
    candidates = []
    skipped_no_pos = []
    for pid in matchup.get("players") or []:
        if is_empty_pid(pid):
            continue
        positions = player_positions(pid, catalog)
        if not positions:
            skipped_no_pos.append(str(pid))
            continue
        raw = pts_map.get(str(pid), pts_map.get(pid))
        pts = float(raw) if raw is not None else 0.0
        lab = player_label(pid, catalog)
        elig_slots = [i for i, slot in enumerate(slots) if eligible_for(slot, positions)]
        if not elig_slots:
            continue
        candidates.append({
            "player_id": str(pid),
            "player_name": lab["full_name"],
            "position": lab["position"],
            "points": rounded(pts),
            "elig_slots": elig_slots,
        })
    nslots = len(slots)
    # Every slot must have at least one eligible candidate
    for i, slot in enumerate(slots):
        if not any(i in c["elig_slots"] for c in candidates):
            return None
    # Exact DP: process one player at a time, bitmask of filled slots (2^13).
    n = len(candidates)
    full = (1 << nslots) - 1
    NEG = -10**9
    # memo[i][mask] computed iteratively from the end
    # also keep choice to reconstruct: 0=skip, or 1+slot
    dp = [NEG] * (1 << nslots)
    dp[0] = 0.0
    choice = [[-1] * (1 << nslots) for _ in range(n)]
    # We go forward: after considering players 0..i-1, dp is best scores.
    # To reconstruct we store for each player the previous mask that was extended.
    prev_dp = dp
    snapshots = [prev_dp]
    how = []
    for i, c in enumerate(candidates):
        new_dp = list(prev_dp)
        came_from = [-1] * (1 << nslots)
        used_slot = [-1] * (1 << nslots)
        pts = c["points"]
        for mask, score in enumerate(prev_dp):
            if score <= NEG / 2:
                continue
            for s in c["elig_slots"]:
                bit = 1 << s
                if mask & bit:
                    continue
                nxt = mask | bit
                cand = score + pts
                if cand > new_dp[nxt]:
                    new_dp[nxt] = cand
                    came_from[nxt] = mask
                    used_slot[nxt] = s
        how.append((came_from, used_slot))
        prev_dp = new_dp
        snapshots.append(prev_dp)
    if prev_dp[full] <= NEG / 2:
        return None
    # Reconstruct: walk backwards
    assign = [None] * nslots
    mask = full
    for i in range(n - 1, -1, -1):
        came_from, used_slot = how[i]
        if came_from[mask] >= 0:
            s = used_slot[mask]
            assign[s] = i
            mask = came_from[mask]
    if any(x is None for x in assign):
        return None
    rows = []
    for slot, idx in zip(slots, assign):
        c = candidates[idx]
        rows.append({
            "slot": slot,
            "player_id": c["player_id"],
            "player_name": c["player_name"],
            "position": c["position"],
            "points": c["points"],
            "path": player_path(c["player_id"]),
        })
    official = matchup.get("points")
    missed = None
    total = rounded(prev_dp[full])
    if official is not None:
        missed = rounded(total - float(official))
    return {
        "points": total,
        "missed_points": missed,
        "lineup": rows,
        "players_missing_eligibility": skipped_no_pos or None,
        "note": (
            "Calculated by LOEF Lorekeeper. Highest-scoring assignment of this week's "
            "Sleeper matchup `players` list to official starter slots, using catalog "
            "fantasy_positions (and position as fallback). Weekly taxi and IR lists are "
            "not present on matchup files, so those players cannot be excluded week by week. "
            "Players with no position data are omitted from the pool."
        ),
    }



def preview_starters(lineup: list[dict]) -> list[dict]:
    out = []
    for row in lineup or []:
        out.append({
            "slot": row.get("slot"),
            "player_name": row.get("player_name"),
            "player_id": row.get("player_id"),
            "points": row.get("points"),
            "empty": row.get("empty"),
            "path": row.get("path"),
        })
    return out


def empty_record():
    return {"wins": 0, "losses": 0, "ties": 0, "games": 0}


def apply_result(rec, winner, roster, is_tie):
    rec = dict(rec)
    rec["games"] += 1
    if is_tie:
        rec["ties"] += 1
    elif winner == roster:
        rec["wins"] += 1
    else:
        rec["losses"] += 1
    return rec


def format_record(rec: dict) -> str:
    return f"{rec['wins']}–{rec['losses']}–{rec['ties']}"


def annotate_h2h_and_nav(games: list[dict]) -> None:
    """Mutate games (sorted later) with H2H entering the matchup and prev/next links."""
    games.sort(key=lambda g: (int(g["season"]), int(g["week"]), g["roster_a"], g["roster_b"]))
    # all-time and season records by pair+kind, updated after each game
    alltime = {"regular": defaultdict(empty_record), "playoff": defaultdict(empty_record)}
    season_map = {"regular": {}, "playoff": {}}  # (season, pair) -> rec

    def pair_key(g):
        return (g["roster_a"], g["roster_b"])  # already sorted ascending at build

    for g in games:
        pair = pair_key(g)
        kind = g["kind"]
        if kind not in ("regular", "playoff"):
            kind = "regular"
        season = g["season"]
        season_map[kind].setdefault((season, pair), empty_record())
        entering = {
            "season_regular": dict(season_map["regular"].get((season, pair), empty_record())),
            "season_playoff": dict(season_map["playoff"].get((season, pair), empty_record())),
            "alltime_regular": dict(alltime["regular"][pair]),
            "alltime_playoff": dict(alltime["playoff"][pair]),
        }
        for k, rec in entering.items():
            entering[k] = {**rec, "text": format_record(rec)}
        g["h2h_entering"] = entering
        # update after this game if scored
        if g.get("scored"):
            tie = g.get("winner") is None and (g.get("points_a") or 0) == (g.get("points_b") or 0) and (
                (g.get("points_a") or 0) or (g.get("points_b") or 0)
            )
            # increment from each franchise perspective stored as pair record:
            # store wins for roster_a vs roster_b in a structured way
            rec = dict(season_map[kind][(season, pair)])
            rec["games"] += 1
            if g.get("winner") is None or (
                g.get("points_a") == g.get("points_b") and g.get("scored")
            ):
                if g.get("points_a") == g.get("points_b"):
                    rec["ties"] += 1
                elif g.get("winner") == g["roster_a"]:
                    rec["wins"] += 1
                elif g.get("winner") == g["roster_b"]:
                    rec["losses"] += 1
            else:
                if g.get("winner") == g["roster_a"]:
                    rec["wins"] += 1
                elif g.get("winner") == g["roster_b"]:
                    rec["losses"] += 1
                else:
                    rec["ties"] += 1
            season_map[kind][(season, pair)] = rec
            alltime[kind][pair] = _merge_alltime(alltime[kind][pair], g)

    # prev/next in season week order (scored games only for nav of playable pages)
    by_season = defaultdict(list)
    by_fr = defaultdict(list)
    for i, g in enumerate(games):
        if g.get("scored"):
            by_season[g["season"]].append(i)
            by_fr[(g["season"], g["roster_a"])].append(i)
            by_fr[(g["season"], g["roster_b"])].append(i)
    for seq in by_season.values():
        for j, idx in enumerate(seq):
            games[idx].setdefault("nav", {})
            if j > 0:
                prev = games[seq[j - 1]]
                games[idx]["nav"]["season_prev"] = {"path": prev["path"], "week": prev["week"], "label": f"Week {prev['week']}"}
            if j + 1 < len(seq):
                nxt = games[seq[j + 1]]
                games[idx]["nav"]["season_next"] = {"path": nxt["path"], "week": nxt["week"], "label": f"Week {nxt['week']}"}
    for key, seq in by_fr.items():
        season, rid = key
        for j, idx in enumerate(seq):
            games[idx].setdefault("nav", {})
            games[idx]["nav"].setdefault("franchise", {})
            frnav = {}
            if j > 0:
                prev = games[seq[j - 1]]
                frnav["prev"] = {"path": prev["path"], "week": prev["week"]}
            if j + 1 < len(seq):
                nxt = games[seq[j + 1]]
                frnav["next"] = {"path": nxt["path"], "week": nxt["week"]}
            games[idx]["nav"]["franchise"][str(rid)] = frnav


def _merge_alltime(rec, g):
    rec = dict(rec)
    rec["games"] += 1
    if g.get("winner") == g["roster_a"]:
        rec["wins"] += 1
    elif g.get("winner") == g["roster_b"]:
        rec["losses"] += 1
    else:
        rec["ties"] += 1
    return rec


def h2h_for_roster(entering: dict, roster_id: int, roster_a: int) -> dict:
    """Flip W/L so the record is from roster_id's point of view."""
    def flip(rec):
        rec = dict(rec)
        if int(roster_id) != int(roster_a):
            rec["wins"], rec["losses"] = rec["losses"], rec["wins"]
        rec["text"] = format_record(rec)
        return rec
    return {k: flip(v) for k, v in entering.items()}


def collect_player_appearances(games: list[dict], catalog: dict, drafts, trades) -> dict:
    """Appearances we can prove from Sleeper: matchup player lists, drafts, completed trades.

    This is not a complete ownership history.
    """
    hist = {}

    def ensure(pid, fallback=None):
        pid = str(pid)
        if pid not in hist:
            lab = player_label(pid, catalog, fallback)
            positions = player_positions(pid, catalog)
            hist[pid] = {
                "player_id": pid,
                "full_name": lab["full_name"],
                "position": lab["position"],
                "nfl_team": lab["team"],
                "fantasy_positions": positions,
                "catalog_snapshot": True,
                "path": player_path(pid),
                "appearances": [],
                "drafts": [],
                "trades": [],
                "completeness": {
                    "status": "incomplete",
                    "notes": [
                        "Ownership and statistics below are limited to what the public Sleeper files prove.",
                        "A week is listed only when this player appears in that week's matchup `players` list. Gaps do not prove the player was unowned, and a listing does not reconstruct taxi, IR, or waiver timing.",
                        "Name, position and NFL team come from the NFL player catalog snapshot used at build time (and draft metadata when present). They are not a weekly historical record and may not match the player's team or status in that season.",
                        "Sleeper matchup files do not include weekly taxi or IR lists, so those assignments cannot be verified here.",
                        "Where a figure cannot be proven, it is omitted rather than estimated.",
                    ],
                },
            }
        return hist[pid]

    for g in games:
        if not g.get("scored"):
            continue
        for side in ("a", "b"):
            mu = g.get(f"raw_{side}") or {}
            rid = g[f"roster_{side}"]
            starters = {str(p) for p in (mu.get("starters") or []) if not is_empty_pid(p)}
            pts_map = mu.get("players_points") or {}
            slot_of = {}
            slots = g.get("slots") or []
            for i, pid in enumerate(mu.get("starters") or []):
                if not is_empty_pid(pid) and i < len(slots):
                    slot_of[str(pid)] = slots[i]
            for pid in mu.get("players") or []:
                if is_empty_pid(pid):
                    continue
                rec = ensure(pid)
                raw_pts = pts_map.get(str(pid), pts_map.get(pid))
                rec["appearances"].append({
                    "season": g["season"],
                    "week": g["week"],
                    "roster_id": rid,
                    "team_name": g.get(f"team_{side}"),
                    "display_name": g.get(f"display_{side}"),
                    "points": rounded(raw_pts) if raw_pts is not None else None,
                    "started": str(pid) in starters,
                    "slot": slot_of.get(str(pid)),
                    "matchup_path": g["path"],
                    "opponent_roster_id": g["roster_b"] if side == "a" else g["roster_a"],
                    "kind": g["kind"],
                    "unverified_ownership": True,
                })

    for d in drafts or []:
        for p in d.get("picks") or []:
            pid = p.get("player_id")
            if is_empty_pid(pid):
                continue
            rec = ensure(pid, {"first_name": None, "last_name": None, "position": p.get("position"), "team": p.get("nfl_team")})
            if p.get("player_name") and rec["full_name"].startswith("Unknown player"):
                rec["full_name"] = p["player_name"]
            rec["drafts"].append({
                "season": d["season"],
                "pick_no": p.get("pick_no"),
                "round": p.get("round"),
                "roster_id": p.get("roster_id"),
                "display_name": p.get("display_name"),
                "team_name": p.get("team_name"),
                "draft_path": f"drafts/{d['season']}.html",
            })

    for t in trades or []:
        for a in t.get("assets") or []:
            if a.get("kind") != "player" or is_empty_pid(a.get("player_id")):
                continue
            rec = ensure(a.get("player_id"), None)
            if a.get("player_name") and rec["full_name"].startswith("Unknown player"):
                rec["full_name"] = a["player_name"]
            rec["trades"].append({
                "season": t["season"],
                "week": t.get("week"),
                "transaction_id": t.get("transaction_id"),
                "to_roster_id": a.get("to_roster_id"),
                "from_roster_id": a.get("from_roster_id"),
                "trade_path": f"trades/{t['transaction_id']}.html",
                "created_local": t.get("created_local"),
            })

    for rec in hist.values():
        rec["appearances"].sort(key=lambda x: (int(x["season"]), int(x["week"]), x["roster_id"]))
        started = [a for a in rec["appearances"] if a.get("started") and a.get("points") is not None]
        scored = [a for a in rec["appearances"] if a.get("points") is not None]
        rec["proven_start_count"] = len([a for a in rec["appearances"] if a.get("started")])
        rec["proven_appearance_count"] = len(rec["appearances"])
        rec["proven_points_in_listed_weeks"] = rounded(sum(a["points"] or 0 for a in scored)) if scored else None
        rec["proven_points_as_starter"] = rounded(sum(a["points"] or 0 for a in started)) if started else None
        rec["stats_are_partial"] = True
    return hist



def playoff_week_start(league: dict) -> int:
    return int((league.get("settings") or {}).get("playoff_week_start") or 15)


def build_matchup_dataset(bundles, standings_by_season, catalog, champions) -> list[dict]:
    """Every official paired game (regular season and playoffs) that exists in the files."""
    games = []
    champ_keys = set()
    for ch in champions or []:
        for g in (ch.get("winners_bracket") or ch.get("tree", {}).get("scored_winners_bracket") or []):
            if g.get("p") == 1 and g.get("t1") and g.get("t2") and g.get("week"):
                champ_keys.add((str(ch["season"]), int(g["week"]), frozenset((int(g["t1"]), int(g["t2"])))))
            # scored_winners_bracket may use week from enrichment
        tree = ch.get("tree") or {}
        cg = tree.get("championship") or {}
        if cg.get("played") and cg.get("t1") and cg.get("t2"):
            a = (cg["t1"] or {}).get("roster_id") or (cg["top"] or {}).get("roster_id")
            b = (cg["t2"] or {}).get("roster_id") or (cg["bottom"] or {}).get("roster_id")
            if a and b and cg.get("week"):
                champ_keys.add((str(ch["season"]), int(cg["week"]), frozenset((int(a), int(b)))))

    for bundle in bundles:
        season = bundle["season"]
        standings = standings_by_season[season]
        by = {r["roster_id"]: r for r in standings}
        league = bundle["league"]
        slots = starter_slots(league.get("roster_positions"))
        last = (league.get("settings") or {}).get("last_scored_leg") or 0
        pstart = playoff_week_start(league)
        # walk weeks 1-17 for official paired games
        for week in range(1, 18):
            mus = bundle["matchups"].get(week) or []
            groups = defaultdict(list)
            for m in mus:
                mid = m.get("matchup_id")
                if mid is None:
                    continue
                groups[mid].append(m)
            for mid, group in groups.items():
                if len(group) != 2:
                    continue
                a, b = group
                if a["roster_id"] > b["roster_id"]:
                    a, b = b, a
                pa, pb = a.get("points") or 0, b.get("points") or 0
                scored = bool(pa or pb) and week <= int(last or 0)
                if not scored and week > int(last or 0):
                    # future unscored placeholders — skip dedicated pages
                    continue
                if not scored:
                    # past week with 0-0? still a played week if last_scored covers it
                    if week <= int(last or 0):
                        scored = True
                    else:
                        continue
                ra, rb = by.get(a["roster_id"], {}), by.get(b["roster_id"], {})
                winner = a["roster_id"] if pa > pb else (b["roster_id"] if pb > pa else None)
                kind = "playoff" if week >= pstart else "regular"
                is_champ = (str(season), int(week), frozenset((a["roster_id"], b["roster_id"]))) in champ_keys
                path = matchup_path(season, week, a["roster_id"], b["roster_id"])
                lineup_a = lineup_rows(a, slots, catalog) if scored else None
                lineup_b = lineup_rows(b, slots, catalog) if scored else None
                sum_a = starters_points_sum(a)
                sum_b = starters_points_sum(b)
                off_pts = float(a.get("points") or 0)
                game = {
                    "season": season,
                    "week": week,
                    "matchup_id": mid,
                    "kind": kind,
                    "scored": scored,
                    "is_championship": is_champ,
                    "path": path,
                    "roster_a": a["roster_id"],
                    "roster_b": b["roster_id"],
                    "team_a": ra.get("team_name") or ra.get("display_name"),
                    "team_b": rb.get("team_name") or rb.get("display_name"),
                    "display_a": ra.get("display_name"),
                    "display_b": rb.get("display_name"),
                    "points_a": rounded(pa),
                    "points_b": rounded(pb),
                    "winner": winner,
                    "margin": rounded(abs(pa - pb)) if scored else None,
                    "combined": rounded(pa + pb) if scored else None,
                    "slots": slots,
                    "lineup_a": lineup_a,
                    "lineup_b": lineup_b,
                    "bench_a": bench_rows(a, catalog) if scored else None,
                    "bench_b": bench_rows(b, catalog) if scored else None,
                    "highest_a": highest_scorers(a, catalog) if scored else None,
                    "highest_b": highest_scorers(b, catalog) if scored else None,
                    "split_a": official_split(lineup_a) if lineup_a else None,
                    "split_b": official_split(lineup_b) if lineup_b else None,
                    "starters_sum_a": sum_a,
                    "starters_sum_b": sum_b,
                    "starters_sum_mismatch_a": (
                        sum_a is not None and abs(sum_a - rounded(pa)) > 0.02
                    ),
                    "starters_sum_mismatch_b": (
                        sum_b is not None and abs(sum_b - rounded(pb)) > 0.02
                    ),
                    "optimal_a": optimal_lineup(a, slots, catalog) if scored and catalog else None,
                    "optimal_b": optimal_lineup(b, slots, catalog) if scored and catalog else None,
                    "raw_a": a,
                    "raw_b": b,
                }
                games.append(game)

    annotate_h2h_and_nav(games)
    # Drop raw matchup blobs from the public-facing copy after previews/history use them
    return games


def public_matchup(game: dict) -> dict:
    """Strip raw matchup payloads before writing public JSON."""
    out = {k: v for k, v in game.items() if k not in {"raw_a", "raw_b"}}
    # Flip H2H into both perspectives for the page
    entering = game.get("h2h_entering")
    if entering:
        out["h2h_entering_a"] = h2h_for_roster(entering, game["roster_a"], game["roster_a"])
        out["h2h_entering_b"] = h2h_for_roster(entering, game["roster_b"], game["roster_a"])
    return out


def notables_from_games(games: list[dict]) -> dict:
    """Closest and highest-scoring official paired games. Scored games only."""
    scored = [g for g in games if g.get("scored") and g.get("margin") is not None]
    if not scored:
        return {}

    def slim(g, extra=None):
        d = {
            "season": g["season"],
            "week": g["week"],
            "path": g["path"],
            "roster_a": g["roster_a"],
            "roster_b": g["roster_b"],
            "team_a": g["team_a"],
            "team_b": g["team_b"],
            "display_a": g["display_a"],
            "display_b": g["display_b"],
            "points_a": g["points_a"],
            "points_b": g["points_b"],
            "winner": g["winner"],
            "margin": g["margin"],
            "combined": g["combined"],
            "kind": g["kind"],
            "is_championship": g.get("is_championship"),
        }
        if extra:
            d.update(extra)
        return d

    closest_sorted = sorted(scored, key=lambda g: (g["margin"], int(g["season"]), g["week"]))
    combined_sorted = sorted(scored, key=lambda g: (-g["combined"], int(g["season"]), g["week"]))
    individual = []
    for g in scored:
        individual.append((g["points_a"], g, "a"))
        individual.append((g["points_b"], g, "b"))
    individual.sort(key=lambda x: (-x[0], int(x[1]["season"]), x[1]["week"]))

    def individual_entry(pts, g, side):
        opp = "b" if side == "a" else "a"
        return slim(g, {
            "roster_id": g[f"roster_{side}"],
            "display_name": g[f"display_{side}"],
            "team_name": g[f"team_{side}"],
            "points": pts,
            "opponent_roster_id": g[f"roster_{opp}"],
            "opponent_name": g[f"team_{opp}"],
            "opponent_points": g[f"points_{opp}"],
        })

    return {
        "closest_games": [slim(g) for g in closest_sorted[:10]],
        "closest_game": slim(closest_sorted[0]),
        "highest_combined_games": [slim(g) for g in combined_sorted[:10]],
        "highest_combined_game": slim(combined_sorted[0]),
        "highest_individual_scores": [individual_entry(pts, g, side) for pts, g, side in individual[:10]],
        "highest_individual_score": individual_entry(*individual[0]),
        "scope_note": (
            "These lists use official Sleeper paired-matchup points for every scored "
            "regular-season and playoff game in the archive, including in-progress seasons. "
            "Week 18 unpaired points are excluded."
        ),
    }
