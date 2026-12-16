#!/usr/bin/env python3
"""Render the static LOEF archive into _site/."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from leofdata import load_json, rivalry_path
from season_names import name_for, season_name_map
from rivalry_stats import compute_rivalry_stats  # noqa: E402

PUB = ROOT / "data" / "public"
BRAND = ROOT / "data" / "branding" / "franchises.json"
TEMPLATES = ROOT / "templates"
OUT = Path(os.environ["SITE_OUT"]).resolve() if os.environ.get("SITE_OUT") else ROOT / "_site"
MOTTO = "Championships Are Won. Legacies Are Built."


def base_path() -> str:
    raw = os.environ.get("SITE_BASE_PATH", "/")
    if not raw.endswith("/"):
        raw += "/"
    return raw


def fr_map(branding):
    return {int(k): v for k, v in branding["franchises"].items()}


def copy_assets(base_out: Path):
    for rel in ("assets", "data"):
        src, dest = ROOT / rel, base_out / rel
        if dest.exists():
            shutil.rmtree(dest)
        if src.exists():
            # rc2: data/raw (the allowlisted Sleeper archive) is a build input only and is never published.
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".DS_Store", "__pycache__", "raw", "logo-blocklist.json", "branding-lock.json", "pending-logo-changes.json") if rel == "data"
                            else shutil.ignore_patterns(".DS_Store", "__pycache__"))


_TABLE_RE = re.compile(r'(<table class="data[^"]*"[^>]*>.*?</table>)', re.S)


def wrap_tables(html: str) -> str:
    """Global: every data table gets a horizontally scrollable wrapper (mobile)."""
    if "table-wrap" in html and "<table class=\"data" not in html:
        return html
    def _w(m):
        return '<div class="table-wrap" tabindex="0">' + m.group(1) + "</div>"
    # skip tables already wrapped by a component
    out, last = [], 0
    for m in _TABLE_RE.finditer(html):
        before = html[last:m.start()]
        already = before.rstrip().endswith('<div class="table-wrap" tabindex="0">') or before.rstrip().endswith('<div class="table-wrap">')
        out.append(before)
        out.append(m.group(1) if already else _w(m))
        last = m.end()
    out.append(html[last:])
    return "".join(out)


def public_notes(notes):
    """Drop restated notes so the expandable data notes do not repeat themselves."""
    skip = ("A week is listed only when", "Name, position and NFL team come", "Ownership and statistics below",
            "Where a figure cannot be proven", "NFL name, position and team are from")
    seen, out = set(), []
    for n in notes or []:
        if n.startswith(skip) or n in seen:
            continue
        seen.add(n)
        out.append(n)
    return out


def write(path: Path, html: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".html":
        html = wrap_tables(html)
    path.write_text(html, encoding="utf-8")


def bracket_preview(champions, franchises, standings):
    current = next((c for c in champions if c.get("provisional")), None)
    if not current:
        return None
    byes = []
    round1 = []
    names = {r["roster_id"]: (r.get("team_name") or r.get("display_name")) for r in standings}
    for g in current.get("winners_bracket") or []:
        if g.get("r") == 2 and g.get("t1") and not g.get("t2"):
            byes.append(names[g['t1']])
        if g.get("r") == 1 and g.get("t1") and g.get("t2"):
            round1.append(
                f"{names.get(g['t1'], g['t1'])} vs {names.get(g['t2'], g['t2'])}"
            )
    return {"byes": byes, "round1": round1}


def week_games(season, week):
    """Games for one week from the published matchup file, in Sleeper matchup_id order."""
    wp = PUB / "matchups" / str(season) / f"week-{int(week):02d}.json"
    if not wp.exists():
        return []
    return sorted(load_json(wp).get("games") or [], key=lambda g: (g.get("matchup_id") or 0, g["roster_a"]))


def is_final_game(g) -> bool:
    """False for games of the in-progress season after its last officially scored week (live/partial scores)."""
    if IN_PROGRESS_LIMIT is None:
        return True
    season, last = IN_PROGRESS_LIMIT
    return not (str(g.get("season")) == season and int(g.get("week") or 0) > last)


IN_PROGRESS_LIMIT = None


def scored_weeks(season):
    out = []
    for wp in sorted((PUB / "matchups" / str(season)).glob("week-*.json")):
        wk = int(wp.stem.split("-")[1])
        gs = week_games(season, wk)
        if gs and any(g.get("scored") and (g.get("winner") or g["points_a"] or g["points_b"]) for g in gs):
            out.append(wk)
    return out


def display_case(value):
    """Apply historical capitalization only to rendered labels."""
    if isinstance(value, str) and 'amygedden' in value:
        return re.sub(r'\bamygedden\b', 'Amygedden', value)
    return value


def build_search(ctx, franchise_list, seasons, champions, records, trades, drafts, h2h):
    """Static client-side search index. Compact keys: t=type, n=name, u=url, x=extra, k=keywords."""
    items = []
    def add(t, n, u, x="", k=""):
        items.append({"t": t, "n": display_case(n), "u": u, **({"x": display_case(x)} if x else {}), **({"k": display_case(k)} if k else {})})
    add("Page", "The Chronicles · The Reckoning of the Twelve Houses", "recaps.html", "2026 season review and playoff preview", "recap chronicle pdf")
    add("Franchise", "Manager directory", "managers.html", "Current and former managers", "owners co-commissioners")
    add("Franchise", "Amy · amygedden", "franchises/4.html#name-history", "Former manager · 2023–2025")
    for fr in franchise_list:
        names = {fr.get("team_name") or "", fr.get("display_name") or ""}
        names |= {h.get("team_name") or "" for h in fr.get("history") or []}
        names |= {h.get("display_name") or "" for h in fr.get("history") or []}
        if fr.get("manager"):
            label = fr.get("team_name") or fr["display_name"]
            add("Franchise", f"{fr['manager']} · {label}", f"franchises/{fr['roster_id']}.html#name-history",
                "Manager · " + fr["display_name"])
        names.discard("")
        add("Franchise", fr.get("team_name") or fr["display_name"], f"franchises/{fr['roster_id']}.html", f"Manager {fr.get('manager') or fr['display_name']}", " ".join(sorted(names)))
    for c in champions:
        if c.get("status") == "complete" and c.get("champion"):
            ch = c["champion"]
            add("Championship", f"{c['season']} champion: {ch.get('team_name') or ch['display_name']}", f"championships.html#season-{c['season']}", f"over {(c.get('runner_up') or {}).get('team_name') or ''}", "title trophy bracket")
            if c.get("championship_matchup_path"):
                add("Box score", f"{c['season']} championship game", c["championship_matchup_path"], "Winners-bracket final")
    for s in seasons:
        add("Season", f"{s['season']} Weekly Honours", f"honours/{s['season']}.html", "Podiums and median records", "medals weekly honours median")
        add("Season", f"{s['season']} season", f"seasons/{s['season']}.html", str(s.get("status", "")).replace("_", " "), "standings playoffs")
    for d in drafts:
        add("Draft", f"{d['season']} draft", f"drafts/{d['season']}.html", f"{d.get('rounds')} rounds")
    rec_links = []
    for key, label in (("closest_game", "Closest game"), ("highest_combined_game", "Highest combined score"), ("highest_individual_score", "Highest team score in one game")):
        g = records.get(key)
        if g and g.get("path"):
            rec_links.append((label, g["path"], g))
    for label, path, g in rec_links:
        add("Record", label, path, f"{g.get('season')} week {g.get('week')}", "record notable")
    add("Record", "All-time records", "records.html", "career records and notable games", "record")
    add("Record", "Player scoring leaders", "players/leaders.html", "career and season points", "record leaders")
    for row in h2h.get("alltime") or []:
        a, b = row.get("team_a") or row["display_a"], row.get("team_b") or row["display_b"]
        add("Rivalry", f"{a} vs {b}", row.get("path") or f"rivalries/{row['roster_a']}-vs-{row['roster_b']}.html", f"{row['wins_a']}–{row['wins_b']} regular season", f"{row['display_a']} {row['display_b']}")
    for tr in trades:
        who = " / ".join(p["display_name"] for p in tr.get("parties") or [])
        assets = "; ".join(a.get("player_name") or "" for a in tr.get("assets") or [] if a.get("kind") == "player")
        add("Trade", f"{tr['season']} week {tr['week']} trade", f"trades/{tr['transaction_id']}.html", who, assets)
    mi = PUB / "matchups" / "index.json"
    if mi.exists():
        names = {fr["roster_id"]: (fr.get("team_name") or fr["display_name"]) for fr in franchise_list}
        for it in load_json(mi):
            add("Box score", f"{it['season']} week {it['week']}: {names.get(it['roster_a'], it['roster_a'])} vs {names.get(it['roster_b'], it['roster_b'])}" if "roster_a" in it else f"{it['season']} week {it['week']} box score", it["path"], f"{it['points_a']:.2f}–{it['points_b']:.2f}" + (" · Championship" if it.get("is_championship") else ""), "")
    for s in seasons:
        for wk in scored_weeks(s["season"]):
            add("Week", f"{s['season']} week {wk} results", f"seasons/{s['season']}/week-{wk}.html", "scoreboard", "results scoreboard")
    pidx = PUB / "players" / "index.json"
    if pidx.exists():
        for p in load_json(pidx):
            add("Player", p["full_name"], p["path"], " · ".join(x for x in (p.get("position"), p.get("nfl_team")) if x))
    for label, url in (("Rules and settings", "rules.html"), ("Championship history", "championships.html"), ("Trades", "trades.html"), ("Rivalries", "rivalries.html"), ("Data downloads", "data/index.html")):
        add("Page", label, url)
    out = OUT / "assets" / "search-index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    out.write_text(raw, encoding="utf-8")
    return len(items), len(raw.encode("utf-8"))


from managers import attach_managers, identity_helpers
from opposition import enrich
from honours import read_season, summarize

def main():
    base = base_path()
    env = Environment(finalize=display_case, loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    env.filters["public_notes"] = public_notes
    current = load_json(PUB / "current.json")
    enrich(current["standings"], current, PUB)
    champions = load_json(PUB / "champions.json")
    seasons = load_json(PUB / "seasons.json")
    records = load_json(PUB / "records.json")
    branding = load_json(BRAND)
    franchises = fr_map(branding)
    directory = attach_managers(franchises)
    env.globals.update(identity_helpers(franchises))
    from league_views import careers, opening_override, steals
    records["career"] = careers(records["career"], current)
    franchise_list = [franchises[r["roster_id"]] for r in records["career"]]
    h2h = load_json(PUB / "h2h.json")
    trades = load_json(PUB / "trades" / "all.json")
    drafts = []
    for s in seasons:
        p = PUB / "drafts" / f"{s['season']}.json"
        if p.exists():
            drafts.append(load_json(p))

    league_name = (current.get("league_name") or "The League of Extraordinary Footballers").rstrip()
    in_season = current.get("status") == "in_season"
    global IN_PROGRESS_LIMIT
    if in_season:
        IN_PROGRESS_LIMIT = (str(current["season"]), int(current.get("last_scored_leg") or 0))
    mi = PUB / "matchups" / "index.json"
    ctx = {
        "n_games": len(load_json(mi)) if mi.exists() else 0,
        "n_players": len(load_json(PUB / "players" / "index.json")) if (PUB / "players" / "index.json").exists() else 0,
        "n_titles": sum(1 for c in champions if c.get("status") == "complete"),
        "n_seasons": len(seasons),
        "n_trades": len(trades),
        "base": base,
        "abs_base": base,
        "motto": MOTTO,
        "league_name": league_name,
        "current": current,
        "in_season": in_season,
        "franchises": franchises,
        "franchise_list": franchise_list,
        "champions": champions,
        "records": records,
        "bracket_preview": bracket_preview(champions, franchises, current.get("standings") or []),
        "latest_games": [],
    }
    rp = PUB / "refresh.json"
    ctx["refresh"] = load_json(rp) if rp.exists() else None
    if in_season:
        from storylines import build_storylines
        names = {r["roster_id"]: (r.get("team_name") or r.get("display_name")) for r in current.get("standings") or []}
        ctx["storylines"] = build_storylines(str(current["season"]), PUB, ROOT / "data" / "raw",
                                             int(current["last_scored_leg"]), int(current.get("playoff_teams") or 6), names)
    else:
        ctx["storylines"] = None
    # Per-season weekly highlights (regular-season weeks only; Playoff Watch only for the in-progress season)
    from storylines import build_storylines as _bs
    ctx["story_by_season"] = {}
    for s in seasons:
        sid = str(s["season"])
        if in_season and sid == str(current["season"]):
            ctx["story_by_season"][sid] = ctx["storylines"]
            continue
        ctx["story_by_season"][sid] = _bs(sid, PUB, ROOT / "data" / "raw", 14, int(s.get("playoff_teams") or 6), {}, watch=False)
    ctx["career_by_id"] = {r["roster_id"]: r for r in records.get("career") or []}
    weekly = current.get("weekly") or {}
    last = current.get("last_scored_leg")
    if in_season:
        ctx["latest_games"] = [g for g in week_games(current["season"], last) if g.get("scored")]
        ctx["nav_season"] = str(current["season"])
        ctx["nav_week_path"] = f"seasons/{current['season']}/week-{int(last)}.html"
    else:
        ctx["nav_season"] = str(seasons[-1]["season"])
        ctx["nav_week_path"] = None

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    copy_assets(OUT)

    def render(name, dest, **extra):
        html = env.get_template(name).render(**ctx, **extra)
        write(OUT / dest, html)

    defending_champ_path = None
    if current.get("defending_champion_season"):
        ch_def = next((c for c in champions if str(c["season"]) == str(current["defending_champion_season"])), None)
        if ch_def:
            defending_champ_path = ch_def.get("championship_matchup_path")
    ctx["defending_champ_path"] = defending_champ_path

    import hashlib
    ctx["update_id"] = hashlib.sha256((TEMPLATES / "updates.html").read_bytes()).hexdigest()[:12]
    render("feedback.html", "feedback.html", page_title="Feedback and logos", lede="Send a note to Chad or Orien")
    render("updates.html", "updates.html", page_title="What’s New", lede="Website changes and new features")
    periods = [str(s["season"]) for s in reversed(seasons)] + ["all"]
    history = []
    for season_info in seasons:
        names, entries = read_season(PUB, season_info)
        history.extend(entries)
        year = str(season_info["season"])
        render("honours.html", f"honours/{year}.html", page_title=f"{year} Weekly Honours",
               lede="Podium finishes and records against the median", rows=summarize(names, entries),
               period=year, periods=periods)
    render("honours.html", "honours/all.html", page_title="All-time Weekly Honours",
           lede="Every regular season on Sleeper", rows=summarize(names, history),
           period="all", periods=periods)
    season_outcomes = {}
    for c in champions:
        if c.get("status") != "complete":
            continue
        d = {}
        for g in c.get("winners_bracket") or []:
            for k in ("t1", "t2"):
                if g.get(k):
                    d[g[k]] = "playoff"
        d[c["champion_roster_id"]] = "champ"
        d[c["runner_up_roster_id"]] = "runner"
        if c.get("third_place_roster_id"):
            d[c["third_place_roster_id"]] = "third"
        season_outcomes[str(c["season"])] = d
    ctx["season_outcomes"] = season_outcomes
    render("index.html", "index.html")
    render("championships.html", "championships.html", page_title="Championship history",
           lede="How each Sleeper-era title was won: playoff trees built from the winners bracket and official week 15–17 scores.")
    render("seasons.html", "seasons/index.html", page_title="Seasons", lede="Every Sleeper season on record.")
    for s in seasons:
        st = load_json(PUB / "standings" / f"{s['season']}.json")
        enrich(st, s, PUB)
        holders = {}
        if s["status"] != "complete":
            picks = load_json(ROOT / "data" / "raw" / str(s["season"]) / "traded_picks.json")
            names = {row["roster_id"]: row["team_name"] or row["display_name"] for row in st}
            holders = {p["roster_id"]: names[p["owner_id"]] for p in picks
                       if int(p["season"]) == int(s["season"]) + 1 and p["round"] == 1
                       and p["owner_id"] != p["roster_id"]}
        ch = next((c for c in champions if c["season"] == s["season"]), None)
        weekly = load_json(PUB / "weekly" / f"{s['season']}.json") if (PUB / "weekly" / f"{s['season']}.json").exists() else None
        sid = str(s["season"])
        wlist = scored_weeks(sid)
        idx = [str(x["season"]) for x in seasons].index(sid)
        champ_week = None
        wk_items = []
        for wk in wlist:
            gs = week_games(sid, wk)
            kind = "playoff" if any(g.get("kind") == "playoff" for g in gs) else "regular"
            title = any(g.get("is_championship") for g in gs)
            wk_items.append({"week": wk, "kind": kind, "title": title, "n": len([g for g in gs if g.get("scored")])})
        latest_wk = wlist[-1] if wlist else None
        render("season.html", f"seasons/{s['season']}.html",
               week_items=wk_items, latest_wk=latest_wk,
               season_games=[g for g in week_games(sid, latest_wk) if g.get("scored")] if latest_wk else [],
               prev_season=(str(seasons[idx - 1]["season"]) if idx > 0 else None),
               next_season=(str(seasons[idx + 1]["season"]) if idx + 1 < len(seasons) else None),
               latest_story=next((w for w in ((ctx["story_by_season"].get(sid) or {}).get("weeks") or []) if w["week"] == latest_wk), None),
               page_title=f"{s['season']} season", lede=None, season=s, standings=st, custom_opening=opening_override(ch), pick_holders=holders, champion=ch, weekly=weekly,
               story=ctx["story_by_season"].get(str(s["season"])),
               outcomes=season_outcomes.get(str(s["season"])))
    # Week pages: one scoreboard page per scored week, with prev/next week navigation
    for s in seasons:
        sid = str(s["season"])
        wlist = scored_weeks(sid)
        story = ctx["story_by_season"].get(sid) or {}
        story_by_wk = {w["week"]: w for w in story.get("weeks") or []}
        for i, wk in enumerate(wlist):
            gs = [g for g in week_games(sid, wk) if g.get("scored")]
            render("week.html", f"seasons/{sid}/week-{wk}.html",
                   page_title=f"{sid} week {wk}", lede=None, season=s, week=wk, games=gs,
                   is_playoff=any(g.get("kind") == "playoff" for g in gs),
                   has_title=any(g.get("is_championship") for g in gs),
                   story_week=story_by_wk.get(wk), story_method=story.get("method"),
                   is_current=bool(in_season and sid == str(current["season"])),
                   prev_week=(wlist[i - 1] if i > 0 else None), next_week=(wlist[i + 1] if i + 1 < len(wlist) else None),
                   all_weeks=wlist)
    render("managers.html", "managers.html", page_title="Manager directory",
           lede="The Extraordinary Gentlemen", directory=directory)
    render("franchises.html", "franchises/index.html", page_title="Franchises",
           lede="Follow each franchise through team names, ownership changes and championships.")

    career = {r["roster_id"]: r for r in records.get("career") or []}
    # draft picks by roster
    picks_by = {r: [] for r in franchises}
    for d in drafts:
        for p in d.get("picks") or []:
            picks_by.setdefault(p["roster_id"], []).append({**p, "season": d["season"]})
    for fr in franchise_list:
        rid = fr["roster_id"]
        h2h_rows = []
        for row in h2h.get("alltime") or []:
            if row["roster_a"] == rid:
                h2h_rows.append({"opp_id": row["roster_b"], "opp_name": row["display_b"], "wins": row["wins_a"], "losses": row["wins_b"], "ties": row["ties"]})
            elif row["roster_b"] == rid:
                h2h_rows.append({"opp_id": row["roster_a"], "opp_name": row["display_a"], "wins": row["wins_b"], "losses": row["wins_a"], "ties": row["ties"]})
        h2h_rows.sort(key=lambda x: (-x["wins"], -x["losses"]))
        fr_trades = [t for t in trades if rid in (t.get("roster_ids") or [])]
        season_rows = []
        for h in fr.get("history") or []:
            oc = season_outcomes.get(str(h["season"]), {}).get(rid)
            season_rows.append({**h, "outcome": oc})
        form = []
        for g in sorted(h2h.get("games") or [], key=lambda g: (g["season"], g["week"])):
            if rid not in (g["roster_a"], g["roster_b"]) or (not g.get("winner") and not (g["points_a"] + g["points_b"])) or not is_final_game(g):
                continue
            mine, theirs = (g["points_a"], g["points_b"]) if g["roster_a"] == rid else (g["points_b"], g["points_a"])
            opp = g["roster_b"] if g["roster_a"] == rid else g["roster_a"]
            res = "T" if g.get("winner") is None else ("W" if g["winner"] == rid else "L")
            form.append({"res": res, "season": g["season"], "week": g["week"], "kind": g["kind"], "mine": mine, "theirs": theirs, "opp": opp, "path": g["path"]})
        _ids = [f["roster_id"] for f in franchise_list]
        _i = _ids.index(rid)
        render("franchise.html", f"franchises/{rid}.html",
               prev_fr=(franchises[_ids[_i - 1]] if _i > 0 else None), next_fr=(franchises[_ids[_i + 1]] if _i + 1 < len(_ids) else None),
               fr=fr, career=career.get(rid), h2h_rows=h2h_rows, season_rows=season_rows, form=form[-10:],
               draft_picks=picks_by.get(rid) or [], trades=fr_trades)

    render("rivalries.html", "rivalries.html", page_title="Rivalries", lede=None, h2h=h2h.get("alltime") or [])
    games_by_pair = {}
    champ_paths = {c.get("championship_matchup_path") for c in champions if c.get("championship_matchup_path")}
    for g in h2h.get("games") or []:
        key = tuple(sorted((g["roster_a"], g["roster_b"])))
        games_by_pair.setdefault(key, []).append(g)
    for row in h2h.get("alltime") or []:
        key = tuple(sorted((row["roster_a"], row["roster_b"])))
        # only played games: scheduled-but-unplayed weeks (0-0, no winner) have no box score
        meetings = [g for g in (games_by_pair.get(key) or []) if (g.get("winner") or g["points_a"] or g["points_b"]) and is_final_game(g)]
        # attach championship flag from path
        for g in meetings:
            g["is_championship"] = g.get("path") in champ_paths
        # season-specific names for every meeting (Sleeper users file of that season)
        for g in meetings:
            for side in ("a", "b"):
                nm, fb = name_for(g["season"], g["roster_" + side])
                g["team_" + side] = nm
                g["name_fallback_" + side] = fb
                g["display_" + side] = season_name_map().get((str(g["season"]), int(g["roster_" + side])), (None, None))[1]
        rivalry_stats = compute_rivalry_stats(meetings, row)
        regular = [g for g in meetings if g.get("kind") == "regular"]
        playoff = [g for g in meetings if g.get("kind") == "playoff"]
        regular.sort(key=lambda x: (int(x["season"]), int(x["week"])))
        playoff.sort(key=lambda x: (int(x["season"]), int(x["week"])))
        render(
            "rivalry.html",
            rivalry_path(row["roster_a"], row["roster_b"]),
            page_title=f"{row.get('team_a') or row['display_a']} vs {row.get('team_b') or row['display_b']}",
            lede=None,
            pair=row,
            rstats=rivalry_stats,
            meetings=[
                ("regular", "Regular season", regular),
                ("playoff", "Playoffs", playoff),
            ],
        )
    render("records.html", "records.html", page_title="All-time records", lede=None)
    render("drafts.html", "drafts/index.html", page_title="Drafts", lede="Every Sleeper draft on file, with player names from the NFL player catalog.", drafts=drafts)
    for d in drafts:
        _di = drafts.index(d)
        render("draft.html", f"drafts/{d['season']}.html", page_title=f"{d['season']} draft", lede=None, draft=d, steals=steals(d, PUB, current),
               prev_draft=(drafts[_di - 1]["season"] if _di > 0 else None), next_draft=(drafts[_di + 1]["season"] if _di + 1 < len(drafts) else None))
    render("trades.html", "trades.html", page_title="Completed trades", lede=None, trades=trades,
           trade_seasons=sorted({t["season"] for t in trades}, reverse=True))
    for ti, tr in enumerate(trades):
        render("trade.html", f"trades/{tr['transaction_id']}.html",
               page_title=f"Trade {tr['season']} week {tr['week']}", lede=None, trade=tr,
               prev_trade=(trades[ti - 1] if ti > 0 else None), next_trade=(trades[ti + 1] if ti + 1 < len(trades) else None))

    latest_settings = seasons[-1] if seasons else {}
    sett = latest_settings.get("settings") or {}
    positions = latest_settings.get("roster_positions") or []
    scoring = latest_settings.get("scoring_settings") or {}
    from collections import Counter
    counts = Counter(positions)
    lineup = ", ".join(f"{n} {p}" if n > 1 else p for p, n in counts.items() if p != "BN")
    rules_settings = {
        "total_rosters": latest_settings.get("total_rosters"),
        "type": sett.get("type"),
        "lineup": lineup,
        "bench": counts.get("BN", 0),
        "taxi_slots": sett.get("taxi_slots"),
        "taxi_years": sett.get("taxi_years"),
        "taxi_deadline": sett.get("taxi_deadline"),
        "reserve_slots": sett.get("reserve_slots"),
        "playoff_teams": sett.get("playoff_teams"),
        "playoff_week_start": sett.get("playoff_week_start"),
        "waiver_type": sett.get("waiver_type"),
        "waiver_budget": sett.get("waiver_budget"),
        "trade_deadline": sett.get("trade_deadline"),
        "kr_yd": scoring.get("kr_yd"),
        "pr_yd": scoring.get("pr_yd"),
    }
    render("rules.html", "rules.html", page_title="Rules and settings", lede=None, settings=rules_settings)
    render("data.html", "data/index.html", page_title="Data & downloads", lede=None)
    render("chronicle.html", "recaps.html", page_title="The Chronicles", lede=None)
    for title, dest, path in (
        ("Power rankings", "power-rankings.html", "content/power-rankings.md"),
        ("Announcements", "announcements.html", "content/announcements.md"),
    ):
        render("placeholder.html", dest, page_title=title, lede=None, content_path=path)

    # Matchup pages
    index_path = PUB / "matchups" / "index.json"
    n_matchups = 0
    if index_path.exists():
        weeks_loaded = {}
        for item in load_json(index_path):
            key = (str(item["season"]), int(item["week"]))
            if key not in weeks_loaded:
                wp = PUB / "matchups" / str(item["season"]) / f"week-{int(item['week']):02d}.json"
                weeks_loaded[key] = {g["path"]: g for g in (load_json(wp).get("games") or [])} if wp.exists() else {}
            game = weeks_loaded[key].get(item["path"])
            if not game:
                continue
            _order = [g["path"] for g in week_games(item["season"], item["week"])]
            _gi = _order.index(game["path"]) if game["path"] in _order else -1
            _wl = scored_weeks(item["season"])
            render(
                "matchup.html",
                item["path"],
                game=game,
                prev_game=(_order[_gi - 1] if _gi > 0 else None), next_game=(_order[_gi + 1] if 0 <= _gi + 1 < len(_order) else None),
                game_pos=(_gi + 1, len(_order)),
                week_in_list=(int(item["week"]) in _wl),
                rivalry_path=rivalry_path(game["roster_a"], game["roster_b"]),
            )
            n_matchups += 1

    # Player profiles
    pindex = PUB / "players" / "index.json"
    n_players = 0
    if pindex.exists():
        plist = load_json(pindex)
        render("players.html", "players/index.html", page_title="Players", lede=None, players=plist,
               positions=sorted({p.get("position") for p in plist if p.get("position")}))
        lp = PUB / "players" / "leaders.json"
        if lp.exists():
            render("leaders.html", "players/leaders.html", page_title="Player scoring leaders", lede=None, leaders=load_json(lp))
        for row in plist:
            src = PUB / "players" / f"{row['player_id']}.json"
            if not src.exists():
                continue
            rec = load_json(src)
            render("player.html", f"players/{row['player_id']}.html",
                   page_title=rec.get("full_name") or f"Player {row['player_id']}",
                   lede=None, player=rec)
            n_players += 1

    n_idx = build_search(ctx, franchise_list, seasons, champions, records, trades, drafts, h2h)
    render("search.html", "search.html", page_title="Search", lede="Find players, franchises and historical records.")
    print(f"Search index: {n_idx[0]} entries, {n_idx[1]:,} bytes")
    print(f"Wrote site to {OUT} with base path {base!r} ({n_matchups} matchups, {n_players} player pages)")


if __name__ == "__main__":
    main()
