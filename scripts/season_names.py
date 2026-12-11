"""Season-specific franchise names.

Sleeper keeps one users file per season league; each user's metadata.team_name is the team
name as used in THAT season. We read the published per-season standings, which are built
from those files (whitespace-normalised, nothing else changed).

name_for(season, roster_id) -> (name, is_fallback)
  is_fallback is True when that season has no team name and the manager display name is shown.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "data" / "public"
_cache: dict = {}


def season_name_map() -> dict:
    """{(season, roster_id): (team_name|None, display_name)}"""
    if _cache:
        return _cache
    for p in sorted((PUB / "standings").glob("*.json")):
        st = json.loads(p.read_text())
        rows = st if isinstance(st, list) else st.get("standings", [])
        for r in rows:
            _cache[(str(r.get("season") or p.stem), int(r["roster_id"]))] = (r.get("team_name") or None, r.get("display_name"))
    return _cache


def name_for(season, roster_id):
    tn, dn = season_name_map().get((str(season), int(roster_id)), (None, None))
    if tn:
        return tn, False
    return (dn or f"Franchise {roster_id}"), True
