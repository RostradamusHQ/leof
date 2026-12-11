#!/usr/bin/env python3
"""Schedule guard and unique branch names for the Sleeper refresh workflow (rc3, directive t23u section 7).

GitHub cron is UTC only and scheduled runs can start late (often minutes, sometimes hours). The refresh
has two UTC crons (14:00 and 15:00 every Wednesday); this guard lets a scheduled run continue only when:

  * it is Wednesday in America/Toronto, and
  * the Toronto time is between 10:00 and 13:59 (the 10:00 target plus up to 4 hours of GitHub delay),
  * and no refresh branch exists yet for the same ISO week (dedupe; the second cron, or a late duplicate,
    then skips).

Manual runs (workflow_dispatch) always proceed (the dedupe is not applied to them).
Branch names are unique per run: data/sleeper-refresh-<YYYY-MM-DD>-<ISO year>W<ISO week>-r<run_id>-a<run_attempt>,
so two runs on the same day (or a re-run of the same run) can never collide.

CLI (used by .github/workflows/sleeper-refresh.yml):
  python scripts/refresh_guard.py --event "$EVENT_NAME" --run-id "$RUN_ID" --run-attempt "$RUN_ATTEMPT" \
      [--existing-branches FILE] [--now 2026-12-09T15:03:00Z]
Writes proceed=, branch=, iso_week=, reason= to $GITHUB_OUTPUT (or stdout).
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TORONTO = ZoneInfo("America/Toronto")
TARGET_HOUR = 10
TOLERANCE_HOURS = 4          # accept 10:00-13:59 Toronto
WEDNESDAY = 2                # Monday = 0
PREFIX = "data/sleeper-refresh-"


def iso_tag(now_utc: datetime) -> str:
    y, w, _ = now_utc.astimezone(TORONTO).isocalendar()
    return f"{y}W{w:02d}"


def branch_name(now_utc: datetime, run_id: str, run_attempt: str) -> str:
    local = now_utc.astimezone(TORONTO)
    return f"{PREFIX}{local:%Y-%m-%d}-{iso_tag(now_utc)}-r{run_id}-a{run_attempt}"


def decide(event: str, now_utc: datetime, existing: list[str] | None = None) -> tuple[bool, str]:
    if event != "schedule":
        return True, f"{event} run: no time window or dedupe applied"
    local = now_utc.astimezone(TORONTO)
    if local.weekday() != WEDNESDAY:
        return False, f"{local:%a %H:%M %Z} Toronto is not a Wednesday"
    if not (TARGET_HOUR <= local.hour < TARGET_HOUR + TOLERANCE_HOURS):
        return False, f"{local:%H:%M %Z} Toronto is outside the 10:00-13:59 window"
    tag = "-" + iso_tag(now_utc) + "-"
    dup = [b for b in (existing or []) if b.startswith(PREFIX) and tag in b]
    if dup:
        return False, f"ISO week {iso_tag(now_utc)} already refreshed ({dup[0]})"
    return True, f"scheduled run accepted at {local:%a %H:%M %Z} Toronto"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--run-attempt", required=True)
    ap.add_argument("--existing-branches", help="file with one remote branch name per line")
    ap.add_argument("--now", help="override the current time (ISO 8601, for tests)")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc)
    existing = []
    if a.existing_branches and os.path.exists(a.existing_branches):
        existing = [ln.strip().removeprefix("refs/heads/") for ln in open(a.existing_branches) if ln.strip()]
    ok, reason = decide(a.event, now, existing)
    out = {"proceed": "true" if ok else "false", "branch": branch_name(now, a.run_id, a.run_attempt),
           "iso_week": iso_tag(now), "reason": reason}
    gh = os.environ.get("GITHUB_OUTPUT")
    lines = "".join(f"{k}={v}\n" for k, v in out.items())
    if gh:
        with open(gh, "a") as fh:
            fh.write(lines)
    print(lines, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
