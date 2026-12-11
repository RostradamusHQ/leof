"""Build a playoff tree from each season's Sleeper winners_bracket and settings.

Pairings, byes and later-round feeders come from the bracket's r/m/t1/t2 and
t1_from/t2_from fields — not from a hard-coded 6-team template.
"""
from __future__ import annotations

from collections import defaultdict

from leofdata import display_text, matchup_path, rounded

TITLE_PLACES = {None, 1}
PLACE_LABELS = {
    1: "Championship",
    3: "Third-place game",
    5: "Fifth-place game",
}


def league_playoff_settings(league: dict) -> dict:
    s = league.get("settings") or {}
    return {
        "playoff_teams": s.get("playoff_teams"),
        "playoff_week_start": s.get("playoff_week_start") or 15,
        "playoff_type": s.get("playoff_type"),
        "playoff_round_type": s.get("playoff_round_type"),
        "playoff_seed_type": s.get("playoff_seed_type"),
        "last_scored_leg": s.get("last_scored_leg"),
    }


def seed_lookup(standings: list[dict], playoff_teams: int | None) -> dict[int, int]:
    n = int(playoff_teams or 6)
    return {r["roster_id"]: r["rank"] for r in standings if r.get("rank") and r["rank"] <= n}


def is_title_path(game: dict) -> bool:
    return game.get("p") in TITLE_PLACES


def from_ref(game: dict, side: str) -> dict | None:
    ref = game.get(f"{side}_from")
    return ref if isinstance(ref, dict) and ref else None


def earlier_title_ids(games: list[dict], r: int) -> set[int]:
    ids: set[int] = set()
    for g in games:
        if not is_title_path(g):
            continue
        if (g.get("r") or 0) >= r:
            continue
        for k in ("t1", "t2", "w", "l"):
            if g.get(k):
                ids.add(int(g[k]))
    return ids


def first_title_round(games: list[dict]) -> int:
    rounds = [g.get("r") or 0 for g in games if is_title_path(g) and g.get("r")]
    return min(rounds) if rounds else 1


def side_is_bye(game: dict, side: str, earlier_ids: set[int], first_round: int | None = None) -> bool:
    """A bye is a team that first appears after the opening title-path round with no from-pointer."""
    rid = game.get(side)
    if not rid or from_ref(game, side):
        return False
    if first_round is not None and (game.get("r") or 0) <= first_round:
        return False
    return int(rid) not in earlier_ids


def expected_week(settings: dict, round_no: int, played_week: int | None = None) -> int | None:
    if played_week:
        return int(played_week)
    start = settings.get("playoff_week_start") or 15
    # Observed for every LOEF Sleeper season: playoff_round_type 0, one week per round.
    if settings.get("playoff_round_type") in (0, None) and round_no:
        return int(start) + int(round_no) - 1
    return None


def scored_playoff_pairs(bundle: dict, settings: dict) -> dict:
    """Map frozenset({t1,t2}) to a scored playoff pair. Unscored placeholders are ignored."""
    last = settings.get("last_scored_leg") or 0
    start = int(settings.get("playoff_week_start") or 15)
    out = {}
    for week in range(start, 18):
        if week > int(last or 0):
            continue
        mus = bundle["matchups"].get(week) or []
        by = defaultdict(list)
        for m in mus:
            mid = m.get("matchup_id")
            if mid is None:
                continue
            by[mid].append(m)
        for mid, group in by.items():
            if len(group) != 2:
                continue
            a, b = group
            pa, pb = a.get("points") or 0, b.get("points") or 0
            if not pa and not pb:
                continue
            key = frozenset((a["roster_id"], b["roster_id"]))
            winner = a["roster_id"] if pa > pb else (b["roster_id"] if pb > pa else None)
            loser = None
            if winner == a["roster_id"]:
                loser = b["roster_id"]
            elif winner == b["roster_id"]:
                loser = a["roster_id"]
            out[key] = {
                "week": week,
                "matchup_id": mid,
                "points": {
                    a["roster_id"]: rounded(pa),
                    b["roster_id"]: rounded(pb),
                },
                "winner": winner,
                "loser": loser,
                "margin": rounded(abs(pa - pb)),
            }
    return out


def team_label(side: dict | None) -> str:
    if not side:
        return "TBD"
    if side.get("is_tbd"):
        return side.get("from_label") or "TBD"
    name = display_text(side.get("team_name")) or display_text(side.get("display_name")) or (
        f"Roster {side.get('roster_id')}" if side.get("roster_id") else "TBD"
    )
    if side.get("seed"):
        return f"No. {side['seed']} {name}"
    return name


def make_side(
    rid,
    standings_by,
    seeds,
    points=None,
    winner=None,
    loser=None,
    is_bye=False,
    is_tbd=False,
    from_label=None,
):
    if is_tbd or rid is None:
        return {
            "roster_id": None,
            "seed": None,
            "display_name": None,
            "team_name": None,
            "points": None,
            "is_winner": False,
            "is_loser": False,
            "is_bye": False,
            "is_tbd": True,
            "from_label": from_label,
        }
    row = standings_by.get(int(rid), {})
    pts = None if not points else points.get(int(rid))
    return {
        "roster_id": int(rid),
        "seed": seeds.get(int(rid)),
        "display_name": row.get("display_name"),
        "team_name": row.get("team_name"),
        "points": pts,
        "is_winner": winner is not None and int(rid) == int(winner),
        "is_loser": loser is not None and int(rid) == int(loser),
        "is_bye": is_bye,
        "is_tbd": False,
        "from_label": from_label,
    }


def feeder_label(ref: dict | None, by_m: dict, labels: dict) -> str:
    if not ref:
        return "TBD"
    if "w" in ref:
        src = by_m.get(ref["w"]) or {}
        lab = labels.get(src.get("r")) or PLACE_LABELS.get(src.get("p")) or f"match {ref['w']}"
        return f"Winner of {lab.lower()}"
    if "l" in ref:
        src = by_m.get(ref["l"]) or {}
        lab = labels.get(src.get("r")) or PLACE_LABELS.get(src.get("p")) or f"match {ref['l']}"
        return f"Loser of {lab.lower()}"
    return "TBD"


def column_labels(title_rounds: list[int]) -> dict[int, str]:
    """Name columns from the observed title-path rounds, not a fixed template."""
    rounds = sorted(set(title_rounds))
    if not rounds:
        return {}
    champ_r = rounds[-1]
    labels = {champ_r: "Finals"}
    prior = [r for r in rounds if r != champ_r]
    if len(prior) == 1:
        labels[prior[0]] = "Semifinals"
    elif len(prior) == 2:
        labels[prior[0]] = "Quarterfinals"
        labels[prior[1]] = "Semifinals"
    elif len(prior) >= 3:
        labels[prior[0]] = "Round of 16"
        labels[prior[1]] = "Quarterfinals"
        labels[prior[2]] = "Semifinals"
        for r in prior[3:]:
            labels[r] = f"Round {r}"
    return labels


def detect_layout(title_games: list[dict], settings: dict) -> str:
    by_r: dict[int, list] = {}
    for g in title_games:
        by_r.setdefault(g.get("r"), []).append(g)
    r1, r2 = by_r.get(1) or [], by_r.get(2) or []
    earlier = earlier_title_ids(title_games, 2)
    first_r = first_title_round(title_games)
    bye_sides = 0
    for g in r2:
        if side_is_bye(g, "t1", earlier, first_r):
            bye_sides += 1
        if side_is_bye(g, "t2", earlier, first_r):
            bye_sides += 1
    if (
        int(settings.get("playoff_teams") or 0) == 6
        and len(r1) == 2
        and len(r2) == 2
        and bye_sides == 2
        and any(g.get("p") == 1 for g in title_games)
    ):
        return "six_team_byes"
    return "generic"


def enrich_game(
    raw: dict,
    season,
    standings_by: dict,
    seeds: dict,
    pairs: dict,
    settings: dict,
    by_m: dict,
    title_games: list[dict],
    labels: dict,
    provisional: bool,
) -> dict:
    earlier = earlier_title_ids(title_games, raw.get("r") or 0)
    first_r = first_title_round(title_games)
    t1, t2 = raw.get("t1"), raw.get("t2")
    rec = pairs.get(frozenset((int(t1), int(t2)))) if t1 and t2 else None
    played = bool(rec)
    points = rec["points"] if rec else None
    if played:
        winner, loser = rec["winner"], rec["loser"]
    elif provisional:
        winner = loser = None
    else:
        winner, loser = raw.get("w"), raw.get("l")

    bye1 = side_is_bye(raw, "t1", earlier, first_r)
    bye2 = side_is_bye(raw, "t2", earlier, first_r)
    if raw.get("p") in PLACE_LABELS:
        label = PLACE_LABELS[raw["p"]]
    else:
        label = labels.get(raw.get("r")) or f"Round {raw.get('r')}"
    week = expected_week(settings, raw.get("r") or 0, rec["week"] if rec else None)

    t1_from, t2_from = from_ref(raw, "t1"), from_ref(raw, "t2")
    s1 = make_side(
        t1, standings_by, seeds, points, winner, loser, is_bye=bye1,
        is_tbd=t1 is None, from_label=feeder_label(t1_from, by_m, labels) if t1 is None else None,
    )
    s2 = make_side(
        t2, standings_by, seeds, points, winner, loser, is_bye=bye2,
        is_tbd=t2 is None, from_label=feeder_label(t2_from, by_m, labels) if t2 is None else None,
    )

    def sort_key(side, original_index):
        if side.get("is_bye"):
            return (0, side.get("seed") or 99, original_index)
        if side.get("is_tbd"):
            return (2, 99, original_index)
        return (1, side.get("seed") or 99, original_index)

    if sort_key(s1, 0) <= sort_key(s2, 1):
        top, bottom = s1, s2
    else:
        top, bottom = s2, s1

    path = None
    if played and t1 and t2 and week:
        path = matchup_path(season, week, t1, t2)

    margin = rec["margin"] if rec else None
    caption = None
    if played and (s1.get("is_winner") or s2.get("is_winner")):
        wside = s1 if s1.get("is_winner") else s2
        lside = s2 if s1.get("is_winner") else s1
        cap = (
            f"{team_label(wside)} defeated {team_label(lside)} "
            f"{wside['points']:.2f}–{lside['points']:.2f} in the {label.lower()}"
        )
        if week:
            cap += f" (week {week})"
        if margin is not None:
            cap += f", by {margin:.2f} points"
        caption = cap + "."
    elif not played:
        if s1.get("is_bye") or s2.get("is_bye"):
            bye = s1 if s1.get("is_bye") else s2
            other = s2 if s1.get("is_bye") else s1
            caption = (
                f"{team_label(bye)} received a first-round bye and awaits "
                f"{team_label(other)} in the {label.lower()}."
            )
        else:
            caption = f"{label}: {team_label(s1)} vs {team_label(s2)} (not yet played)."

    return {
        "m": raw.get("m"),
        "r": raw.get("r"),
        "p": raw.get("p"),
        "label": label,
        "week": week,
        "played": played,
        "matchup_id": rec["matchup_id"] if rec else None,
        "matchup_path": path,
        "top": top,
        "bottom": bottom,
        "t1": s1,
        "t2": s2,
        "winner_roster_id": int(winner) if winner is not None else None,
        "loser_roster_id": int(loser) if loser is not None else None,
        "margin": margin,
        "caption": caption,
        "t1_from": t1_from,
        "t2_from": t2_from,
        "is_championship": raw.get("p") == 1,
        "is_third_place": raw.get("p") == 3,
        "preview_starters": None,
    }


def _game_by_m(games, m):
    for g in games:
        if g.get("m") == m:
            return g
    return None


def order_six_team_byes(quarterfinals, semifinals):
    """Order SF by bye seed (1 on top); QF follows the tX_from pointer into that SF."""
    def bye_seed(g):
        for side in (g["top"], g["bottom"], g["t1"], g["t2"]):
            if side and side.get("is_bye"):
                return side.get("seed") or 99
        return 99

    semis = sorted(semifinals, key=bye_seed)
    qf = []
    for sf in semis:
        feeder_m = None
        for ref in (sf.get("t1_from"), sf.get("t2_from")):
            if ref and "w" in ref:
                feeder_m = ref["w"]
                break
        found = _game_by_m(quarterfinals, feeder_m) if feeder_m is not None else None
        if found and found not in qf:
            qf.append(found)
    for g in quarterfinals:
        if g not in qf:
            qf.append(g)
    return qf, semis


def build_playoff_tree(bundle, standings, winners_bracket) -> dict:
    league = bundle["league"]
    settings = league_playoff_settings(league)
    provisional = league.get("status") != "complete"
    standings_by = {r["roster_id"]: r for r in standings}
    seeds = seed_lookup(standings, settings.get("playoff_teams"))
    pairs = scored_playoff_pairs(bundle, settings)
    raw_games = list(winners_bracket or [])
    by_m = {g["m"]: g for g in raw_games if g.get("m") is not None}
    title_games = [g for g in raw_games if is_title_path(g)]
    labels = column_labels([g.get("r") for g in title_games if g.get("r")])
    layout = detect_layout(title_games, settings)

    enriched = [
        enrich_game(
            g, bundle["season"], standings_by, seeds, pairs, settings,
            by_m, title_games, labels, provisional,
        )
        for g in raw_games
    ]
    enr_by_m = {g["m"]: g for g in enriched if g.get("m") is not None}

    championship = next((g for g in enriched if g.get("is_championship")), None)
    third_place = next((g for g in enriched if g.get("is_third_place")), None)
    qf = [g for g in enriched if is_title_path(g) and g.get("r") == 1]
    sf = [g for g in enriched if is_title_path(g) and g.get("r") == 2 and not g.get("is_championship")]
    if layout == "six_team_byes":
        qf, sf = order_six_team_byes(qf, sf)

    # Seed list and bye notes from standings rank (seed_type 0 observed) plus bracket byes.
    seed_rows = []
    earlier_r2 = earlier_title_ids(title_games, 2)
    bye_ids = set()
    for g in raw_games:
        if not is_title_path(g) or g.get("r") != 2:
            continue
        for side in ("t1", "t2"):
            if side_is_bye(g, side, earlier_r2, first_title_round(title_games)):
                bye_ids.add(int(g[side]))
    for r in standings:
        if r["rank"] <= int(settings.get("playoff_teams") or 6):
            seed_rows.append({
                "seed": r["rank"],
                "roster_id": r["roster_id"],
                "display_name": r["display_name"],
                "team_name": r["team_name"],
                "record": f"{r['wins']}-{r['losses']}-{r['ties']}",
                "fpts": r["fpts"],
                "bye": r["roster_id"] in bye_ids,
            })

    captions = []
    for s in seed_rows:
        if s["bye"]:
            captions.append(
                f"No. {s['seed']} {display_text(s['team_name']) or s['display_name']} received a first-round bye."
            )
    for group in (qf, sf, [third_place] if third_place else [], [championship] if championship else []):
        for g in group:
            if g and g.get("caption") and not (g.get("top", {}).get("is_bye") or g.get("bottom", {}).get("is_bye")):
                # bye-awaiting captions are redundant with the seed bye line for unplayed semis
                captions.append(g["caption"])
            elif g and g.get("caption") and g.get("played"):
                captions.append(g["caption"])

    champ_side = None
    if championship and championship.get("winner_roster_id"):
        w = championship["winner_roster_id"]
        champ_side = championship["top"] if championship["top"].get("roster_id") == w else championship["bottom"]

    # Enrich raw winners_bracket copies with scores for the public dataset.
    scored_bracket = []
    for raw in raw_games:
        item = dict(raw)
        e = enr_by_m.get(raw.get("m"))
        if e:
            item["week"] = e.get("week")
            item["played"] = e.get("played")
            item["matchup_id"] = e.get("matchup_id")
            item["matchup_path"] = e.get("matchup_path")
            item["margin"] = e.get("margin")
            item["t1_points"] = (e["t1"] or {}).get("points")
            item["t2_points"] = (e["t2"] or {}).get("points")
            item["t1_seed"] = (e["t1"] or {}).get("seed")
            item["t2_seed"] = (e["t2"] or {}).get("seed")
            item["t1_is_bye"] = (e["t1"] or {}).get("is_bye")
            item["t2_is_bye"] = (e["t2"] or {}).get("is_bye")
        scored_bracket.append(item)

    derivation = {
        "source": "Sleeper winners_bracket plus league settings and scored week 15–17 pairings.",
        "playoff_teams": settings.get("playoff_teams"),
        "playoff_week_start": settings.get("playoff_week_start"),
        "playoff_type": settings.get("playoff_type"),
        "playoff_round_type": settings.get("playoff_round_type"),
        "playoff_seed_type": settings.get("playoff_seed_type"),
        "layout": layout,
        "seeds": (
            "Seeds are regular-season standing ranks 1 through playoff_teams "
            "(sort: wins, ties, official PF). playoff_seed_type is 0 in every "
            "Sleeper season on file; no other seed key is present."
        ),
        "byes": (
            "A side is a bye when it has no t1_from/t2_from and that roster "
            "does not appear in an earlier title-path winners_bracket game."
        ),
        "feeders": (
            "Semifinal and final pairings follow t1_from/t2_from (w = winner of "
            "match m, l = loser of match m). They are not assumed from seed "
            "numbers, so a reseed would be reflected automatically."
        ),
        "scores": (
            "Scores attach only when a scored paired matchup in a playoff week "
            "contains both rosters, and only for weeks at or before last_scored_leg. "
            "Unscored 0–0 placeholders are ignored."
        ),
        "provisional": provisional,
    }

    columns = []
    if qf:
        r = qf[0].get("r")
        columns.append({
            "key": "quarterfinals",
            "label": labels.get(r, "Quarterfinals"),
            "week": qf[0].get("week"),
            "games": qf,
        })
    if sf:
        r = sf[0].get("r")
        columns.append({
            "key": "semifinals",
            "label": labels.get(r, "Semifinals"),
            "week": sf[0].get("week"),
            "games": sf,
        })

    return {
        "season": bundle["season"],
        "provisional": provisional,
        "layout": layout,
        "settings": settings,
        "derivation": derivation,
        "seeds": seed_rows,
        "columns": columns,
        "championship": championship,
        "third_place": third_place,
        "champion": champ_side,
        "captions": captions,
        "scored_winners_bracket": scored_bracket,
    }
