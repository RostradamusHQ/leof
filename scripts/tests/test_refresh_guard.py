#!/usr/bin/env python3
"""Tests for scripts/refresh_guard.py: DST-safe Wednesday 10:00 Toronto window with delay tolerance,
ISO-week dedupe, and unique branch names. Includes a local git simulation (a bare repository in a temp
directory, no network) proving two same-day runs push distinct branches without colliding.
Run: python scripts/tests/test_refresh_guard.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from refresh_guard import branch_name, decide, iso_tag  # noqa: E402

results = []


def check(name, cond):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name)


def utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def main() -> int:
    # Winter (EST, UTC-5): 14:00 UTC = 09:00 -> skip; 15:00 UTC = 10:00 -> run
    check("winter 14:00Z (09:00 EST) skipped", not decide("schedule", utc("2026-12-16T14:00:00Z"))[0])
    check("winter 15:00Z (10:00 EST) accepted", decide("schedule", utc("2026-12-16T15:00:00Z"))[0])
    # Summer (EDT, UTC-4): 14:00 UTC = 10:00 -> run; 15:00 UTC = 11:00 -> accepted by window, removed by dedupe
    check("summer 14:00Z (10:00 EDT) accepted", decide("schedule", utc("2026-07-15T14:00:00Z"))[0])
    first = branch_name(utc("2026-07-15T14:02:00Z"), "111", "1")
    check("summer 15:00Z second cron skipped by ISO-week dedupe",
          not decide("schedule", utc("2026-07-15T15:01:00Z"), [first])[0])
    # Delays
    check("winter cron delayed 3h40 (13:40 EST) accepted", decide("schedule", utc("2026-12-16T18:40:00Z"))[0])
    check("delay past 14:00 Toronto skipped", not decide("schedule", utc("2026-12-16T19:05:00Z"))[0])
    check("Thursday skipped", not decide("schedule", utc("2026-12-17T15:00:00Z"))[0])
    # DST change weeks (2026: DST starts Sun Mar 8, ends Sun Nov 1)
    check("first Wednesday after DST start, 14:00Z = 10:00 EDT accepted", decide("schedule", utc("2026-03-11T14:00:00Z"))[0])
    check("first Wednesday after DST end, 15:00Z = 10:00 EST accepted", decide("schedule", utc("2026-11-04T15:00:00Z"))[0])
    check("first Wednesday after DST end, 14:00Z = 09:00 EST skipped", not decide("schedule", utc("2026-11-04T14:00:00Z"))[0])
    # Dedupe is per ISO week, not per day
    check("previous week's branch does not block", decide("schedule", utc("2026-12-16T15:00:00Z"),
          [branch_name(utc("2026-12-09T15:00:00Z"), "1", "1")])[0])
    check("manual run always proceeds (even with a same-week branch)", decide("workflow_dispatch", utc("2026-12-16T15:30:00Z"),
          [branch_name(utc("2026-12-16T15:00:00Z"), "1", "1")])[0])
    check("ISO tag", iso_tag(utc("2026-12-09T15:00:00Z")) == "2026W50")
    # Unique names
    a = branch_name(utc("2026-12-09T15:00:00Z"), "9001", "1")
    b = branch_name(utc("2026-12-09T19:30:00Z"), "9002", "1")
    c = branch_name(utc("2026-12-09T15:00:00Z"), "9001", "2")
    check("same day, different run ids -> different branches", a != b)
    check("re-run attempt -> different branch", a != c)
    check("branch format", a == "data/sleeper-refresh-2026-12-09-2026W50-r9001-a1")

    # Local git simulation: two same-day runs push to one remote without collision
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        g = lambda *args, cwd=None: subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
        g("init", "-q", "--bare", str(t / "remote.git"))
        ok = True
        for name, run in ((a, "9001"), (b, "9002")):
            w = t / ("w" + run)
            g("clone", "-q", str(t / "remote.git"), str(w))
            g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "base " + run, cwd=w)
            g("checkout", "-q", "-b", name, cwd=w)
            (w / "f.txt").write_text(run)
            g("add", "f.txt", cwd=w)
            g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "refresh " + run, cwd=w)
            r = g("push", "-q", "-u", "origin", name, cwd=w)
            ok = ok and r.returncode == 0
        heads = g("ls-remote", "--heads", str(t / "remote.git")).stdout
        check("git simulation: both same-day pushes succeeded", ok)
        check("git simulation: two distinct refresh branches on the remote", a in heads and b in heads)
        # old fixed-name scheme (rc2) would collide: second push of the same name is rejected as non-fast-forward
        old = "data/sleeper-refresh-2026-12-09"
        rs = []
        for run in ("9001", "9002"):
            w = t / ("w" + run)
            g("checkout", "-q", "-b", old, "HEAD~1", cwd=w)
            (w / "g.txt").write_text(run)
            g("add", "g.txt", cwd=w)
            g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "old " + run, cwd=w)
            rs.append(g("push", "-q", "origin", old, cwd=w).returncode)
        check("git simulation: rc2 date-only name collides on the second run (demonstrates the fix)", rs[0] == 0 and rs[1] != 0)

    print(f"refresh-guard tests: {sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
