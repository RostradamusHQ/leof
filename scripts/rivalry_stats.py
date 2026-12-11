"""Rivalry summary statistics from official scored paired games (regular season + playoffs).

All figures are calculated by LOEF from official Sleeper matchup points. Definitions:
  win %            = (wins + 0.5 * ties) / games, per side, for all meetings and for the regular season
  longest streak   = most consecutive wins by that side in chronological order (a tie ends a streak)
  current streak   = consecutive wins by the same side ending with the most recent meeting
  average margin   = mean of (own points - opponent points) over the games that side WON
Notable meetings: closest (smallest margin), biggest win (largest margin), highest combined score,
and all playoff meetings.
"""
from __future__ import annotations


def _chrono(gs):
    return sorted(gs, key=lambda g: (int(g["season"]), int(g["week"])))


def _side(g, rid, other):
    mine = g["points_a"] if g["roster_a"] == rid else g["points_b"]
    theirs = g["points_b"] if g["roster_a"] == rid else g["points_a"]
    if g.get("winner") is None:
        res = "T"
    else:
        res = "W" if g["winner"] == rid else "L"
    return res, mine, theirs


def _side_stats(games, rid, other):
    games = _chrono(games)
    res = [_side(g, rid, other) for g in games]
    w = sum(1 for r in res if r[0] == "W"); l = sum(1 for r in res if r[0] == "L"); t = sum(1 for r in res if r[0] == "T")
    n = len(res)
    longest = run = 0
    for r in res:
        run = run + 1 if r[0] == "W" else 0
        longest = max(longest, run)
    current = 0
    for r in reversed(res):
        if r[0] == "W":
            current += 1
        else:
            break
    margins = [r[1] - r[2] for r in res if r[0] == "W"]
    return {
        "wins": w, "losses": l, "ties": t, "games": n,
        "win_pct": round((w + 0.5 * t) / n, 3) if n else None,
        "longest_streak": longest,
        "current_streak": current,
        "avg_margin": round(sum(margins) / len(margins), 2) if margins else None,
        "win_count_for_margin": len(margins),
    }


def _margin(g):
    return round(abs(g["points_a"] - g["points_b"]), 2)


def compute_rivalry_stats(meetings, row):
    a, b = row["roster_a"], row["roster_b"]
    reg = [g for g in meetings if g.get("kind") == "regular"]
    playoff = [g for g in meetings if g.get("kind") == "playoff"]
    notable = []
    if meetings:
        close = min(_chrono(meetings), key=_margin)
        big = max(_chrono(meetings), key=_margin)
        comb = max(_chrono(meetings), key=lambda g: g["points_a"] + g["points_b"])
        notable.append(("Closest meeting", close, f"margin {_margin(close):.2f}"))
        notable.append(("Biggest win", big, f"margin {_margin(big):.2f}"))
        notable.append(("Highest combined score", comb, f"combined {comb['points_a'] + comb['points_b']:.2f}"))
    return {
        "all": {a: _side_stats(meetings, a, b), b: _side_stats(meetings, b, a)},
        "regular": {a: _side_stats(reg, a, b), b: _side_stats(reg, b, a)},
        "playoff": {a: _side_stats(playoff, a, b), b: _side_stats(playoff, b, a)},
        "n_all": len(meetings), "n_regular": len(reg), "n_playoff": len(playoff),
        "notable": notable,
        "playoff_games": _chrono(playoff),
    }
