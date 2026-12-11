"""Portable paths for the LOEF QA scripts.

All paths are derived from this file's location (scripts/qa/ -> repository root), so the scripts run
from any checkout. Override with environment variables:

  LEOF_ROOT        repository root (default: two levels above this file)
  LEOF_SITE        built site directory (default: <root>/_site)
  LEOF_RAW_DUMP    flat Sleeper dump in the pull_sleeper.py layout (files like users-<league_id>.json,
                   matchups-wNN-<league_id>.json, season-chain.json). Default: the repository's tmp-sleeper-dump folder
                   when it exists, otherwise a read-only view built from <root>/data/raw/<season>/.
  LEOF_QA_OUT      where result files are written (default: <root>/scripts/qa/results)
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("LEOF_ROOT") or Path(__file__).resolve().parents[2]).resolve()
SITE = Path(os.environ.get("LEOF_SITE") or ROOT / "_site").resolve()
PUBLIC = ROOT / "data" / "public"
RAW_REPO = ROOT / "data" / "raw"
OUT = Path(os.environ.get("LEOF_QA_OUT") or ROOT / "scripts" / "qa" / "results").resolve()


def _flat_view_from_repo_raw() -> Path:
    """Build a temporary flat dump (symlinks) from data/raw/<season>/ so flat-layout checks work."""
    view = Path(tempfile.gettempdir()) / "leof-qa-flat-dump"
    view.mkdir(parents=True, exist_ok=True)
    chain = []
    for sdir in sorted(p for p in RAW_REPO.iterdir() if p.is_dir() and p.name.isdigit()):
        lg = json.loads((sdir / "league.json").read_text())
        lid = lg["league_id"]
        chain.append({"season": sdir.name, "league_id": lid})
        for kind, name in (("league", "league"), ("users", "users"), ("rosters", "rosters"),
                           ("winners_bracket", "winners-bracket"), ("losers_bracket", "losers-bracket"),
                           ("traded_picks", "traded-picks")):
            src = sdir / f"{kind}.json"
            if src.exists():
                _link(src, view / f"{name}-{lid}.json")
        for sub, prefix in (("matchups", "matchups"), ("transactions", "transactions")):
            d = sdir / sub
            if d.exists():
                for f in d.glob("week-*.json"):
                    w = int(f.stem.split("-")[1])
                    _link(f, view / f"{prefix}-w{w}-{lid}.json")
    (view / "season-chain.json").write_text(json.dumps(chain))
    return view


def _link(src: Path, dst: Path) -> None:
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    dst.symlink_to(src.resolve())


def raw_dump() -> Path:
    env = os.environ.get("LEOF_RAW_DUMP")
    if env:
        return Path(env).resolve()
    d = ROOT / "tmp-sleeper-dump"
    if (d / "season-chain.json").exists():
        return d
    return _flat_view_from_repo_raw()


def completed_weeks(raw: Path | None = None) -> dict:
    """rc5 (SEN-LOEF-002): completed regular-season weeks per season, DERIVED from the data, never hard-coded.

    For each season in season-chain.json: regular weeks = settings.playoff_week_start - 1. A completed season covers
    all regular weeks; a season in progress covers weeks 1..min(last_scored_leg, regular weeks). A week only counts
    when its matchup file exists and has scored points, so coverage grows as Sleeper finalizes each week.
    """
    raw = Path(raw) if raw else raw_dump()
    chain = json.loads((raw / "season-chain.json").read_text())
    out = {}
    for c in chain:
        s, lid = str(c["season"]), c["league_id"]
        lg = json.loads((raw / f"league-{lid}.json").read_text())
        st = lg.get("settings") or {}
        reg = int(st["playoff_week_start"]) - 1
        last = reg if lg.get("status") == "complete" else min(int(st.get("last_scored_leg") or 0), reg)
        n = 0
        for w in range(1, last + 1):
            f = raw / f"matchups-w{w}-{lid}.json"
            if not f.exists() or not any((e.get("points") or 0) for e in json.loads(f.read_text())):
                break
            n = w
        out[s] = n
    return out


def regular_weeks(raw: Path | None = None) -> dict:
    """Regular-season length per season from league settings (playoff_week_start - 1)."""
    raw = Path(raw) if raw else raw_dump()
    chain = json.loads((raw / "season-chain.json").read_text())
    return {str(c["season"]): int((json.loads((raw / f"league-{c['league_id']}.json").read_text()).get("settings") or {})["playoff_week_start"]) - 1
            for c in chain}
