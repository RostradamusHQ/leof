#!/usr/bin/env python3
"""rc5 (SEN-LOEF-001): validation when Sleeper marks the current season complete.

Run: python scripts/tests/test_season_complete.py   (exit 0 = all pass). Works on temporary copies only.
1. status -> complete: validate passes; the documented 2026 PF discrepancies (rosters 1, 2, 5) stay warnings.
2. status -> complete + an extra 0.30 on roster 3, week 1: validate FAILS (a new scoring error is not hidden).
3. status -> complete + roster 1's discrepancy changed (+0.10 more): validate FAILS (warnings are exact).
4. in progress + roster 3 changed: still only a warning (Sleeper may lag mid-season); documented behaviour.
5. the regular-season length comes from settings.playoff_week_start (no constant).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (("  -- " + detail) if detail and not cond else ""))


def copy() -> Path:
    t = Path(tempfile.mkdtemp(prefix="loef-season-complete-"))
    shutil.copytree(ROOT / "scripts", t / "scripts", ignore=shutil.ignore_patterns("__pycache__", "results", "node_modules"))
    shutil.copytree(ROOT / "data", t / "data")
    shutil.copytree(ROOT / "assets", t / "assets")
    return t


def validate(t: Path):
    r = subprocess.run([sys.executable, "scripts/validate.py"], cwd=t, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def edit(p: Path, fn):
    d = json.loads(p.read_text()); fn(d); p.write_text(json.dumps(d, indent=2) + "\n")


def bump(t, rid, amount, week=1):
    def f(ms):
        for m in ms:
            if m["roster_id"] == rid:
                m["points"] = round(m["points"] + amount, 2)
    edit(t / "data/raw/2026/matchups" / f"week-{week:02d}.json", f)


def complete(d):
    d["status"] = "complete"


def main() -> int:
    t = copy()
    try:
        lg = t / "data/raw/2026/league.json"
        edit(lg, complete)
        rc, out = validate(t)
        check("1 season complete: validate exits 0", rc == 0, out[-300:])
        check("1 the 3 documented discrepancies are warnings", out.count("known documented PF discrepancy") == 3, out[-300:])
        bump(t, 3, 0.30)
        rc, out = validate(t)
        check("2 complete + new error on roster 3: validate FAILS", rc != 0 and "roster 3" in out, out[-300:])
        bump(t, 3, -0.30)
        bump(t, 1, 0.10)
        rc, out = validate(t)
        check("3 complete + changed size of roster 1 discrepancy: validate FAILS", rc != 0 and "roster 1" in out, out[-300:])
        bump(t, 1, -0.10)
        edit(lg, lambda d: d.update(status="in_season"))
        bump(t, 3, 0.30)
        rc, out = validate(t)
        check("4 in progress + roster 3 change: warning only (documented)", rc == 0 and "undocumented difference" in out, out[-300:])
        bump(t, 3, -0.30)
        src = (ROOT / "scripts/validate.py").read_text()
        check("5 regular-season length from playoff_week_start", "regular_season_weeks(league)" in src and "end = 14" not in src)
    finally:
        shutil.rmtree(t, ignore_errors=True)
    failed = [n for n, ok in results if not ok]
    print(f"season-complete tests: {len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
