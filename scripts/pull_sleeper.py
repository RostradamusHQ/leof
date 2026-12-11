#!/usr/bin/env python3
"""Refresh the local Sleeper dump and rebuild public datasets.

When SLEEPER_ARCHIVE points at an existing dump, this script only rebuilds
derived files (used for local development). When unset, it walks the public
API starting from CURRENT_LEAGUE_ID and writes a dump, then rebuilds.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURRENT_LEAGUE_ID = os.environ.get("SLEEPER_LEAGUE_ID", "1312484971373412352")
BASE = "https://api.sleeper.app/v1"


def get(path: str):
    url = BASE + path
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode())


def fetch_dump(dest: Path, league_id: str):
    dest.mkdir(parents=True, exist_ok=True)
    chain = []
    lid = league_id
    seen = set()
    while lid and lid not in seen and lid not in ("0", 0, "null"):
        seen.add(lid)
        league = get(f"/league/{lid}")
        (dest / f"league-{lid}.json").write_text(json.dumps(league, indent=2) + "\n")
        chain.append({
            "league_id": league.get("league_id"),
            "name": league.get("name"),
            "season": league.get("season"),
            "status": league.get("status"),
            "total_rosters": league.get("total_rosters"),
            "previous_league_id": league.get("previous_league_id"),
            "draft_id": league.get("draft_id"),
            "avatar": league.get("avatar"),
        })
        for kind, sub in (
            ("users", f"/league/{lid}/users"),
            ("rosters", f"/league/{lid}/rosters"),
            ("winners-bracket", f"/league/{lid}/winners_bracket"),
            ("losers-bracket", f"/league/{lid}/losers_bracket"),
            ("drafts", f"/league/{lid}/drafts"),
            ("traded-picks", f"/league/{lid}/traded_picks"),
        ):
            data = get(sub)
            (dest / f"{kind}-{lid}.json").write_text(json.dumps(data, indent=2) + "\n")
        drafts = get(f"/league/{lid}/drafts") or []
        for d in drafts:
            did = d["draft_id"]
            (dest / f"draft-{did}.json").write_text(json.dumps(get(f"/draft/{did}"), indent=2) + "\n")
            (dest / f"draft-picks-{did}.json").write_text(json.dumps(get(f"/draft/{did}/picks"), indent=2) + "\n")
        for week in range(0, 19):
            if week:
                (dest / f"matchups-w{week}-{lid}.json").write_text(
                    json.dumps(get(f"/league/{lid}/matchups/{week}"), indent=2) + "\n"
                )
            (dest / f"transactions-w{week}-{lid}.json").write_text(
                json.dumps(get(f"/league/{lid}/transactions/{week}"), indent=2) + "\n"
            )
        lid = league.get("previous_league_id")
    (dest / "season-chain.json").write_text(json.dumps(chain, indent=2) + "\n")
    from datetime import datetime, timezone
    (dest / "fetch-meta.json").write_text(json.dumps({"fetched_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")}) + "\n")
    # players catalog
    players = get("/players/nfl")
    ppath = Path(os.environ.get("SLEEPER_PLAYERS") or ROOT / ".cache" / "players-nfl.json")
    ppath.parent.mkdir(parents=True, exist_ok=True)
    ppath.write_text(json.dumps(players))
    os.environ["SLEEPER_PLAYERS"] = str(ppath)


def main():
    archive = os.environ.get("SLEEPER_ARCHIVE")
    if not archive:
        dest = ROOT / "tmp-sleeper-dump"
        print("Fetching Sleeper API into", dest)
        fetch_dump(dest, CURRENT_LEAGUE_ID)
        os.environ["SLEEPER_ARCHIVE"] = str(dest)
    else:
        print("Using existing archive", archive)
    # Rebuild derived datasets
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_data
    build_data.ARCHIVE = Path(os.environ["SLEEPER_ARCHIVE"])
    if os.environ.get("SLEEPER_PLAYERS"):
        build_data.PLAYERS_PATH = Path(os.environ["SLEEPER_PLAYERS"])
    build_data.main()
    # rc3: keep data/raw/fetch-meta.json in step with the archive that was just used (it was stale in rc2).
    meta = Path(os.environ["SLEEPER_ARCHIVE"]) / "fetch-meta.json"
    if meta.exists():
        (ROOT / "data" / "raw" / "fetch-meta.json").write_text(meta.read_text())
    # rc2: re-apply the explicit public-data allowlists to data/raw and data/public.
    import public_allowlist
    if public_allowlist.main_apply() != 0:
        raise SystemExit("public allowlist failed")


if __name__ == "__main__":
    main()
