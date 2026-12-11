"""Enrich player profiles with career summaries from drafts, completed
transactions, and official matchup players_points.

Does not invent ownership or statistics. Unproven gaps are marked as such.
"""
from __future__ import annotations

import sys
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from boxscores import EMPTY_IDS, is_empty_pid, player_path, starter_slots
from leofdata import (
    display_text,
    load_json,
    matchup_path,
    ms_to_local,
    player_label,
    rounded,
    trade_path,
    write_json,
)

RAW = ROOT / "data" / "raw"
PUB = ROOT / "data" / "public"

# Documented from league scoring_settings / roster_positions across seasons.
SCORING_NOTES = {
    "2023": "2023 scoring did not include kickoff or punt return yards. Bench was 16 spots.",
    "2024": "2024 scoring: kickoff and punt return yards were worth 0.1 points each. Bench was 20 spots.",
    "2025": "2025 scoring: kickoff and punt return yards were worth 0.1 points each. Bench was 20 spots.",
    "2026": "2026 scoring: kickoff return yards 0.04 and punt return yards 0.05. Bench was 20 spots.",
}

KIND_LABELS = {
    "regular": "Regular season",
    "winners_bracket": "Playoffs (winners bracket)",
    "consolation": "Consolation (losers bracket)",
    "unpaired_playoff": "Unpaired playoff week (no opponent)",
    "other_playoff": "Other playoff-week game",
}


def _standings_names(season: str) -> dict:
    path = PUB / "standings" / f"{season}.json"
    if not path.exists():
        return {}
    return {r["roster_id"]: r for r in load_json(path)}


def _name(row: dict | None, roster_id: int | None) -> dict:
    if roster_id is None:
        return {"roster_id": None, "display_name": None, "team_name": None}
    row = row or {}
    return {
        "roster_id": int(roster_id),
        "display_name": row.get("display_name"),
        "team_name": row.get("team_name"),
        "label": display_text(row.get("team_name")) or display_text(row.get("display_name")) or f"Franchise {roster_id}",
    }


def load_bracket_pair_maps():
    """week+pair -> ('winners'|'losers', placement) for each season."""
    maps = {}
    br_dir = PUB / "brackets"
    if not br_dir.exists():
        return maps
    for path in br_dir.glob("*.json"):
        data = load_json(path)
        season = str(data["season"])
        wb, lb = {}, {}
        for g in data.get("winners_bracket") or []:
            t1, t2, week = g.get("t1"), g.get("t2"), g.get("week")
            if t1 and t2 and week:
                wb[frozenset((int(t1), int(t2)))] = {"week": int(week), "p": g.get("p"), "m": g.get("m")}
        for g in data.get("losers_bracket") or []:
            t1, t2 = g.get("t1"), g.get("t2")
            week = g.get("week")
            # losers_bracket may not be score-enriched; fall back to round week later
            if t1 and t2:
                lb[frozenset((int(t1), int(t2)))] = {"week": int(week) if week else None, "p": g.get("p"), "m": g.get("m"), "r": g.get("r")}
        champ = (data.get("tree") or {}).get("championship") or {}
        maps[season] = {
            "winners": wb,
            "losers": lb,
            "playoff_week_start": (data.get("tree") or {}).get("settings", {}).get("playoff_week_start") or 15,
            "championship": champ,
        }
    return maps


def classify_appearance(season, week, roster_id, opponent_id, unpaired, maps, playoff_start=15):
    info = maps.get(str(season)) or {}
    start = int(info.get("playoff_week_start") or playoff_start)
    if week < start:
        return "regular", False
    if unpaired or opponent_id is None:
        return "unpaired_playoff", False
    pair = frozenset((int(roster_id), int(opponent_id)))
    w = (info.get("winners") or {}).get(pair)
    if w and (w.get("week") is None or w.get("week") == int(week)):
        return "winners_bracket", w.get("p") == 1
    l = (info.get("losers") or {}).get(pair)
    if l and (l.get("week") is None or l.get("week") == int(week)):
        return "consolation", False
    # If losers weren't week-tagged, still treat playoff-week pair in losers map as consolation
    if l:
        return "consolation", False
    return "other_playoff", False


def championship_sides(maps, season):
    ch = (maps.get(str(season)) or {}).get("championship") or {}
    ids = set()
    for side in ("t1", "t2", "top", "bottom"):
        rec = ch.get(side) or {}
        rid = rec.get("roster_id") if isinstance(rec, dict) else None
        if rid:
            ids.add(int(rid))
    week = ch.get("week")
    path = ch.get("matchup_path")
    return week, ids, path


def collect_unpaired_appearances(catalog, names_by_season, maps):
    """Scored weeks 1–17 with null matchup_id (e.g. first-round byes). Week 18 is excluded."""
    out = defaultdict(list)
    for season_dir in sorted(RAW.iterdir()):
        if not season_dir.is_dir() or not (season_dir / "league.json").exists():
            continue
        season = season_dir.name
        league = load_json(season_dir / "league.json")
        last = int((league.get("settings") or {}).get("last_scored_leg") or 0)
        start = int((league.get("settings") or {}).get("playoff_week_start") or 15)
        slots = starter_slots(league.get("roster_positions"))
        names = names_by_season.get(season) or {}
        for week in range(1, min(last, 17) + 1):
            f = season_dir / "matchups" / f"week-{week:02d}.json"
            if not f.exists():
                continue
            for m in load_json(f):
                if m.get("matchup_id") is not None:
                    continue
                pts_total = m.get("points") or 0
                if not pts_total and not (m.get("players_points") or {}):
                    continue
                rid = m.get("roster_id")
                pts_map = m.get("players_points") or {}
                starters = list(m.get("starters") or [])
                starter_set = {str(p) for p in starters if not is_empty_pid(p)}
                slot_of = {}
                for i, pid in enumerate(starters):
                    if not is_empty_pid(pid) and i < len(slots):
                        slot_of[str(pid)] = slots[i]
                row = names.get(rid, {})
                kind, _ = classify_appearance(season, week, rid, None, True, maps, start)
                for pid in m.get("players") or []:
                    if is_empty_pid(pid):
                        continue
                    raw_pts = pts_map.get(str(pid), pts_map.get(pid))
                    out[str(pid)].append({
                        "season": season,
                        "week": week,
                        "roster_id": rid,
                        "team_name": row.get("team_name"),
                        "display_name": row.get("display_name"),
                        "points": rounded(raw_pts) if raw_pts is not None else None,
                        "started": str(pid) in starter_set,
                        "slot": slot_of.get(str(pid)),
                        "matchup_path": None,
                        "opponent_roster_id": None,
                        "kind": kind,
                        "is_championship": False,
                        "unpaired": True,
                        "unpaired_reason": (
                            "No paired matchup_id this week (typical for a first-round bye). "
                            "Official players_points are listed; there is no opponent box score."
                        ),
                        "unverified_ownership": True,
                    })
    return out


def collect_transaction_events(catalog, names_by_season, trades_by_id):
    events_by_player = defaultdict(list)
    for season_dir in sorted(RAW.iterdir()):
        if not season_dir.is_dir():
            continue
        season = season_dir.name
        td = season_dir / "transactions"
        if not td.exists():
            continue
        names = names_by_season.get(season) or {}
        for f in sorted(td.iterdir()):
            for t in load_json(f):
                if t.get("status") and t.get("status") != "complete":
                    continue
                typ = t.get("type") or "unknown"
                ts = t.get("created") or 0
                week = t.get("leg")
                tid = t.get("transaction_id")
                adds = t.get("adds") or {}
                drops = t.get("drops") or {}
                wb = t.get("waiver_budget") or []
                # map player -> from/to
                for pid, to_rid in adds.items():
                    if is_empty_pid(pid):
                        continue
                    from_rid = drops.get(str(pid), drops.get(pid))
                    ev_kind = {
                        "waiver": "waiver_add",
                        "free_agent": "fa_add",
                        "trade": "traded",
                        "commissioner": "commissioner_add",
                    }.get(typ, f"{typ}_add")
                    ev = {
                        "kind": ev_kind if typ != "trade" else "traded",
                        "txn_type": typ,
                        "role": "add",
                        "ts": ts,
                        "created_local": ms_to_local(ts),
                        "season": season,
                        "week": week,
                        "roster_id": int(to_rid) if to_rid is not None else None,
                        "from_roster_id": int(from_rid) if from_rid is not None else None,
                        "to_roster_id": int(to_rid) if to_rid is not None else None,
                        "transaction_id": tid,
                        "trade_path": trade_path(tid) if typ == "trade" and tid else None,
                        "waiver_budget": wb or None,
                    }
                    if typ == "trade" and tid and tid in trades_by_id:
                        ev["trade"] = _trade_summary(trades_by_id[tid], catalog, pid)
                    events_by_player[str(pid)].append(ev)
                for pid, from_rid in drops.items():
                    if is_empty_pid(pid):
                        continue
                    if typ == "trade" and str(pid) in {str(x) for x in adds}:
                        # trade transfer already emitted from the add side
                        continue
                    ev_kind = {
                        "waiver": "waiver_drop",
                        "free_agent": "dropped",
                        "trade": "traded",
                        "commissioner": "commissioner_drop",
                    }.get(typ, f"{typ}_drop")
                    ev = {
                        "kind": ev_kind,
                        "txn_type": typ,
                        "role": "drop",
                        "ts": ts,
                        "created_local": ms_to_local(ts),
                        "season": season,
                        "week": week,
                        "roster_id": int(from_rid) if from_rid is not None else None,
                        "from_roster_id": int(from_rid) if from_rid is not None else None,
                        "to_roster_id": None,
                        "transaction_id": tid,
                        "trade_path": trade_path(tid) if typ == "trade" and tid else None,
                        "waiver_budget": wb or None,
                    }
                    if typ == "trade" and tid and tid in trades_by_id:
                        ev["trade"] = _trade_summary(trades_by_id[tid], catalog, pid)
                    events_by_player[str(pid)].append(ev)
    return events_by_player


def _trade_summary(trade: dict, catalog, focus_pid) -> dict:
    others = []
    for a in trade.get("assets") or []:
        if a.get("kind") == "player" and str(a.get("player_id")) == str(focus_pid):
            continue
        item = dict(a)
        if a.get("kind") == "player" and a.get("player_id"):
            item["path"] = player_path(a["player_id"])
            if not item.get("player_name"):
                item["player_name"] = player_label(a["player_id"], catalog)["full_name"]
        others.append(item)
    return {
        "transaction_id": trade.get("transaction_id"),
        "season": trade.get("season"),
        "week": trade.get("week"),
        "path": trade_path(trade["transaction_id"]) if trade.get("transaction_id") else None,
        "parties": trade.get("parties") or [],
        "other_assets": others,
        "created_local": trade.get("created_local"),
    }


def draft_events(player_drafts):
    evs = []
    for d in player_drafts or []:
        # Use season start of draft if we don't have a timestamp on the pick
        evs.append({
            "kind": "drafted",
            "txn_type": "draft",
            "role": "add",
            "ts": 0,  # filled by caller if draft start known
            "created_local": d.get("start_local"),
            "season": str(d["season"]),
            "week": None,
            "roster_id": d.get("roster_id"),
            "from_roster_id": None,
            "to_roster_id": d.get("roster_id"),
            "pick_no": d.get("pick_no"),
            "round": d.get("round"),
            "draft_path": d.get("draft_path") or f"drafts/{d['season']}.html",
            "display_name": d.get("display_name"),
            "team_name": d.get("team_name"),
        })
    return evs


def event_sort_key(ev):
    ts = ev.get("ts") or 0
    # Drops and trade-outs first when timestamps tie, so a stint closes before the next opens.
    role_rank = 0 if ev.get("role") == "drop" else 1
    if ev.get("kind") == "drafted":
        return (int(ev.get("season") or 0), -1, ts, 0, ev.get("pick_no") or 0)
    return (int(ev.get("season") or 0), ev.get("week") if ev.get("week") is not None else 99, ts, role_rank, ev.get("transaction_id") or "")


def build_stints_and_timeline(events, appearances, current, names_by_season):
    evs = sorted(events, key=event_sort_key)
    stints = []
    open_stint = None
    timeline = []

    def close(stint, ev=None, how=None, unproven=False, note=None):
        stint["to_season"] = (ev or {}).get("season") or stint.get("last_appearance_season")
        stint["to_week"] = (ev or {}).get("week") if ev else stint.get("last_appearance_week")
        stint["to_local"] = (ev or {}).get("created_local")
        stint["how_departed"] = how
        stint["departed_unproven"] = unproven
        if note:
            stint.setdefault("notes", []).append(note)
        stints.append(stint)

    def open_new(ev, how, unproven=False, note=None):
        rid = ev.get("to_roster_id") or ev.get("roster_id")
        names = names_by_season.get(str(ev.get("season")), {})
        stint = {
            "roster_id": rid,
            **_name(names.get(rid), rid),
            "from_season": ev.get("season"),
            "from_week": ev.get("week"),
            "from_local": ev.get("created_local"),
            "to_season": None,
            "to_week": None,
            "to_local": None,
            "how_acquired": how,
            "how_departed": None,
            "acquired_unproven": unproven,
            "departed_unproven": False,
            "notes": [],
            "last_appearance_season": None,
            "last_appearance_week": None,
            "appearance_weeks": [],
        }
        if note:
            stint["notes"].append(note)
        return stint

    how_map_add = {
        "drafted": "Drafted",
        "waiver_add": "Waiver claim",
        "fa_add": "Free-agent add",
        "traded": "Trade",
        "commissioner_add": "Commissioner transaction",
    }
    how_map_drop = {
        "dropped": "Dropped (free agent)",
        "waiver_drop": "Dropped as part of a waiver claim",
        "traded": "Traded away",
        "commissioner_drop": "Commissioner transaction",
        "fa_drop": "Dropped (free agent)",
    }

    for ev in evs:
        kind = ev.get("kind")
        timeline.append(ev)
        if kind == "drafted" or ev.get("role") == "add" or kind == "traded" and ev.get("to_roster_id"):
            how = how_map_add.get(kind, kind.replace("_", " ").title())
            if kind == "drafted":
                how = f"Drafted (round {ev.get('round')}, pick {ev.get('pick_no')})"
            rid = ev.get("to_roster_id") or ev.get("roster_id")
            if open_stint and open_stint.get("roster_id") == rid:
                open_stint.setdefault("notes", []).append(
                    f"A later {kind} event for the same franchise was recorded in {ev.get('season')} week {ev.get('week')}."
                )
                continue
            if open_stint:
                close(
                    open_stint, ev,
                    how="Unproven departure (a later acquisition was recorded without a completed drop)",
                    unproven=True,
                )
            open_stint = open_new(ev, how, unproven=False)
        elif ev.get("role") == "drop":
            how = how_map_drop.get(kind, "Dropped")
            if open_stint and open_stint.get("roster_id") == ev.get("from_roster_id"):
                close(open_stint, ev, how=how, unproven=False)
                open_stint = None
            elif open_stint:
                close(
                    open_stint, ev,
                    how=f"Unproven departure (a drop was recorded for franchise {ev.get('from_roster_id')})",
                    unproven=True,
                )
                open_stint = None
            else:
                # Drop without a known open stint: record a short unproven stint
                ghost = open_new(
                    {**ev, "to_roster_id": ev.get("from_roster_id"), "week": None, "created_local": None},
                    "Unproven (no completed add or draft is on file before this drop)",
                    unproven=True,
                )
                close(ghost, ev, how=how, unproven=False)

    # Walk appearances to fill stint week ranges and detect roster mismatches
    apps = sorted(appearances, key=lambda a: (int(a["season"]), int(a["week"]), a["roster_id"]))
    # Assign appearances onto stints by time overlap when possible; otherwise flag
    for a in apps:
        # Find stint covering this week if any
        matched = None
        for s in stints + ([open_stint] if open_stint else []):
            if s.get("roster_id") != a["roster_id"]:
                continue
            # compare (season, week) with open-ended to
            if _after_start(a, s) and _before_end(a, s, open_stint is s or s in ([open_stint] if open_stint else [])):
                matched = s
                break
        if matched is None and open_stint and open_stint.get("roster_id") == a["roster_id"]:
            matched = open_stint
        if matched is not None:
            matched["appearance_weeks"].append({"season": a["season"], "week": a["week"]})
            matched["last_appearance_season"] = a["season"]
            matched["last_appearance_week"] = a["week"]
            tn = a.get("team_name") or a.get("display_name")
            if tn:
                matched.setdefault("team_names_seen", [])
                item = {"season": a["season"], "name": tn}
                if item not in matched["team_names_seen"]:
                    matched["team_names_seen"].append(item)
        else:
            # appearance with no covering stint
            a.setdefault("notes", [])
            a["unproven_stint"] = True

    if open_stint:
        if current and current.get("roster_id") == open_stint.get("roster_id"):
            open_stint["to_season"] = "2026"
            open_stint["to_week"] = None
            open_stint["how_departed"] = "Still on the current (2026) Sleeper roster file"
            open_stint["departed_unproven"] = False
            open_stint["is_current"] = True
            open_stint.setdefault("notes", []).append(
                "Offseason continuity between seasons is inferred from consecutive appearances and the absence of a completed drop; Sleeper files do not record an offseason roster snapshot for each week."
            )
            stints.append(open_stint)
        else:
            close(
                open_stint, None,
                how="Unproven (no completed drop is on file, and the player is not on the current 2026 roster file)",
                unproven=True,
                note="The stint end is the last listed appearance, which does not prove a drop date.",
            )
            stints[-1]["to_season"] = open_stint.get("last_appearance_season")
            stints[-1]["to_week"] = open_stint.get("last_appearance_week")

    # If currently rostered but no open stint matched, note unproven current ownership
    if current and not any(s.get("is_current") for s in stints):
        stints.append({
            "roster_id": current["roster_id"],
            **_name(None, current["roster_id"]),
            "from_season": None,
            "from_week": None,
            "how_acquired": "Unproven (on the 2026 roster file, but no covering draft or completed add was found)",
            "how_departed": "Still on the current (2026) Sleeper roster file",
            "acquired_unproven": True,
            "departed_unproven": False,
            "is_current": True,
            "notes": ["Current roster listing is a snapshot, not a weekly historical record."],
            "appearance_weeks": [],
        })

    return stints, evs


def _after_start(app, stint):
    if stint.get("from_season") is None:
        return True
    a = (int(app["season"]), int(app["week"]))
    sw = stint.get("from_week")
    b = (int(stint["from_season"]), int(sw) if sw is not None else 0)
    return a >= b


def _before_end(app, stint, is_open):
    if is_open or stint.get("is_current") or not stint.get("to_season") or stint.get("to_season") == "present":
        return True
    if stint.get("to_season") is None:
        return True
    a = (int(app["season"]), int(app["week"]))
    tw = stint.get("to_week")
    if tw is None:
        b = (int(stint["to_season"]), 99)
    else:
        b = (int(stint["to_season"]), int(tw))
    return a <= b


def season_franchise_points(appearances):
    rows = []
    by = defaultdict(lambda: {
        "season": None, "roster_id": None, "team_name": None, "display_name": None,
        "points": 0.0, "starter_points": 0.0, "games_listed": 0, "starts": 0,
        "regular_points": 0.0, "winners_bracket_points": 0.0,
        "consolation_points": 0.0, "unpaired_playoff_points": 0.0, "other_playoff_points": 0.0,
        "has_any_points": False,
    })
    for a in appearances:
        key = (str(a["season"]), a["roster_id"])
        rec = by[key]
        rec["season"] = str(a["season"])
        rec["roster_id"] = a["roster_id"]
        rec["team_name"] = a.get("team_name")
        rec["display_name"] = a.get("display_name")
        rec["games_listed"] += 1
        if a.get("started"):
            rec["starts"] += 1
        pts = a.get("points")
        if pts is not None:
            rec["has_any_points"] = True
            rec["points"] = rounded(rec["points"] + pts)
            if a.get("started"):
                rec["starter_points"] = rounded(rec["starter_points"] + pts)
            bucket = {
                "regular": "regular_points",
                "winners_bracket": "winners_bracket_points",
                "consolation": "consolation_points",
                "unpaired_playoff": "unpaired_playoff_points",
                "other_playoff": "other_playoff_points",
            }.get(a.get("kind"), "other_playoff_points")
            rec[bucket] = rounded(rec[bucket] + pts)
    for rec in by.values():
        rec["scoring_note"] = SCORING_NOTES.get(str(rec["season"]))
        rows.append(rec)
    rows.sort(key=lambda r: (r["season"], r["roster_id"]))
    return rows


def top_performances(appearances, n=5):
    scored = [a for a in appearances if a.get("points") is not None]
    scored.sort(key=lambda a: (-float(a["points"]), int(a["season"]), int(a["week"])))
    out = []
    for a in scored[:n]:
        out.append({
            "season": a["season"],
            "week": a["week"],
            "points": a["points"],
            "started": a.get("started"),
            "slot": a.get("slot"),
            "roster_id": a["roster_id"],
            "team_name": a.get("team_name"),
            "display_name": a.get("display_name"),
            "matchup_path": a.get("matchup_path"),
            "kind": a.get("kind"),
            "kind_label": KIND_LABELS.get(a.get("kind"), a.get("kind")),
            "is_championship": a.get("is_championship"),
            "unpaired": a.get("unpaired"),
        })
    return out


def splits(appearances):
    def acc():
        return {"points": 0.0, "starter_points": 0.0, "games_listed": 0, "starts": 0, "has_points": False}

    buckets = {k: acc() for k in KIND_LABELS}
    for a in appearances:
        kind = a.get("kind") if a.get("kind") in buckets else "other_playoff"
        rec = buckets[kind]
        rec["games_listed"] += 1
        if a.get("started"):
            rec["starts"] += 1
        if a.get("points") is not None:
            rec["has_points"] = True
            rec["points"] = rounded(rec["points"] + a["points"])
            if a.get("started"):
                rec["starter_points"] = rounded(rec["starter_points"] + a["points"])
    return [
        {"kind": k, "label": KIND_LABELS[k], **buckets[k]}
        for k in ("regular", "winners_bracket", "consolation", "unpaired_playoff", "other_playoff")
        if buckets[k]["games_listed"]
    ]


def current_roster_map():
    path = RAW / "2026" / "rosters.json"
    if not path.exists():
        return {}
    users = {}
    up = RAW / "2026" / "users.json"
    if up.exists():
        for u in load_json(up):
            users[u.get("user_id")] = u
    names = _standings_names("2026")
    found = {}
    for r in load_json(path):
        rid = r["roster_id"]
        info = _name(names.get(rid), rid)
        loc = "roster"
        pid_set = set(map(str, r.get("players") or []))
        taxi = set(map(str, r.get("taxi") or []))
        reserve = set(map(str, r.get("reserve") or []))
        starters = set(map(str, r.get("starters") or []))
        for pid in pid_set | taxi | reserve:
            found[str(pid)] = {
                **info,
                "on_taxi": pid in taxi,
                "on_reserve": pid in reserve,
                "on_current_starters": pid in starters,
                "snapshot": "2026 Sleeper roster file",
            }
    return found


def enrich_player(rec, extra_apps, events, current, maps, names_by_season, draft_starts):
    apps = list(rec.get("appearances") or [])
    seen = {(str(a["season"]), int(a["week"]), a["roster_id"], a.get("unpaired", False)) for a in apps}
    for a in extra_apps:
        key = (str(a["season"]), int(a["week"]), a["roster_id"], True)
        if key not in seen:
            apps.append(a)
            seen.add(key)
    playoff_start = 15
    for i, a in enumerate(apps):
        kind, is_ch = classify_appearance(
            a["season"], a["week"], a["roster_id"], a.get("opponent_roster_id"),
            a.get("unpaired") or a.get("opponent_roster_id") is None, maps, playoff_start,
        )
        # Championship only if this roster played the p=1 game that week
        week, sides, path = championship_sides(maps, a["season"])
        if week and int(a["week"]) == int(week) and int(a["roster_id"]) in sides:
            is_ch = True
            if not a.get("matchup_path") and path:
                a["matchup_path"] = path
        a["kind"] = kind
        a["kind_label"] = KIND_LABELS.get(kind, kind)
        a["is_championship"] = bool(is_ch)
    apps.sort(key=lambda a: (int(a["season"]), int(a["week"]), a["roster_id"]))

    # Draft timestamps
    evs = list(events)
    for ev in evs:
        if ev.get("kind") == "drafted":
            start = draft_starts.get(str(ev["season"])) or {}
            ev["ts"] = start.get("start_time") or 0
            ev["created_local"] = ev.get("created_local") or start.get("start_local")

    stints, timeline_evs = build_stints_and_timeline(evs, apps, current, names_by_season)

    # Championship appearances (title game only)
    champ_apps = []
    for a in apps:
        if a.get("is_championship"):
            champ_apps.append({
                "season": a["season"],
                "week": a["week"],
                "roster_id": a["roster_id"],
                "team_name": a.get("team_name"),
                "display_name": a.get("display_name"),
                "started": a.get("started"),
                "slot": a.get("slot"),
                "points": a.get("points"),
                "role": "Starter" if a.get("started") else "On the roster (bench / listed, not started)",
                "matchup_path": a.get("matchup_path"),
            })

    season_rows = season_franchise_points(apps)
    career_points = rounded(sum(r["points"] for r in season_rows)) if season_rows else 0.0
    career_starter = rounded(sum(r["starter_points"] for r in season_rows)) if season_rows else 0.0

    # Original draft = earliest
    drafts = sorted(rec.get("drafts") or [], key=lambda d: (int(d["season"]), d.get("pick_no") or 0))
    original = drafts[0] if drafts else None
    if original:
        start = draft_starts.get(str(original["season"])) or {}
        original = {**original, "start_local": original.get("start_local") or start.get("start_local")}

    rec["appearances"] = apps
    rec["current_franchise"] = current
    rec["original_draft"] = original
    rec["timeline"] = [_public_event(e, names_by_season) for e in timeline_evs]
    rec["ownership"] = [_public_stint(s) for s in stints]
    rec["points_by_season_franchise"] = season_rows
    rec["career_points_listed_weeks"] = career_points
    rec["career_starter_points"] = career_starter
    rec["top_performances"] = top_performances(apps)
    rec["splits"] = splits(apps)
    rec["championship_appearances"] = champ_apps
    rec["proven_appearance_count"] = len(apps)
    rec["proven_start_count"] = len([a for a in apps if a.get("started")])
    rec["proven_points_in_listed_weeks"] = career_points
    rec["proven_points_as_starter"] = career_starter
    rec["stats_are_partial"] = True
    rec["scoring_notes"] = SCORING_NOTES
    notes = list((rec.get("completeness") or {}).get("notes") or [])
    extra_notes = [
        "Career timeline and ownership rows are built only from completed Sleeper drafts and completed transactions (trades, waiver claims, free-agent adds and drops, commissioner moves). Failed waiver bids are not in the public archive.",
        "A listed matchup week proves only that the player was on that week’s Sleeper matchup roster. Weeks without a listing, including most of the offseason, are not proof of being unowned or owned.",
        "First-round bye weeks have official points but no paired opponent; those weeks are included in point totals and labeled unpaired. Week 18 unpaired points are excluded, consistent with official PF.",
        "Playoff splits count winners-bracket games only as playoffs. Losers-bracket games are labeled consolation. They are not league title games.",
        "The 2026 franchise is taken from the current Sleeper roster file, which is a snapshot, not a week-by-week history.",
        "NFL name, position and team are from the player catalog snapshot at build time, not a historical NFL record.",
        "Point totals add official players_points only for listed weeks 1–17. Scoring rules changed by season (see the season table). They are not a Sleeper-published career stat line.",
    ]
    # keep unique order
    seen_n = set()
    merged = []
    for n in extra_notes + notes:
        if n not in seen_n:
            merged.append(n)
            seen_n.add(n)
    rec["completeness"] = {"status": "incomplete", "notes": merged}
    return rec


def _public_event(ev, names_by_season):
    names = names_by_season.get(str(ev.get("season")), {})
    out = {k: ev.get(k) for k in (
        "kind", "txn_type", "role", "season", "week", "created_local",
        "roster_id", "from_roster_id", "to_roster_id", "transaction_id",
        "trade_path", "draft_path", "pick_no", "round", "waiver_budget", "trade",
    )}
    rid = ev.get("to_roster_id") or ev.get("roster_id")
    out["franchise"] = _name(names.get(rid), rid) if rid else None
    if ev.get("from_roster_id"):
        out["from_franchise"] = _name(names.get(ev["from_roster_id"]), ev["from_roster_id"])
    if ev.get("to_roster_id"):
        out["to_franchise"] = _name(names.get(ev["to_roster_id"]), ev["to_roster_id"])
    out["label"] = _event_label(out)
    return out


def _event_label(ev):
    kind = ev.get("kind")
    week = f" week {ev['week']}" if ev.get("week") is not None else ""
    when = f"{ev.get('season')}{week}"
    if ev.get("created_local"):
        when += f" ({ev['created_local']})"
    if kind == "drafted":
        fr = (ev.get("franchise") or {}).get("label") or f"franchise {ev.get('roster_id')}"
        return f"Drafted by {fr} in {ev.get('season')}, round {ev.get('round')}, pick {ev.get('pick_no')}."
    if kind == "traded":
        src = (ev.get("from_franchise") or {}).get("label") or "an unlisted franchise"
        dst = (ev.get("to_franchise") or {}).get("label") or "an unlisted franchise"
        return f"Traded from {src} to {dst} in {when}."
    if kind == "waiver_add":
        fr = (ev.get("to_franchise") or ev.get("franchise") or {}).get("label")
        return f"Added on waivers by {fr} in {when}."
    if kind == "fa_add":
        fr = (ev.get("to_franchise") or ev.get("franchise") or {}).get("label")
        return f"Added as a free agent by {fr} in {when}."
    if kind in ("dropped", "waiver_drop", "commissioner_drop"):
        fr = (ev.get("from_franchise") or ev.get("franchise") or {}).get("label")
        verb = "Dropped as part of a waiver claim" if kind == "waiver_drop" else (
            "Dropped in a commissioner transaction" if kind == "commissioner_drop" else "Dropped"
        )
        return f"{verb} by {fr} in {when}."
    if kind == "commissioner_add":
        fr = (ev.get("to_franchise") or ev.get("franchise") or {}).get("label")
        return f"Added in a commissioner transaction to {fr} in {when}."
    return f"{kind} in {when}."


def _public_stint(s):
    return {
        "roster_id": s.get("roster_id"),
        "display_name": s.get("display_name"),
        "team_name": s.get("team_name"),
        "label": s.get("label"),
        "from_season": s.get("from_season"),
        "from_week": s.get("from_week"),
        "from_local": s.get("from_local"),
        "to_season": s.get("to_season"),
        "to_week": s.get("to_week"),
        "to_local": s.get("to_local"),
        "how_acquired": s.get("how_acquired"),
        "how_departed": s.get("how_departed"),
        "acquired_unproven": s.get("acquired_unproven"),
        "departed_unproven": s.get("departed_unproven"),
        "is_current": s.get("is_current"),
        "notes": s.get("notes") or [],
        "team_names_seen": s.get("team_names_seen") or [],
        "unproven": bool(s.get("acquired_unproven") or s.get("departed_unproven")),
    }


def build_leaders(players):
    career = []
    by_season = defaultdict(list)
    for p in players:
        career.append({
            "player_id": p["player_id"],
            "full_name": p.get("full_name"),
            "position": p.get("position"),
            "path": p.get("path") or player_path(p["player_id"]),
            "career_points": p.get("career_points_listed_weeks") or 0,
            "career_starter_points": p.get("career_starter_points") or 0,
            "listed_weeks": p.get("proven_appearance_count") or 0,
            "starts": p.get("proven_start_count") or 0,
            "current_franchise": (p.get("current_franchise") or {}).get("label"),
        })
        seen_season = defaultdict(lambda: {"points": 0.0, "starter_points": 0.0})
        for row in p.get("points_by_season_franchise") or []:
            rec = seen_season[str(row["season"])]
            rec["points"] = rounded(rec["points"] + (row.get("points") or 0))
            rec["starter_points"] = rounded(rec["starter_points"] + (row.get("starter_points") or 0))
        for season, rec in seen_season.items():
            by_season[season].append({
                "player_id": p["player_id"],
                "full_name": p.get("full_name"),
                "position": p.get("position"),
                "path": p.get("path") or player_path(p["player_id"]),
                "season": season,
                "points": rec["points"],
                "starter_points": rec["starter_points"],
                "scoring_note": SCORING_NOTES.get(season),
            })
    career.sort(key=lambda r: (-r["career_points"], -r["career_starter_points"], r["full_name"] or ""))
    seasons = {}
    for season, rows in by_season.items():
        rows.sort(key=lambda r: (-r["points"], -r["starter_points"], r["full_name"] or ""))
        seasons[season] = rows
    return {
        "scope": (
            "Points are the sum of official Sleeper players_points in listed weeks 1–17, "
            "including unpaired first-round bye weeks, excluding week 18. Totals are incomplete "
            "when a player is missing from a week’s matchup file. Scoring rules changed by season."
        ),
        "scoring_notes": SCORING_NOTES,
        "career": career,
        "by_season": seasons,
    }


def enrich_all_players(catalog=None):
    names_by_season = {}
    draft_starts = {}
    for path in (PUB / "standings").glob("*.json"):
        names_by_season[path.stem] = {r["roster_id"]: r for r in load_json(path)}
    for path in (PUB / "drafts").glob("????.json"):
        d = load_json(path)
        draft_starts[str(d["season"])] = {"start_time": d.get("start_time"), "start_local": d.get("start_local")}
    trades = load_json(PUB / "trades" / "all.json") if (PUB / "trades" / "all.json").exists() else []
    trades_by_id = {t["transaction_id"]: t for t in trades if t.get("transaction_id")}
    maps = load_bracket_pair_maps()
    current_map = current_roster_map()
    if catalog is None:
        catalog = {}
    unpaired = collect_unpaired_appearances(catalog, names_by_season, maps)
    events = collect_transaction_events(catalog, names_by_season, trades_by_id)

    players_dir = PUB / "players"
    index = load_json(players_dir / "index.json") if (players_dir / "index.json").exists() else []
    enriched = []
    for row in index:
        pid = str(row["player_id"])
        src = players_dir / f"{pid}.json"
        if not src.exists():
            continue
        rec = load_json(src)
        # attach draft start to drafts for events
        evs = draft_events(rec.get("drafts")) + (events.get(pid) or [])
        rec = enrich_player(
            rec, unpaired.get(pid) or [], evs, current_map.get(pid),
            maps, names_by_season, draft_starts,
        )
        write_json(src, rec)
        enriched.append(rec)
        row["proven_appearance_count"] = rec["proven_appearance_count"]
        row["career_points"] = rec.get("career_points_listed_weeks")
        row["current_franchise"] = (rec.get("current_franchise") or {}).get("label")
    write_json(players_dir / "index.json", index)
    leaders = build_leaders(enriched)
    write_json(players_dir / "leaders.json", leaders)
    print(f"Enriched {len(enriched)} player profiles")
    return enriched, leaders


if __name__ == "__main__":
    from leofdata import load_json as _lj
    cat_path = Path(os.environ.get("SLEEPER_PLAYERS") or Path(__file__).resolve().parents[1] / ".cache" / "players-nfl.json")
    catalog = _lj(cat_path) if cat_path.exists() else {}
    enrich_all_players(catalog)
