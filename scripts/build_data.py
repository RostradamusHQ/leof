#!/usr/bin/env python3
"""Build sanitized raw archive, public JSON/CSV, and franchise branding assets.

Reads a local Sleeper dump (default: <repo>/tmp-sleeper-dump, git-ignored; override with SLEEPER_ARCHIVE)
and an optional NFL player catalog. Does not invent statistics.
"""
from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from leofdata import (  # noqa: E402
    KNOWN_PF_DIFFERENCES,
    USER_META_STRIP,
    display_text,
    franchise_colors,
    fpts_from_settings,
    load_json,
    monogram,
    ms_to_local,
    player_label,
    rounded,
    sanitize_draft_pick,
    sanitize_user,
    used_player_record,
    write_csv,
    write_json,
)
from brackets import build_playoff_tree
from player_careers import enrich_all_players
from boxscores import (
    build_matchup_dataset, collect_player_appearances, notables_from_games,
    preview_starters, public_matchup,
)
from leofdata import matchup_path, rivalry_path

ARCHIVE = Path(os.environ.get("SLEEPER_ARCHIVE") or ROOT / "tmp-sleeper-dump")
PLAYERS_PATH = Path(os.environ.get("SLEEPER_PLAYERS") or ROOT / ".cache" / "players-nfl.json")
AVATAR_CACHE = Path(os.environ.get("SLEEPER_AVATAR_CACHE") or ROOT / ".cache" / "sleeper-avatars")

RAW_OUT = ROOT / "data" / "raw"
PUB_OUT = ROOT / "data" / "public"
BRAND_OUT = ROOT / "data" / "branding"
ASSET_FR = ROOT / "assets" / "franchises"

MOTTO = "Championships Are Won. Legacies Are Built."
CURRENT_LEAGUE_HINT = "1312484971373412352"


def discover_chain():
    chain_path = ARCHIVE / "season-chain.json"
    if chain_path.exists():
        chain = load_json(chain_path)
    else:
        raise SystemExit(f"Missing season-chain.json in {ARCHIVE}")
    # oldest first
    return list(reversed(chain))


def raw_name(lid: str, prefix: str, extra: str = "") -> Path:
    if extra:
        return ARCHIVE / f"{prefix}-{extra}-{lid}.json"
    return ARCHIVE / f"{prefix}-{lid}.json"


def load_season_bundle(c: dict) -> dict:
    lid = c["league_id"]
    season = str(c["season"])
    league = load_json(ARCHIVE / f"league-{lid}.json")
    users = load_json(ARCHIVE / f"users-{lid}.json")
    rosters = load_json(ARCHIVE / f"rosters-{lid}.json")
    drafts = load_json(ARCHIVE / f"drafts-{lid}.json")
    wb = load_json(ARCHIVE / f"winners-bracket-{lid}.json")
    lb = load_json(ARCHIVE / f"losers-bracket-{lid}.json")
    traded = load_json(ARCHIVE / f"traded-picks-{lid}.json")
    matchups = {}
    transactions = {}
    for week in range(0, 22):
        mp = ARCHIVE / f"matchups-w{week}-{lid}.json"
        tp = ARCHIVE / f"transactions-w{week}-{lid}.json"
        if mp.exists():
            matchups[week] = load_json(mp)
        if tp.exists():
            transactions[week] = load_json(tp)
    draft = None
    picks = []
    if drafts:
        did = drafts[0]["draft_id"]
        draft = load_json(ARCHIVE / f"draft-{did}.json")
        picks = load_json(ARCHIVE / f"draft-picks-{did}.json")
    return {
        "league_id": lid,
        "season": season,
        "league": league,
        "users": users,
        "rosters": rosters,
        "drafts": drafts,
        "draft": draft,
        "picks": picks,
        "winners_bracket": wb,
        "losers_bracket": lb,
        "traded_picks": traded,
        "matchups": matchups,
        "transactions": transactions,
    }


def sanitize_league(league: dict) -> dict:
    # rc3: a tuple, not a set, so the key order of league.json is stable across runs
    # (set iteration order depends on PYTHONHASHSEED; the rebuild must be byte-identical).
    keep = (
        "league_id", "name", "season", "status", "total_rosters", "previous_league_id",
        "draft_id", "sport", "season_type", "roster_positions",
        "scoring_settings", "settings", "metadata",
    )
    out = {k: league.get(k) for k in keep}
    # metadata: keep auto_continue, continued, keeper_deadline, latest winner only
    md = league.get("metadata") or {}
    out["metadata"] = {
        k: md[k] for k in (
            "auto_continue", "continued", "keeper_deadline", "latest_league_winner_roster_id"
        ) if k in md
    }
    return out


ROSTER_META_KEEP = {"record", "streak"}


def sanitize_roster_metadata(md: dict | None) -> dict:
    """rc2 allowlist: roster metadata keeps only record/streak; player nicknames (p_nick_*) and
    notification flags are not published."""
    return {k: v for k, v in (md or {}).items() if k in ROSTER_META_KEEP}


def sanitize_roster(r: dict) -> dict:
    return {
        "roster_id": r.get("roster_id"),
        "owner_id": r.get("owner_id"),
        "league_id": r.get("league_id"),
        "players": r.get("players"),
        "starters": r.get("starters"),
        "reserve": r.get("reserve"),
        "taxi": r.get("taxi"),
        "keepers": r.get("keepers"),
        "settings": r.get("settings"),
        "metadata": sanitize_roster_metadata(r.get("metadata")),
    }


def sanitize_matchup(m: dict) -> dict:
    return {
        "roster_id": m.get("roster_id"),
        "matchup_id": m.get("matchup_id"),
        "points": m.get("points"),
        "custom_points": m.get("custom_points"),
        "starters": m.get("starters"),
        "starters_points": m.get("starters_points"),
        "players": m.get("players"),
        "players_points": m.get("players_points"),
    }


def sanitize_transaction(t: dict) -> dict:
    return {
        "transaction_id": t.get("transaction_id"),
        "type": t.get("type"),
        "status": t.get("status"),
        "leg": t.get("leg"),
        "roster_ids": t.get("roster_ids"),
        "adds": t.get("adds"),
        "drops": t.get("drops"),
        "draft_picks": t.get("draft_picks"),
        "waiver_budget": t.get("waiver_budget"),
        "created": t.get("created"),
        "status_updated": t.get("status_updated"),
    }


def user_index(users):
    return {u["user_id"]: u for u in users}


def write_sanitized_raw(bundle: dict) -> None:
    s = bundle["season"]
    base = RAW_OUT / s
    write_json(base / "league.json", sanitize_league(bundle["league"]))
    write_json(base / "users.json", [sanitize_user(u) for u in bundle["users"]])
    write_json(base / "rosters.json", [sanitize_roster(r) for r in bundle["rosters"]])
    write_json(base / "winners_bracket.json", bundle["winners_bracket"])
    write_json(base / "losers_bracket.json", bundle["losers_bracket"])
    write_json(base / "traded_picks.json", bundle["traded_picks"])
    if bundle["draft"]:
        d = bundle["draft"]
        write_json(base / "draft.json", {
            "draft_id": d.get("draft_id"),
            "type": d.get("type"),
            "status": d.get("status"),
            "season": d.get("season"),
            "season_type": d.get("season_type"),
            "league_id": d.get("league_id"),
            "start_time": d.get("start_time"),
            "last_picked": d.get("last_picked"),
            "created": d.get("created"),
            "settings": d.get("settings"),
            "metadata": {
                k: (d.get("metadata") or {}).get(k)
                for k in ("name", "scoring_type", "description")
            },
        })
        write_json(base / "draft_picks.json", [sanitize_draft_pick(p) for p in bundle["picks"]])
    for week, mus in bundle["matchups"].items():
        if week == 0:
            continue
        write_json(base / "matchups" / f"week-{week:02d}.json", [sanitize_matchup(m) for m in mus])
    # Transactions: complete records only (omits failed waiver bids from the public repo).
    for week, txs in bundle["transactions"].items():
        kept = [sanitize_transaction(t) for t in txs if t.get("status") == "complete"]
        if kept:
            write_json(base / "transactions" / f"week-{week:02d}.json", kept)


def standings_rows(bundle: dict) -> list[dict]:
    users = user_index(bundle["users"])
    rows = []
    for r in bundle["rosters"]:
        s = r.get("settings") or {}
        u = users.get(r.get("owner_id"), {})
        md = u.get("metadata") or {}
        rows.append({
            "season": bundle["season"],
            "league_id": bundle["league_id"],
            "roster_id": r["roster_id"],
            "owner_id": r.get("owner_id"),
            "display_name": u.get("display_name"),
            "team_name_raw": md.get("team_name"),
            "team_name": display_text(md.get("team_name")) or None,
            "wins": s.get("wins") or 0,
            "losses": s.get("losses") or 0,
            "ties": s.get("ties") or 0,
            "fpts": rounded(fpts_from_settings(s, "fpts")),
            "fpts_against": rounded(fpts_from_settings(s, "fpts_against")),
            "ppts": rounded(fpts_from_settings(s, "ppts")) if s.get("ppts") is not None else None,
        })
    rows.sort(key=lambda x: (-x["wins"], -x["ties"], -x["fpts"]))
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows


def paired_matchups(bundle: dict, weeks: range):
    """Yield official two-team games (numeric matchup_id, exactly two rosters)."""
    for week in weeks:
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
            yield week, mid, a, b


def regular_season_weeks(league: dict) -> range:
    settings = league.get("settings") or {}
    start = settings.get("start_week") or 1
    playoff = settings.get("playoff_week_start") or 15
    return range(int(start), int(playoff))


def playoff_weeks(league: dict) -> range:
    settings = league.get("settings") or {}
    playoff = settings.get("playoff_week_start") or 15
    last = settings.get("last_scored_leg") or playoff
    # official playoff legs are playoff_start through last_scored, excluding unpaired week 18
    end = min(int(last), 17)
    return range(int(playoff), end + 1)


def interpret_bracket(games, standings):
    by = {r["roster_id"]: r for r in standings}
    out = []
    for g in sorted(games or [], key=lambda x: (x.get("r") or 0, x.get("m") or 0)):
        item = dict(g)
        for k in ("t1", "t2", "w", "l"):
            rid = g.get(k)
            if rid in by:
                item[f"{k}_display_name"] = by[rid]["display_name"]
                item[f"{k}_team_name"] = by[rid]["team_name"]
        out.append(item)
    champ = runner = third = None
    for g in out:
        if g.get("p") == 1:
            champ, runner = g.get("w"), g.get("l")
        if g.get("p") == 3:
            third = g.get("w")
    return out, champ, runner, third


def sum_points(bundle, roster_id, weeks) -> float:
    total = 0.0
    for week in weeks:
        for m in bundle["matchups"].get(week) or []:
            if m.get("roster_id") == roster_id:
                total += m.get("points") or 0
    return rounded(total)


def build_h2h(bundles, standings_by_season):
    # All-time and per-season, keyed by roster_id pairs (stable franchise key)
    alltime = defaultdict(lambda: {"wins_a": 0, "wins_b": 0, "ties": 0, "pf_a": 0.0, "pf_b": 0.0, "games": []})
    per = []
    for bundle in bundles:
        season = bundle["season"]
        league = bundle["league"]
        # regular season only for "regular" H2H; also collect playoff separately
        for kind, weeks in (
            ("regular", regular_season_weeks(league)),
            ("playoff", playoff_weeks(league)),
        ):
            # For in-progress seasons, only weeks with points
            for week, mid, a, b in paired_matchups(bundle, weeks):
                pa, pb = a.get("points") or 0, b.get("points") or 0
                if kind == "regular" or (pa or pb):
                    pass
                else:
                    # unscored future playoff placeholders
                    if not pa and not pb:
                        continue
                rid_a, rid_b = a["roster_id"], b["roster_id"]
                # canonical order
                if rid_a > rid_b:
                    rid_a, rid_b, pa, pb, a, b = rid_b, rid_a, pb, pa, b, a
                rec = {
                    "season": season,
                    "week": week,
                    "kind": kind,
                    "roster_a": rid_a,
                    "roster_b": rid_b,
                    "points_a": rounded(pa),
                    "points_b": rounded(pb),
                }
                if pa > pb:
                    rec["winner"] = rid_a
                elif pb > pa:
                    rec["winner"] = rid_b
                else:
                    rec["winner"] = None
                per.append(rec)
                if kind == "regular" and (pa or pb or bundle["league"].get("status") == "complete"):
                    # count only scored regular-season games
                    if bundle["league"].get("status") != "complete" and not (pa or pb):
                        continue
                    key = (rid_a, rid_b)
                    slot = alltime[key]
                    slot["pf_a"] = rounded(slot["pf_a"] + pa)
                    slot["pf_b"] = rounded(slot["pf_b"] + pb)
                    if pa > pb:
                        slot["wins_a"] += 1
                    elif pb > pa:
                        slot["wins_b"] += 1
                    else:
                        slot["ties"] += 1
                    slot["games"].append(rec)
    # Attach names from latest season standings
    latest = standings_by_season[bundles[-1]["season"]]
    names = {r["roster_id"]: r for r in latest}
    rows = []
    for (a, b), slot in sorted(alltime.items()):
        rows.append({
            "roster_a": a,
            "roster_b": b,
            "team_a": (names.get(a) or {}).get("team_name") or (names.get(a) or {}).get("display_name"),
            "team_b": (names.get(b) or {}).get("team_name") or (names.get(b) or {}).get("display_name"),
            "display_a": (names.get(a) or {}).get("display_name"),
            "display_b": (names.get(b) or {}).get("display_name"),
            "wins_a": slot["wins_a"],
            "wins_b": slot["wins_b"],
            "ties": slot["ties"],
            "pf_a": slot["pf_a"],
            "pf_b": slot["pf_b"],
            "games": len(slot["games"]),
        })
    return {"alltime": rows, "games": per}


def complete_trades(bundle, catalog, standings):
    by = {r["roster_id"]: r for r in standings}
    users = user_index(bundle["users"])
    out = []
    for week, txs in bundle["transactions"].items():
        for t in txs:
            if t.get("type") != "trade" or t.get("status") != "complete":
                continue
            assets = []
            adds = t.get("adds") or {}
            # adds: player_id -> roster_id receiving
            for pid, rid in adds.items():
                lab = player_label(pid, catalog)
                assets.append({
                    "kind": "player",
                    "player_id": str(pid),
                    "player_name": lab["full_name"],
                    "position": lab["position"],
                    "to_roster_id": rid,
                    "from_roster_id": (t.get("drops") or {}).get(pid) or (t.get("drops") or {}).get(str(pid)),
                })
            for p in t.get("draft_picks") or []:
                assets.append({
                    "kind": "draft_pick",
                    "season": p.get("season"),
                    "round": p.get("round"),
                    "original_roster_id": p.get("roster_id"),
                    "to_roster_id": p.get("owner_id"),
                    "from_roster_id": p.get("previous_owner_id"),
                })
            for wb in t.get("waiver_budget") or []:
                assets.append({"kind": "faab", **wb} if isinstance(wb, dict) else {"kind": "faab", "detail": wb})
            parties = []
            for rid in t.get("roster_ids") or []:
                row = by.get(rid, {})
                parties.append({
                    "roster_id": rid,
                    "display_name": row.get("display_name"),
                    "team_name": row.get("team_name"),
                })
            out.append({
                "season": bundle["season"],
                "week": t.get("leg") if t.get("leg") is not None else week,
                "transaction_id": t.get("transaction_id"),
                "created": t.get("created"),
                "created_local": ms_to_local(t.get("created")),
                "roster_ids": t.get("roster_ids"),
                "parties": parties,
                "assets": assets,
            })
    out.sort(key=lambda x: (x.get("created") or 0))
    return out


def draft_public(bundle, catalog, standings):
    if not bundle["draft"]:
        return None
    d = bundle["draft"]
    by = {r["roster_id"]: r for r in standings}
    picks = []
    for p in bundle["picks"]:
        lab = player_label(p.get("player_id"), catalog, p.get("metadata") or {})
        rid = p.get("roster_id")
        row = by.get(rid, {})
        picks.append({
            "pick_no": p.get("pick_no"),
            "round": p.get("round"),
            "draft_slot": p.get("draft_slot"),
            "roster_id": rid,
            "display_name": row.get("display_name"),
            "team_name": row.get("team_name"),
            "player_id": lab["player_id"],
            "player_name": lab["full_name"],
            "position": lab["position"],
            "nfl_team": lab["team"],
            "is_keeper": p.get("is_keeper"),
        })
    picks.sort(key=lambda x: x.get("pick_no") or 0)
    return {
        "season": bundle["season"],
        "draft_id": d.get("draft_id"),
        "type": d.get("type"),
        "status": d.get("status"),
        "rounds": (d.get("settings") or {}).get("rounds"),
        "start_time": d.get("start_time"),
        "start_local": ms_to_local(d.get("start_time")),
        "last_picked_local": ms_to_local(d.get("last_picked")),
        "picks": picks,
    }


def weekly_results(bundle, standings):
    by = {r["roster_id"]: r for r in standings}
    last_scored = (bundle["league"].get("settings") or {}).get("last_scored_leg")
    weeks = []
    for week in range(1, 19):
        games = []
        scored = 0
        for w, mid, a, b in paired_matchups(bundle, range(week, week + 1)):
            pa, pb = a.get("points") or 0, b.get("points") or 0
            if pa or pb:
                scored += 1
            ra, rb = by.get(a["roster_id"], {}), by.get(b["roster_id"], {})
            games.append({
                "matchup_id": mid,
                "roster_a": a["roster_id"],
                "roster_b": b["roster_id"],
                "team_a": ra.get("team_name") or ra.get("display_name"),
                "team_b": rb.get("team_name") or rb.get("display_name"),
                "display_a": ra.get("display_name"),
                "display_b": rb.get("display_name"),
                "points_a": rounded(pa),
                "points_b": rounded(pb),
                "winner": a["roster_id"] if pa > pb else (b["roster_id"] if pb > pa else None),
            })
        if games:
            weeks.append({
                "week": week,
                "scored_games": scored,
                "is_playoff": week >= ((bundle["league"].get("settings") or {}).get("playoff_week_start") or 15),
                "games": games,
            })
    return {"last_scored_leg": last_scored, "weeks": weeks}


def factual_headlines(bundle, standings, weekly):
    """Auto-generated factual result lines only. No invented stories."""
    lines = []
    last = weekly.get("last_scored_leg")
    weeks = {w["week"]: w for w in weekly["weeks"]}
    if last and last in weeks and weeks[last]["scored_games"]:
        w = weeks[last]
        for g in w["games"]:
            if g["points_a"] or g["points_b"]:
                left = f"{g['team_a']} {g['points_a']:.2f}"
                right = f"{g['team_b']} {g['points_b']:.2f}"
                if g["winner"] == g["roster_a"]:
                    lines.append({"kind": "result", "week": last, "text": f"Week {last}: {left} def. {right}."})
                elif g["winner"] == g["roster_b"]:
                    lines.append({"kind": "result", "week": last, "text": f"Week {last}: {right} def. {left}."})
                else:
                    lines.append({"kind": "result", "week": last, "text": f"Week {last}: {left} tied {right}."})
    return lines


def collect_used_players(bundles, catalog):
    used = {}
    for bundle in bundles:
        for p in bundle["picks"]:
            rec = used_player_record(p.get("player_id"), catalog, p.get("metadata") or {})
            used[rec["player_id"]] = rec
        for txs in bundle["transactions"].values():
            for t in txs:
                if t.get("type") != "trade" or t.get("status") != "complete":
                    continue
                for pid in (t.get("adds") or {}) | (t.get("drops") or {}):
                    rec = used_player_record(pid, catalog)
                    used[rec["player_id"]] = rec
    return used


# --- branding / logos ---

def cache_lookup(prefix_keys):
    """Find a downloaded avatar file in the cache."""
    if not AVATAR_CACHE.exists():
        return None
    files = list(AVATAR_CACHE.iterdir())
    for key in prefix_keys:
        for f in files:
            if f.name.startswith(key) or f.stem == key or key in f.name:
                if f.stat().st_size > 0:
                    return f
    return None


def unique_user_avatars(users):
    counts = Counter(u.get("avatar") for u in users if u.get("avatar"))
    return {a for a, n in counts.items() if n == 1}


def resolve_logo_source(user, unique_avatars):
    md = (user.get("metadata") or {})
    meta = md.get("avatar")
    if meta:
        fname = meta.rstrip("/").split("/")[-1].split("?")[0]
        path = cache_lookup([f"meta-{fname}", f"meta-{fname}.jpg", fname])
        return {
            "logo_source": "sleeper_metadata_avatar",
            "logo_temporary": False,
            "source_url": meta,
            "cache_path": str(path) if path else None,
        }
    avatar = user.get("avatar")
    if avatar and avatar in unique_avatars:
        path = cache_lookup([f"user-{avatar}", avatar])
        return {
            "logo_source": "sleeper_user_avatar",
            "logo_temporary": False,
            "source_url": f"https://sleepercdn.com/avatars/{avatar}",
            "cache_path": str(path) if path else None,
        }
    return {
        "logo_source": "temporary_monogram",
        "logo_temporary": True,
        "source_url": None,
        "cache_path": None,
    }


def make_monogram_png(dest: Path, letters: str, primary: str, accent: str, ivory: str = "#F0E0B8"):
    from PIL import Image, ImageDraw, ImageFont

    size = 512
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def hx(c):
        c = c.lstrip("#")
        return tuple(int(c[i:i+2], 16) for i in (0, 2, 4)) + (255,)

    # Shield-like rounded crest
    margin = 28
    d.rounded_rectangle([margin, margin, size-margin, size-margin], radius=40, fill=hx(primary), outline=hx(accent), width=14)
    # inner gold hairline
    d.rounded_rectangle([margin+22, margin+22, size-margin-22, size-margin-22], radius=28, outline=hx(accent), width=3)
    font_path = ROOT / "assets" / "fonts" / "Cinzel-700.ttf"
    font = ImageFont.truetype(str(font_path), 180 if len(letters) <= 2 else 140)
    bbox = d.textbbox((0, 0), letters, font=font)
    tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
    x = (size - tw) / 2 - bbox[0]
    y = (size - th) / 2 - bbox[1] - 8
    d.text((x, y), letters, font=font, fill=hx(ivory))
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, format="PNG", optimize=True)
    return dest


def optimize_logo(src: Path, dest_dir: Path):
    from PIL import Image

    dest_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(src)
    im = im.convert("RGBA") if im.mode in ("P", "RGBA", "LA") else im.convert("RGB")
    # shrink very large uploads
    max_side = 512
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    png = dest_dir / "logo.png"
    webp = dest_dir / "logo.webp"
    # If RGB with no alpha, keep RGB for smaller png
    save_im = im
    save_im.save(png, format="PNG", optimize=True, compress_level=9)
    save_im.save(webp, format="WEBP", quality=82, method=6)
    thumb = im.copy()
    thumb.thumbnail((128, 128), Image.Resampling.LANCZOS)
    thumb.save(dest_dir / "logo-128.png", format="PNG", optimize=True)
    return "assets/franchises/" + dest_dir.name + "/logo.png"


import json as _json_bl  # noqa: E402
BLOCKLIST_PATH = ROOT / "data" / "branding" / "logo-blocklist.json"


def load_logo_blocklist():
    """rc3: rosters locked to a temporary original emblem, and Sleeper avatars that may never be used.
    rc5 (SEN-LOEF-005): the blocklist holds only SHA-256 hashes; matching is done by scripts/avatar_hash.py."""
    import avatar_hash
    return avatar_hash.load(BLOCKLIST_PATH)


def build_branding(latest_bundle, standings_latest, all_bundles):
    users = latest_bundle["users"]
    unique = unique_user_avatars(users)
    blocklist = load_logo_blocklist()
    import avatar_hash
    def is_blocked(u):
        return avatar_hash.is_blocked(u, blocklist)
    users_by_id = user_index(users)
    roster_owner = {r["roster_id"]: r.get("owner_id") for r in latest_bundle["rosters"]}
    franchises = {}
    for row in standings_latest:
        rid = row["roster_id"]
        u = users_by_id.get(row["owner_id"], {})
        colors = franchise_colors(rid)
        letters = monogram(row.get("team_name") or row.get("team_name_raw"), row.get("display_name"), rid)
        source = resolve_logo_source(u, unique)
        dest_dir = ASSET_FR / str(rid)
        dest_dir.mkdir(parents=True, exist_ok=True)
        rel = None
        locked = blocklist.get(str(rid))
        unreviewed = None
        if locked or is_blocked(source.get("source_url")):
            # rc3: never use a blocked Sleeper photo; keep the committed temporary original emblem files.
            # rc5: a new (not retired) avatar is reported by hash only; its URL is never written anywhere.
            if source.get("source_url") and not is_blocked(source["source_url"]):
                unreviewed = avatar_hash.avatar_record(source["source_url"])
            source = {"logo_source": "temporary_original_emblem", "logo_temporary": True,
                      "source_url": None, "cache_path": None}
            rel = (locked or {}).get("locked_logo") or f"assets/franchises/{rid}/logo.png"
            for n in ("logo.png", "logo.webp", "logo-128.png"):
                if not (dest_dir / n).exists():
                    raise SystemExit(f"roster {rid}: locked emblem file missing: {dest_dir / n}")
        elif source["logo_temporary"] or not source.get("cache_path"):
            # If a custom avatar was expected but missing from cache, fall back temporarily.
            if not source["logo_temporary"] and not source.get("cache_path"):
                source["logo_source"] = "temporary_monogram"
                source["logo_temporary"] = True
            make_monogram_png(dest_dir / "logo.png", letters, colors["primary"], colors["accent"])
            # also webp
            from PIL import Image
            Image.open(dest_dir / "logo.png").save(dest_dir / "logo.webp", format="WEBP", quality=85)
            Image.open(dest_dir / "logo.png").resize((128, 128), Image.Resampling.LANCZOS).save(dest_dir / "logo-128.png")
            rel = f"assets/franchises/{rid}/logo.png"
        else:
            rel = optimize_logo(Path(source["cache_path"]), dest_dir)
        # history of names/owners
        history = []
        for b in all_bundles:
            st = {r["roster_id"]: r for r in standings_rows(b)}
            if rid in st:
                rr = st[rid]
                history.append({
                    "season": b["season"],
                    "owner_id": rr["owner_id"],
                    "display_name": rr["display_name"],
                    "team_name": rr["team_name"],
                    "team_name_raw": rr["team_name_raw"],
                    "record": f"{rr['wins']}-{rr['losses']}-{rr['ties']}",
                    "wins": rr["wins"], "losses": rr["losses"], "ties": rr["ties"],
                    "fpts": rr["fpts"], "rank": rr["rank"],
                })
        franchises[str(rid)] = {
            "roster_id": rid,
            "display_name": row["display_name"],
            "team_name": row["team_name"],
            "team_name_raw": row["team_name_raw"],
            "owner_id": row["owner_id"],
            "monogram": letters,
            "primary": colors["primary"],
            "accent": colors["accent"],
            "on_primary": colors["on_primary"],
            "color_name": colors["name"],
            "logo": rel,
            "logo_source": source["logo_source"],
            "logo_temporary": source["logo_temporary"],
            "sleeper_source_url": source.get("source_url"),
            "logo_override": None,
            "primary_override": None,
            "accent_override": None,
            "history": history,
            "notes": ("Temporary original emblem — the Sleeper team photo is retired and blocked "
                      "(data/branding/logo-blocklist.json)." if source["logo_source"] == "temporary_original_emblem"
                      else "Temporary monogram — no unique Sleeper team or user avatar was available."
                      if source["logo_temporary"] else None),
            "logo_label": ("Temporary original emblem" if source["logo_source"] == "temporary_original_emblem"
                           else "Temporary monogram" if source["logo_temporary"] else None),
        }
        if source["logo_source"] == "temporary_original_emblem" and (dest_dir / "logo-small.png").exists():
            # rc3: simplified small variant (shield + initials) used where the logo renders at 32 px or less.
            franchises[str(rid)]["logo_small"] = f"assets/franchises/{rid}/logo-small.png"
        if unreviewed:
            franchises[str(rid)]["sleeper_reported_avatar_unreviewed"] = unreviewed
    branding = {
        "version": 1,
        "motto": MOTTO,
        "instructions": (
            "logo_approved: true marks a franchise logo approved by the owner. The refresh never overwrites "
            "an approved logo: if Sleeper reports a different team avatar, the change is written to "
            "data/branding/pending-logo-changes.json for the owner to review in the refresh pull request. "
            "Managers may submit a pull request that adds or replaces files under "
            "assets/franchises/{roster_id}/ and sets logo_override (and optional "
            "primary_override / accent_override) on that franchise in this file. "
            "Changes require admin review before merging. logo_override, when set, "
            "replaces the Sleeper or temporary logo and is kept by the refresh. To show a monogram instead of a "
            "Sleeper photo, add assets/franchises/{roster_id}/monogram.png and set logo_override to that path. "
            "Do not invent team names here; "
            "names come from Sleeper."
        ),
        "franchises": franchises,
    }
    write_json(BRAND_OUT / "franchises.json", branding)
    return branding


def apply_overrides(branding):
    """Apply logo_override / color overrides if a manager already set them."""
    changed = False
    for fid, fr in branding["franchises"].items():
        if fr.get("primary_override"):
            fr["primary"] = fr["primary_override"]
            changed = True
        if fr.get("accent_override"):
            fr["accent"] = fr["accent_override"]
            changed = True
        if fr.get("logo_override"):
            fr["logo"] = fr["logo_override"]
            fr["logo_source"] = "override"
            fr["logo_temporary"] = False
            changed = True
    return branding


def records_table(bundles, standings_by_season, champions):
    """All numbers from official roster settings or scored paired matchups."""
    completed = [b for b in bundles if b["league"].get("status") == "complete"]
    career = defaultdict(lambda: {"wins": 0, "losses": 0, "ties": 0, "fpts": 0.0, "fpts_against": 0.0, "titles": 0, "runner_up": 0, "third": 0, "playoff_apps": 0, "seasons": 0})
    for b in completed:
        rows = standings_by_season[b["season"]]
        ch = next((c for c in champions if c["season"] == b["season"]), None)
        playoff_ids = set()
        if ch:
            for g in ch.get("winners_bracket") or []:
                for k in ("t1", "t2"):
                    if g.get(k):
                        playoff_ids.add(g[k])
        for r in rows:
            c = career[r["roster_id"]]
            c["wins"] += r["wins"]
            c["losses"] += r["losses"]
            c["ties"] += r["ties"]
            c["fpts"] = rounded(c["fpts"] + r["fpts"])
            c["fpts_against"] = rounded(c["fpts_against"] + r["fpts_against"])
            c["seasons"] += 1
            c["display_name"] = r["display_name"]  # last completed
            c["team_name"] = r["team_name"]
            if r["roster_id"] in playoff_ids:
                c["playoff_apps"] += 1
            if ch and ch.get("champion_roster_id") == r["roster_id"]:
                c["titles"] += 1
            if ch and ch.get("runner_up_roster_id") == r["roster_id"]:
                c["runner_up"] += 1
            if ch and ch.get("third_place_roster_id") == r["roster_id"]:
                c["third"] += 1
        # update names from latest overall later

    # single-season records among completed
    def best(rows_key, pred):
        pool = []
        for b in completed:
            for r in standings_by_season[b["season"]]:
                pool.append(r)
        if not pool:
            return None
        return max(pool, key=pred)

    highest_wins = best("wins", lambda r: (r["wins"], r["fpts"]))
    highest_pf = best("fpts", lambda r: r["fpts"])
    # weekly high among paired scored games weeks 1-17 completed seasons
    week_high = None
    for b in completed:
        names = {r["roster_id"]: r for r in standings_by_season[b["season"]]}
        for week, mid, a, b2 in paired_matchups(b, range(1, 18)):
            for m in (a, b2):
                pts = m.get("points") or 0
                if week_high is None or pts > week_high["points"]:
                    rr = names.get(m["roster_id"], {})
                    week_high = {
                        "season": b["season"],
                        "week": week,
                        "roster_id": m["roster_id"],
                        "display_name": rr.get("display_name"),
                        "team_name": rr.get("team_name"),
                        "points": rounded(pts),
                    }
    # latest names
    latest_name = {r["roster_id"]: r for r in standings_by_season[bundles[-1]["season"]]}
    career_rows = []
    for rid, c in career.items():
        ln = latest_name.get(rid, {})
        career_rows.append({
            "roster_id": rid,
            "display_name": ln.get("display_name") or c.get("display_name"),
            "team_name": ln.get("team_name") or c.get("team_name"),
            **{k: v for k, v in c.items() if k not in ("display_name", "team_name")},
        })
    career_rows.sort(key=lambda x: (-x["titles"], -x["wins"], -x["fpts"]))
    return {
        "scope": "Completed seasons only (2023–2025) unless noted.",
        "career": career_rows,
        "single_season_most_wins": {
            "season": highest_wins["season"],
            "roster_id": highest_wins["roster_id"],
            "display_name": highest_wins["display_name"],
            "team_name": highest_wins["team_name"],
            "wins": highest_wins["wins"],
            "losses": highest_wins["losses"],
            "ties": highest_wins["ties"],
            "fpts": highest_wins["fpts"],
        } if highest_wins else None,
        "single_season_highest_pf": {
            "season": highest_pf["season"],
            "roster_id": highest_pf["roster_id"],
            "display_name": highest_pf["display_name"],
            "team_name": highest_pf["team_name"],
            "fpts": highest_pf["fpts"],
            "record": f"{highest_pf['wins']}-{highest_pf['losses']}-{highest_pf['ties']}",
        } if highest_pf else None,
        "highest_paired_week_score": week_high,
    }


def _attach_preview(tree_game, by_path):
    path = tree_game.get("matchup_path")
    src = by_path.get(path) if path else None
    if not src:
        tree_game["preview_starters"] = None
        return
    tree_game["preview_starters"] = {
        "top": preview_starters(src["lineup_a"] if src["roster_a"] == (tree_game.get("top") or {}).get("roster_id") else src["lineup_b"]),
        "bottom": preview_starters(src["lineup_b"] if src["roster_b"] == (tree_game.get("bottom") or {}).get("roster_id") or src["roster_a"] == (tree_game.get("bottom") or {}).get("roster_id") and src["roster_b"] != (tree_game.get("top") or {}).get("roster_id") else src["lineup_a"]),
    }
    # Simpler assignment by roster id
    sides = {}
    sides[src["roster_a"]] = preview_starters(src["lineup_a"])
    sides[src["roster_b"]] = preview_starters(src["lineup_b"])
    top_id = (tree_game.get("top") or {}).get("roster_id")
    bot_id = (tree_game.get("bottom") or {}).get("roster_id")
    tree_game["preview_starters"] = {
        "top": sides.get(top_id),
        "bottom": sides.get(bot_id),
    }



def _build():
    chain = discover_chain()
    catalog = {}
    if PLAYERS_PATH.exists():
        catalog = load_json(PLAYERS_PATH)
        print(f"Loaded player catalog ({len(catalog)} players)")
    else:
        print("WARNING: no player catalog; draft/trade names will fall back to pick metadata")

    bundles = []
    for c in chain:
        print(f"Loading season {c['season']} {c['league_id']}")
        bundles.append(load_season_bundle(c))

    standings_by_season = {}
    champions = []
    seasons_meta = []
    all_trades = []
    drafts = []
    weekly_by_season = {}
    headlines_auto = []

    for bundle in bundles:
        write_sanitized_raw(bundle)
        standings = standings_rows(bundle)
        standings_by_season[bundle["season"]] = standings
        write_json(PUB_OUT / "standings" / f"{bundle['season']}.json", standings)
        write_csv(
            PUB_OUT / "standings" / f"{bundle['season']}.csv",
            standings,
            ["rank", "season", "roster_id", "display_name", "team_name", "wins", "losses", "ties", "fpts", "fpts_against"],
        )
        wb, champ, runner, third = interpret_bracket(bundle["winners_bracket"], standings)
        lb, consolation, *_rest = interpret_bracket(bundle["losers_bracket"], standings)
        meta_w = (bundle["league"].get("metadata") or {}).get("latest_league_winner_roster_id")
        by = {r["roster_id"]: r for r in standings}
        def named(rid):
            if rid is None:
                return None
            try:
                rid = int(rid)
            except (TypeError, ValueError):
                return None
            r = by.get(rid)
            if not r:
                return None
            return {"roster_id": rid, "display_name": r["display_name"], "team_name": r["team_name"]}

        tree = build_playoff_tree(bundle, standings, bundle["winners_bracket"])
        ch = {
            "season": bundle["season"],
            "league_id": bundle["league_id"],
            "status": bundle["league"].get("status"),
            "champion_roster_id": champ,
            "runner_up_roster_id": runner,
            "third_place_roster_id": third,
            "champion": named(champ),
            "runner_up": named(runner),
            "third_place": named(third),
            "consolation_winner": named(consolation),
            "metadata_latest_league_winner_roster_id": meta_w,
            "winners_bracket": tree["scored_winners_bracket"],
            "losers_bracket": lb,
            "tree": tree,
            "provisional": bundle["league"].get("status") != "complete",
        }
        if tree.get("championship") and tree["championship"].get("matchup_path"):
            ch["championship_matchup_path"] = tree["championship"]["matchup_path"]
        champions.append(ch)
        write_json(PUB_OUT / "brackets" / f"{bundle['season']}.json", ch)

        lg = bundle["league"]
        settings = lg.get("settings") or {}
        seasons_meta.append({
            "season": bundle["season"],
            "league_id": bundle["league_id"],
            "name": lg.get("name"),
            "status": lg.get("status"),
            "total_rosters": lg.get("total_rosters"),
            "previous_league_id": lg.get("previous_league_id"),
            "playoff_teams": settings.get("playoff_teams"),
            "playoff_week_start": settings.get("playoff_week_start"),
            "last_scored_leg": settings.get("last_scored_leg"),
            "start_week": settings.get("start_week"),
            "roster_positions": lg.get("roster_positions"),
            "scoring_settings": lg.get("scoring_settings"),
            "settings": settings,
        })

        trades = complete_trades(bundle, catalog, standings)
        all_trades.extend(trades)
        write_json(PUB_OUT / "trades" / f"{bundle['season']}.json", trades)
        dpub = draft_public(bundle, catalog, standings)
        if dpub:
            drafts.append(dpub)
            write_json(PUB_OUT / "drafts" / f"{bundle['season']}.json", dpub)
            write_csv(
                PUB_OUT / "drafts" / f"{bundle['season']}-picks.csv",
                dpub["picks"],
                ["pick_no", "round", "roster_id", "display_name", "team_name", "player_name", "position", "nfl_team", "player_id"],
            )
        weekly = weekly_results(bundle, standings)
        weekly_by_season[bundle["season"]] = weekly
        write_json(PUB_OUT / "weekly" / f"{bundle['season']}.json", weekly)
        headlines_auto.extend(factual_headlines(bundle, standings, weekly))

    write_json(PUB_OUT / "seasons.json", seasons_meta)
    write_json(PUB_OUT / "champions.json", champions)
    write_json(PUB_OUT / "trades" / "all.json", all_trades)
    trade_rows = []
    for t in all_trades:
        trade_rows.append({
            "season": t["season"],
            "week": t["week"],
            "transaction_id": t["transaction_id"],
            "created_local": t["created_local"],
            "rosters": ",".join(str(x) for x in (t.get("roster_ids") or [])),
            "summary": "; ".join(
                (f"{a.get('player_name')} to R{a.get('to_roster_id')}" if a.get("kind") == "player"
                 else f"{a.get('season')} R{a.get('round')} pick to R{a.get('to_roster_id')}" if a.get("kind") == "draft_pick"
                 else str(a))
                for a in t.get("assets") or []
            ),
        })
    write_csv(PUB_OUT / "trades" / "all.csv", trade_rows,
              ["season", "week", "created_local", "rosters", "summary", "transaction_id"])

    h2h = build_h2h(bundles, standings_by_season)
    write_json(PUB_OUT / "h2h.json", h2h)
    write_csv(PUB_OUT / "h2h-alltime.csv", h2h["alltime"],
              ["roster_a", "display_a", "team_a", "wins_a", "roster_b", "display_b", "team_b", "wins_b", "ties", "games", "pf_a", "pf_b"])

    rec = records_table(bundles, standings_by_season, champions)

    print("Building matchup box scores")
    all_games = build_matchup_dataset(bundles, standings_by_season, catalog, champions)
    # Attach official starter previews to bracket tree games
    by_path = {g["path"]: g for g in all_games}
    for ch in champions:
        tree = ch.get("tree") or {}
        for col in tree.get("columns") or []:
            for g in col.get("games") or []:
                _attach_preview(g, by_path)
        for g in (tree.get("championship"), tree.get("third_place")):
            if g:
                _attach_preview(g, by_path)
        write_json(PUB_OUT / "brackets" / f"{ch['season']}.json", ch)
    write_json(PUB_OUT / "champions.json", champions)

    # Public matchup JSON by season/week
    from collections import defaultdict
    by_sw = defaultdict(list)
    for g in all_games:
        by_sw[(g["season"], g["week"])].append(public_matchup(g))
    for (season, week), rows in by_sw.items():
        write_json(PUB_OUT / "matchups" / str(season) / f"week-{int(week):02d}.json", {
            "season": season,
            "week": week,
            "games": rows,
        })
    write_json(PUB_OUT / "matchups" / "index.json", [
        {
            "season": g["season"], "week": g["week"], "path": g["path"],
            "roster_a": g["roster_a"], "roster_b": g["roster_b"],
            "kind": g["kind"], "scored": g["scored"],
            "is_championship": g.get("is_championship"),
            "points_a": g.get("points_a"), "points_b": g.get("points_b"),
            "winner": g.get("winner"),
        }
        for g in all_games
    ])

    # Weekly files: add canonical paths
    for season, weekly in weekly_by_season.items():
        for w in weekly.get("weeks") or []:
            for g in w.get("games") or []:
                g["path"] = matchup_path(season, w["week"], g["roster_a"], g["roster_b"])
        write_json(PUB_OUT / "weekly" / f"{season}.json", weekly)

    # H2H games get paths; alltime rows get rivalry paths
    for g in h2h.get("games") or []:
        g["path"] = matchup_path(g["season"], g["week"], g["roster_a"], g["roster_b"])
    for row in h2h.get("alltime") or []:
        row["path"] = rivalry_path(row["roster_a"], row["roster_b"])
    write_json(PUB_OUT / "h2h.json", h2h)

    notables = notables_from_games(all_games)
    rec.update(notables)
    # highest_paired_week_score path
    hi = rec.get("highest_paired_week_score")
    if hi:
        # find the game that week involving this roster
        for g in all_games:
            if str(g["season"]) == str(hi["season"]) and g["week"] == hi["week"] and hi["roster_id"] in (g["roster_a"], g["roster_b"]):
                rec["highest_paired_week_score"]["path"] = g["path"]
                break
    write_json(PUB_OUT / "records.json", rec)

    used = collect_used_players(bundles, catalog)
    write_json(PUB_OUT / "players-used.json", used)

    print("Building player appearance histories")
    histories = collect_player_appearances(all_games, catalog, drafts, all_trades)
    # merge catalog-only used players so draft-only names stay consistent
    for pid, recp in histories.items():
        write_json(PUB_OUT / "players" / f"{pid}.json", recp)
    write_json(PUB_OUT / "players" / "index.json", [
        {
            "player_id": h["player_id"],
            "full_name": h["full_name"],
            "position": h["position"],
            "nfl_team": h["nfl_team"],
            "path": h["path"],
            "proven_appearance_count": h["proven_appearance_count"],
            "stats_are_partial": True,
            "completeness_status": h["completeness"]["status"],
        }
        for h in sorted(histories.values(), key=lambda x: (x["full_name"] or "").lower())
    ])
    print(f"Matchup pages data: {len(all_games)} games; player profiles: {len(histories)}")
    print("Enriching player career summaries")
    enrich_all_players(catalog)

    latest = bundles[-1]
    branding = apply_overrides(build_branding(latest, standings_by_season[latest["season"]], bundles))
    # public franchise export
    fr_pub = []
    for fr in branding["franchises"].values():
        fr_pub.append({k: fr[k] for k in fr if k != "sleeper_source_url" or True})
    fr_pub.sort(key=lambda x: x["roster_id"])
    write_json(PUB_OUT / "franchises.json", fr_pub)
    write_csv(PUB_OUT / "franchises.csv", fr_pub,
              ["roster_id", "display_name", "team_name", "monogram", "primary", "accent", "logo", "logo_source", "logo_temporary"])

    # current snapshot for the homepage
    last_ch = next((c for c in reversed(champions) if c["status"] == "complete"), None)
    snap = {
        "built_note": "Figures are copied from the Sleeper API; official standings PF is roster fpts.",
        "motto": MOTTO,
        "league_name": latest["league"].get("name"),
        "season": latest["season"],
        "status": latest["league"].get("status"),
        "league_id": latest["league_id"],
        "last_scored_leg": (latest["league"].get("settings") or {}).get("last_scored_leg"),
        "playoff_week_start": (latest["league"].get("settings") or {}).get("playoff_week_start"),
        "playoff_teams": (latest["league"].get("settings") or {}).get("playoff_teams"),
        "standings": standings_by_season[latest["season"]],
        "defending_champion": last_ch["champion"] if last_ch else None,
        "defending_champion_season": last_ch["season"] if last_ch else None,
        "current_playoff_bracket": champions[-1] if champions[-1]["provisional"] else None,
        "weekly": weekly_by_season[latest["season"]],
        "headlines_auto": [h for h in headlines_auto if h.get("week") == (latest["league"].get("settings") or {}).get("last_scored_leg")],
        "known_pf_warnings": [
            {"season": s, "roster_id": rid, "official_minus_weekly_sum": diff}
            for (s, rid), diff in KNOWN_PF_DIFFERENCES.items()
        ],
    }
    write_json(PUB_OUT / "current.json", snap)
    write_json(PUB_OUT / "headlines-auto.json", headlines_auto)

    from refresh_meta import write_refresh_meta
    print("Data refresh recorded:", write_refresh_meta(ARCHIVE)["display_toronto"])
    print("Public data written to", PUB_OUT)
    temps = [f for f in branding["franchises"].values() if f["logo_temporary"]]
    print("Temporary monogram franchises:", [(f["roster_id"], f["display_name"]) for f in temps])


def _approved_image_paths():
    lst = ROOT / "scripts" / "approved-images.txt"
    out = []
    for ln in lst.read_text().splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            out.append(ln)
    return out


def main():
    """Safe-by-default refresh entry (rc3).

    Every code path (pull_sleeper.py, the refresh workflow, or running this file on its own) now:
      1. snapshots the approved image files (scripts/approved-images.txt) and the committed branding;
      2. rebuilds the datasets (_build);
      3. restores every approved image byte-for-byte (a new Sleeper upload never replaces an approved
         logo; branding_sync records it as pending owner review instead);
      4. runs branding_sync against the snapshot baseline (keeps logo/colour overrides, locked
         emblems and the photo blocklist, with or without a git checkout);
      5. applies the public-data allowlists to data/raw and data/public (strips users' avatars
         and every other non-allowlisted personal field) before anything can be committed.
    """
    import tempfile
    sys.path.insert(0, str(ROOT / "scripts"))
    snap = {}
    import branding_lock
    for rel in sorted(set(_approved_image_paths()) | set(branding_lock.locked_files())):
        f = ROOT / rel
        if f.is_file():
            snap[rel] = f.read_bytes()
    brand = BRAND_OUT / "franchises.json"
    base_file = None
    if brand.exists():
        fd, base_file = tempfile.mkstemp(prefix="loef-branding-baseline-", suffix=".json")
        os.close(fd)
        Path(base_file).write_bytes(brand.read_bytes())
    try:
        _build()
        restored = 0
        for rel, data in snap.items():
            f = ROOT / rel
            if not f.is_file() or f.read_bytes() != data:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(data)
                restored += 1
        print(f"approved images: {len(snap)} protected, {restored} restored after rebuild")
        if base_file:
            (BRAND_OUT / "pending-logo-changes.json").unlink(missing_ok=True)
            import branding_sync
            argv = sys.argv
            sys.argv = ["branding_sync.py", "--baseline", base_file]
            try:
                if branding_sync.main() != 0:
                    raise SystemExit("branding_sync failed")
            finally:
                sys.argv = argv
        import public_allowlist
        if public_allowlist.main_apply() != 0:
            raise SystemExit("public allowlist failed")
        problems = branding_lock.check()
        if problems:
            raise SystemExit("branding lock violated by the refresh:\n  " + "\n  ".join(problems[:20]))
        print("branding lock: OK (logos, colours and league branding unchanged by this refresh)")
    finally:
        if base_file:
            Path(base_file).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
