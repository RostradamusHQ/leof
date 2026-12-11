#!/usr/bin/env python3
"""Consistency and privacy checks for the public LOEF archive."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from leofdata import KNOWN_PF_DIFFERENCES, SENSITIVE_FIELD_NAMES, fpts_from_settings, load_json, regular_season_weeks, rounded  # noqa: E402

PUB = ROOT / "data" / "public"
RAW = ROOT / "data" / "raw"
errors: list[str] = []
warnings: list[str] = []


def fail(msg: str):
    errors.append(msg)


def warn(msg: str):
    warnings.append(msg)


def walk_keys(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            yield p, v
            yield from walk_keys(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:200]):
            yield from walk_keys(v, prefix)


def check_privacy():
    for path in list(RAW.rglob("*.json")) + list(PUB.rglob("*.json")) + list((ROOT / "data" / "branding").rglob("*.json")):
        data = json.loads(path.read_text())
        for key, val in walk_keys(data):
            leaf = key.split(".")[-1]
            if leaf in SENSITIVE_FIELD_NAMES or leaf.startswith("allow_pn") or leaf.startswith("restrict_pn") or "allow_sms" in leaf:
                fail(f"Sensitive field {key!r} in {path.relative_to(ROOT)}")
            if leaf.lower() in {"email", "phone"} and val:
                fail(f"Possible contact field {key}={val!r} in {path.relative_to(ROOT)}")


def check_champions():
    champs = load_json(PUB / "champions.json")
    for c in champs:
        if c["status"] != "complete":
            continue
        if not c.get("champion_roster_id"):
            fail(f"{c['season']}: completed season missing champion")
            continue
        meta = c.get("metadata_latest_league_winner_roster_id")
        if meta is not None and int(meta) != int(c["champion_roster_id"]):
            fail(f"{c['season']}: bracket champion {c['champion_roster_id']} != metadata winner {meta}")


def check_pf():
    for season_dir in sorted(RAW.iterdir()):
        if not season_dir.is_dir():
            continue
        season = season_dir.name
        rosters = load_json(season_dir / "rosters.json")
        league = load_json(season_dir / "league.json")
        last = (league.get("settings") or {}).get("last_scored_leg") or 0
        # rc5 (SEN-LOEF-001): the regular-season length comes from the league settings, not a constant.
        reg = regular_season_weeks(league)
        if reg is None:
            fail(f"{season}: league settings have no usable playoff_week_start; cannot check official PF")
            continue
        complete = league.get("status") == "complete"
        end = reg if complete else min(int(last or 0), reg)
        sums = {r["roster_id"]: 0.0 for r in rosters}
        for week in range(1, end + 1):
            f = season_dir / "matchups" / f"week-{week:02d}.json"
            if not f.exists():
                continue
            for m in load_json(f):
                sums[m["roster_id"]] = sums.get(m["roster_id"], 0) + (m.get("points") or 0)
        for r in rosters:
            official = rounded(fpts_from_settings(r.get("settings") or {}))
            sm = rounded(sums.get(r["roster_id"], 0))
            diff = round(official - sm, 2)
            if abs(diff) <= 0.02:
                continue
            known = KNOWN_PF_DIFFERENCES.get((season, r["roster_id"]))
            if known is not None and abs(diff - known) < 0.005:
                warn(f"{season} roster {r['roster_id']}: known documented PF discrepancy {diff:+.2f} "
                     f"(official={official} weeks 1-{end} sum={sm})")
            elif complete:
                fail(f"{season} roster {r['roster_id']}: official PF {official} != weeks 1-{end} sum {sm} "
                     f"(difference {diff:+.2f} is not a documented discrepancy)")
            else:
                # Season in progress: Sleeper may not have processed the latest week into fpts yet.
                warn(f"{season} roster {r['roster_id']}: official PF {official} != weeks 1-{end} sum {sm} "
                     f"(undocumented difference {diff:+.2f}; this fails once the season is complete)")


def check_required():
    for p in ["seasons.json", "champions.json", "franchises.json", "records.json", "h2h.json", "current.json"]:
        if not (PUB / p).exists():
            fail(f"Missing {p}")
    branding = ROOT / "data" / "branding" / "franchises.json"
    if not branding.exists():
        fail("Missing branding file")
    else:
        b = load_json(branding)
        blp = ROOT / "data" / "branding" / "logo-blocklist.json"
        locked = load_json(blp).get("rosters", {}) if blp.exists() else {}
        for rid in locked:
            fr = b.get("franchises", {}).get(rid, {})
            if fr.get("logo_source") != "temporary_original_emblem" or fr.get("sleeper_source_url"):
                fail(f"Franchise {rid} is locked by logo-blocklist.json but is not its temporary original emblem")
        for fr in b.get("franchises", {}).values():
            if fr.get("logo_temporary") and fr.get("logo_source") not in ("temporary_monogram", "temporary_original_emblem"):
                fail(f"Franchise {fr.get('roster_id')} marked temporary but source={fr.get('logo_source')}")
            logo = ROOT / fr["logo"] if fr.get("logo") else None
            if logo and not logo.exists():
                fail(f"Missing logo file {logo}")



def check_brackets():
    """Scores and winners must match scored playoff pairings; later rounds follow t1_from/t2_from."""
    champs = load_json(PUB / "champions.json")
    for c in champs:
        season = str(c["season"])
        tree = c.get("tree") or {}
        settings = tree.get("settings") or {}
        wb = c.get("winners_bracket") or []
        by_m = {g.get("m"): g for g in wb if g.get("m") is not None}
        weekly_path = PUB / "weekly" / f"{season}.json"
        if not weekly_path.exists():
            fail(f"{season}: missing weekly file for bracket checks")
            continue
        weekly = load_json(weekly_path)
        pairs = {}
        last = weekly.get("last_scored_leg") or 0
        start = int(settings.get("playoff_week_start") or 15)
        for w in weekly.get("weeks") or []:
            week = w["week"]
            if week < start or week > 17 or week > int(last or 0):
                continue
            for g in w.get("games") or []:
                if not (g.get("points_a") or g.get("points_b")):
                    continue
                key = frozenset((g["roster_a"], g["roster_b"]))
                if key in pairs:
                    fail(f"{season}: duplicate scored playoff pair {key} in weeks {pairs[key]['week']} and {week}")
                pairs[key] = g
                pairs[key]["week"] = week

        # Semifinal/final feeders must match t1_from / t2_from, not a fixed seed map.
        for g in wb:
            for side in ("t1", "t2"):
                ref = g.get(f"{side}_from")
                if not ref:
                    continue
                src_m = ref.get("w") if "w" in ref else ref.get("l")
                src = by_m.get(src_m)
                if src is None:
                    fail(f"{season}: match {g.get('m')} {side}_from references missing match {src_m}")
                    continue
                if c.get("status") != "complete":
                    continue
                expected = src.get("w") if "w" in ref else src.get("l")
                actual = g.get(side)
                if expected is not None and actual is not None and int(expected) != int(actual):
                    fail(
                        f"{season}: match {g.get('m')} {side}={actual} does not equal "
                        f"{'winner' if 'w' in ref else 'loser'} of match {src_m} ({expected}); "
                        f"pairings must follow t1_from/t2_from"
                    )

        if c.get("status") != "complete":
            continue
        for g in wb:
            t1, t2 = g.get("t1"), g.get("t2")
            if not t1 or not t2:
                fail(f"{season}: completed winners_bracket match {g.get('m')} missing a team")
                continue
            rec = pairs.get(frozenset((int(t1), int(t2))))
            if not rec:
                fail(f"{season}: winners_bracket match {g.get('m')} ({t1} vs {t2}) has no scored week 15–17 pairing")
                continue
            if g.get("week") and rec["week"] != g["week"]:
                fail(f"{season}: match {g.get('m')} attached week {g.get('week')} != paired week {rec['week']}")
            pa = rec["points_a"] if rec["roster_a"] == t1 else rec["points_b"]
            pb = rec["points_b"] if rec["roster_a"] == t1 else rec["points_a"]
            if g.get("t1_points") is not None and abs(g["t1_points"] - pa) > 0.02:
                fail(f"{season}: match {g.get('m')} t1_points {g.get('t1_points')} != {pa}")
            if g.get("t2_points") is not None and abs(g["t2_points"] - pb) > 0.02:
                fail(f"{season}: match {g.get('m')} t2_points {g.get('t2_points')} != {pb}")
            score_w = t1 if pa > pb else (t2 if pb > pa else None)
            if score_w is None:
                fail(f"{season}: match {g.get('m')} is a tie; bracket winner is {g.get('w')}")
            elif g.get("w") is not None and int(g["w"]) != int(score_w):
                fail(f"{season}: match {g.get('m')} bracket winner {g.get('w')} != score winner {score_w}")
            score_l = t2 if score_w == t1 else t1
            if g.get("l") is not None and int(g["l"]) != int(score_l):
                fail(f"{season}: match {g.get('m')} bracket loser {g.get('l')} != score loser {score_l}")


def check_starters_sums():
    root = PUB / "matchups"
    if not root.exists():
        fail("Missing data/public/matchups")
        return
    for path in sorted(root.glob("*/week-*.json")):
        data = load_json(path)
        for g in data.get("games") or []:
            if not g.get("scored"):
                continue
            for side in ("a", "b"):
                if g.get(f"starters_sum_mismatch_{side}"):
                    warn(
                        f"{g['season']} week {g['week']} roster {g[f'roster_{side}']}: "
                        f"starters_points sum {g.get(f'starters_sum_{side}')} != matchup points {g.get(f'points_{side}')}"
                    )


def main():
    check_required()
    check_privacy()
    check_champions()
    check_brackets()
    check_starters_sums()
    check_pf()
    for w in warnings:
        print("WARNING:", w)
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"OK: validation passed with {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
