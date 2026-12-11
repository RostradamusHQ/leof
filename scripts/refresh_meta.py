#!/usr/bin/env python3
"""Record when the raw Sleeper data was actually fetched.

Source of truth, in order:
1. <archive>/fetch-meta.json written by pull_sleeper.fetch_dump at fetch time
   ({"fetched_at_utc": "..."}).
2. Otherwise the newest modification time of the archive's JSON files (the dump files
   are written the moment each API response arrives, so this is the fetch time).
Output: data/public/refresh.json with UTC and America/Toronto renderings.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "public" / "refresh.json"
TORONTO = ZoneInfo("America/Toronto")


def fetched_at(archive: Path):
    meta = archive / "fetch-meta.json"
    if meta.exists():
        raw = json.loads(meta.read_text())["fetched_at_utc"]
        return datetime.fromisoformat(raw.replace("Z", "+00:00")), "fetch-meta.json written at fetch time"
    files = [p for p in archive.rglob("*.json") if p.is_file()]
    if not files:
        raise SystemExit(f"no JSON files in {archive}")
    newest = max(p.stat().st_mtime for p in files)
    return datetime.fromtimestamp(newest, tz=timezone.utc), "newest file time in the raw Sleeper dump (written as each API response arrived)"


def write_refresh_meta(archive: Path | None = None) -> dict:
    archive = Path(archive or os.environ.get("SLEEPER_ARCHIVE") or Path(__file__).resolve().parents[1] / "tmp-sleeper-dump")
    when, source = fetched_at(archive)
    when = when.replace(microsecond=0)
    local = when.astimezone(TORONTO)
    rec = {
        "fetched_at_utc": when.isoformat().replace("+00:00", "Z"),
        "display_toronto": local.strftime("%b %-d, %Y, %-I:%M %p ") + local.tzname(),
        "tz": "America/Toronto",
        "source": source,
    }
    OUT.write_text(json.dumps(rec, indent=2) + "\n")
    return rec


if __name__ == "__main__":
    print(write_refresh_meta())
