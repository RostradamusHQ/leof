#!/usr/bin/env python3
"""rc5 adapter for Sentinel's independent refresh harness (scripts/qa/sentinel/, unmodified).

Runs Sentinel's scenarios S10 and S09 on a temporary copy (the harness never modifies the repository) and checks
the results Sentinel's README expects after the corrections:
  S10 (SEN-LOEF-001): validate exits 0 after the 2026 season is marked complete.
  S09 (SEN-LOEF-002): all refresh steps pass, a week-14 page is built, and both developer accuracy suites
                      report rows for 2026 week 14.
Usage: python scripts/qa/sentinel_adapter.py   (needs SLEEPER_ARCHIVE or tmp-sleeper-dump, and the NFL player
catalogue: SLEEPER_PLAYERS or .cache/players-nfl.json; a temporary copy of the catalogue is used).
"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
arch = Path(os.environ.get("SLEEPER_ARCHIVE") or ROOT / "tmp-sleeper-dump")
players = Path(os.environ.get("SLEEPER_PLAYERS") or ROOT / ".cache/players-nfl.json")
tmp = Path(tempfile.mkdtemp(prefix="loef-sentinel-"))
pc = tmp / "players-nfl.json"
shutil.copy(players, pc)
out = tmp / "out"
r = subprocess.run([sys.executable, str(ROOT / "scripts/qa/sentinel/sentinel_refresh_tests.py"), "--repo", str(ROOT),
                    "--dump", str(arch), "--players", str(pc), "--out", str(out), "seasoncomplete", "week14"],
                   capture_output=True, text=True, timeout=1500)
print(r.stdout[-1500:])
fails = []
s10 = json.loads((out / "S10_validate_after_2026_season_completes.json").read_text())
print("S10 validate rc:", s10["validate_rc"])
if s10["validate_rc"] != 0:
    fails.append("S10 validate failed")
s09 = json.loads((out / "S09_week14_completes_dev_tests_do_not_expand.json").read_text())
if not s09.get("all_steps_passed"):
    fails.append("S09 refresh steps failed: %s" % (s09.get("first_failure") or {}).get("step"))
if not s09.get("week-14 page built"):
    fails.append("S09 week-14 page not built")
for s in ("accuracy_cards", "accuracy_story"):
    v = s09.get("dev " + s, "")
    m = re.search(r"rows mentioning 2026 week 14: (\d+)", v)
    print("S09", s, "->", v)
    if not m or int(m.group(1)) == 0 or not v.startswith("rc=0"):
        fails.append("S09 %s: no passing week-14 rows" % s)
shutil.rmtree(tmp, ignore_errors=True)
print("SENTINEL S10/S09: %s (%d failure(s)) %s" % ("PASS" if not fails else "FAIL", len(fails), "; ".join(fails)))
sys.exit(1 if fails else 0)
