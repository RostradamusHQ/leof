#!/usr/bin/env python3
"""Verified weekly storylines for an in-progress season.

Everything is computed from official scored paired games (data/public/matchups) and the
season's playoff settings. Nothing is narrated beyond the numbers. Placeholder weeks
(unscored, 0-0) are never used.

Playoff implications are deliberately conservative. Sleeper's API does not publish the
seeding tiebreaker, so a team is called clinched / eliminated only when that is true
whatever the tiebreaker is, using wins alone:

  remaining(T)  = regular-season weeks after the current week in which T has a scheduled opponent
  min_wins(T)   = wins now;   max_wins(T) = wins now + remaining(T)
  T is CLINCHED   if at most (N-1) other teams could still finish with >= min_wins(T) wins
  T is ELIMINATED if at least N other teams already have more wins than max_wins(T)
                  (N = playoff_teams)

These tests ignore who plays whom among rivals, so some real clinches/eliminations are not
reported yet; none reported is ever wrong. Ties would not be counted as wins (none exist).
"""
from __future__ import annotations

import json
from pathlib import Path

REG_WEEKS = 14


def _load(p):
    return json.loads(Path(p).read_text())


def _status(wins, remaining, n_playoff):
    """wins/remaining: dict roster -> int. Returns dict roster -> 'clinched'|'eliminated'|None."""
    out = {}
    for t in wins:
        mn, mx = wins[t], wins[t] + remaining[t]
        others = [o for o in wins if o != t]
        could_reach = sum(1 for o in others if wins[o] + remaining[o] >= mn)
        already_ahead = sum(1 for o in others if wins[o] > mx)
        if could_reach <= n_playoff - 1:
            out[t] = "clinched"
        elif already_ahead >= n_playoff:
            out[t] = "eliminated"
        else:
            out[t] = None
    return out


def _cutline(wins, n_playoff):
    """'in' / 'out' / None (None = tied at the cutline, order unknowable without the tiebreaker)."""
    out = {}
    for t in wins:
        ge = sum(1 for o in wins if o != t and wins[o] >= wins[t])
        gt = sum(1 for o in wins if o != t and wins[o] > wins[t])
        out[t] = "in" if ge <= n_playoff - 1 else ("out" if gt >= n_playoff else None)
    return out


def build_storylines(season: str, pub: Path, raw: Path, last_week: int, n_playoff: int, names: dict, watch: bool = True):
    games_by_week = {}
    for w in range(1, last_week + 1):
        p = pub / "matchups" / season / f"week-{w:02d}.json"
        if p.exists():
            games_by_week[w] = [g for g in _load(p)["games"] if g.get("scored") and g.get("kind") == "regular"]
    # schedule (who has a game in each regular-season week), from the raw matchup files
    sched = {}
    for w in range(1, REG_WEEKS + 1):
        rp = raw / season / "matchups" / f"week-{w:02d}.json"
        if rp.exists():
            sched[w] = {r["roster_id"] for r in _load(rp) if r.get("matchup_id")}
    rosters = sorted({g[k] for gs in games_by_week.values() for g in gs for k in ("roster_a", "roster_b")})

    wins_after = {0: {r: 0 for r in rosters}}
    ties_seen = 0
    for w in sorted(games_by_week):
        cur = dict(wins_after[w - 1])
        for g in games_by_week[w]:
            if g["winner"]:
                cur[g["winner"]] += 1
            else:
                ties_seen += 1
        wins_after[w] = cur

    def remaining(after_week):
        return {r: sum(1 for w in range(after_week + 1, REG_WEEKS + 1) if r in sched.get(w, set())) for r in rosters}

    schedule_known = all(w in sched for w in range(last_week + 1, REG_WEEKS + 1))
    weeks = []
    for w in sorted(games_by_week):
        gs = games_by_week[w]
        if not gs:
            continue
        cands = [(g["points_a"], g["team_a"], g, g["roster_a"], g["team_b"]) for g in gs] + [(g["points_b"], g["team_b"], g, g["roster_b"], g["team_a"]) for g in gs]
        hi_team = max(cands, key=lambda x: x[0])
        close = min(gs, key=lambda g: g["margin"])
        big = max(gs, key=lambda g: g["margin"])
        # Player of the Week: the highest-scoring STARTED player (official lineup slot, official
        # starters_points) among all games that week. Ties are all kept (first listed is displayed).
        starters = []
        for g in gs:
            for side, rid, lineup in (("a", g["roster_a"], g.get("lineup_a")), ("b", g["roster_b"], g.get("lineup_b"))):
                for p in lineup or []:
                    if p.get("player_id") and not p.get("empty") and p.get("points") is not None:
                        starters.append((p["points"], p, g, rid, g["team_" + side]))
        best_player = None
        tied = []
        if starters:
            mx = max(s[0] for s in starters)
            tied = [s for s in starters if s[0] == mx]
            best_player = tied[0]
        def side_name(g, pts):
            return (g["team_a"], g["points_a"], g["team_b"], g["points_b"]) if g["winner"] == g["roster_a"] else (g["team_b"], g["points_b"], g["team_a"], g["points_a"])
        wn, wp_, ln, lp_ = side_name(big, None)
        cn, cp_, cln, clp_ = side_name(close, None)
        item = {
            "week": w,
            "highest_score": {"team": hi_team[1], "points": hi_team[0], "path": hi_team[2]["path"], "roster_id": hi_team[3], "opponent": hi_team[4]},
            "closest": {"winner": cn, "winner_pts": cp_, "loser": cln, "loser_pts": clp_, "margin": close["margin"], "path": close["path"], "winner_id": close["winner"], "loser_id": (close["roster_a"] + close["roster_b"] - close["winner"])},
            "biggest": {"winner": wn, "winner_pts": wp_, "loser": ln, "loser_pts": lp_, "margin": big["margin"], "path": big["path"], "winner_id": big["winner"], "loser_id": (big["roster_a"] + big["roster_b"] - big["winner"])},
            "top_player": ({"name": best_player[1]["player_name"], "player_id": best_player[1]["player_id"], "position": best_player[1].get("position"),
                            "slot": best_player[1].get("slot"), "points": best_player[0], "player_path": best_player[1].get("path"),
                            "path": best_player[2]["path"], "roster_id": best_player[3], "team": best_player[4],
                            "tied": len(tied)} if best_player else None),
            "implications": [],
        }
        if watch and (schedule_known or w == last_week):
            rem_now, rem_prev = remaining(w), remaining(w - 1)
            st_now = _status(wins_after[w], rem_now, n_playoff)
            st_prev = _status(wins_after[w - 1], rem_prev, n_playoff) if w > 1 else {r: None for r in rosters}
            item["watch"] = {
                "clinched": [{"roster_id": r, "team": names[r], "wins": wins_after[w][r]} for r in rosters if st_now[r] == "clinched"],
                "eliminated": [{"roster_id": r, "team": names[r], "wins": wins_after[w][r], "max_wins": wins_after[w][r] + rem_now[r]} for r in rosters if st_now[r] == "eliminated"],
            }
            for r in rosters:
                if st_now[r] == "clinched" and st_prev[r] != "clinched":
                    item["implications"].append({"kind": "clinched", "text": f"{names[r]} clinched a playoff spot: at most {n_playoff - 1} other teams can still finish with as many wins ({wins_after[w][r]}).", "roster_id": r})
                if st_now[r] == "eliminated" and st_prev[r] != "eliminated":
                    item["implications"].append({"kind": "eliminated", "text": f"{names[r]} is eliminated from the top {n_playoff}: {n_playoff} teams already have more wins than its maximum possible {wins_after[w][r] + rem_now[r]}.", "roster_id": r})
            cl_now, cl_prev = _cutline(wins_after[w], n_playoff), _cutline(wins_after[w - 1], n_playoff) if w > 1 else {}
            for r in rosters:
                if cl_prev.get(r) == "out" and cl_now[r] == "in":
                    item["implications"].append({"kind": "entered", "text": f"{names[r]} moved inside the top {n_playoff} by record ({wins_after[w][r]} wins).", "roster_id": r})
                if cl_prev.get(r) == "in" and cl_now[r] == "out":
                    item["implications"].append({"kind": "dropped", "text": f"{names[r]} fell outside the top {n_playoff} by record ({wins_after[w][r]} wins).", "roster_id": r})
        weeks.append(item)
    return {
        "season": season,
        "through_week": last_week,
        "weeks": weeks,
        "ties_seen": ties_seen,
        "schedule_known": schedule_known,
        "method": ("Calculated by LOEF from official scored regular-season results. Playoff language is limited to cases that hold under any "
                   "tiebreaker, because Sleeper does not publish its seeding tiebreaker."),
    }
