#!/usr/bin/env python3
"""Exit-code honesty check (rc3): plant one failure per check in a COPY of the built site and require
run_all's own step runner to report FAIL for each. Usage: python scripts/qa/plant_failures.py <built site, base />"""
import os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
QA = Path(__file__).resolve().parent
os.environ.setdefault("LEOF_QA_OUT", tempfile.mkdtemp(prefix="loef-plant-out-"))
sys.path.insert(0, str(QA))
import run_all  # noqa: E402

SITE = Path(sys.argv[1]).resolve()
PY = sys.executable


def inject(f, pat, add, after=True):
    t = f.read_text(); m = re.search(pat, t); assert m, (f, pat)
    i = m.end() if after else m.start(); f.write_text(t[:i] + add + t[i:])


PLANTS = [
    ("links", "py", lambda s: (s / "seasons" / "2026.html").unlink(), [PY, str(QA.parent / "check_links.py"), "{site}", "/"]),
    ("acronym", "py", lambda s: inject(s / "index.html", r"<main[^>]*>", "<p>" + "LE" + "OF" + "</p>"), [PY, str(QA / "acronym_check.py"), "--site", "{site}"]),
    ("overflow", "node", lambda s: inject(s / "index.html", r"<main[^>]*>", '<div style="width:3000px;height:2px"></div>'), ["node", "overflow.js", "{origin}"]),
    ("axe", "node", lambda s: inject(s / "index.html", r"<main[^>]*>", '<img src="assets/brand/favicon.ico" width="16" height="16">'), ["node", "axe.js", "{origin}"]),
    ("kb", "node", lambda s: (s / "trades.html").write_text((s / "trades.html").read_text().replace('class="filter-count"', 'class="filter-count-x"')), ["node", "kb.js", "{origin}"]),
    ("a11y_tree", "node", lambda s: inject(s / "championships.html", r"</h1>", "<h4>planted skip</h4>"), ["node", "a11y_tree.js", "{origin}/"]),
    ("anchor", "node", lambda s: (s / "assets/css/leof.css").write_text((s / "assets/css/leof.css").read_text() + "\n[id]{scroll-margin-top:0!important}html{scroll-padding-top:0!important}\n"), ["node", "anchor.js"]),
    ("cards_container", "node", lambda s: (s / "assets/css/leof.css").write_text((s / "assets/css/leof.css").read_text() + "\n.mcard-link{min-width:2400px!important}\n"), ["node", "cards_container.js"]),
]

results = []
for name, kind, mutate, cmd in PLANTS:
    tmp = Path(tempfile.mkdtemp(prefix="loef-plant-")); site = tmp / "site"
    shutil.copytree(SITE, site); mutate(site)
    srv = None; origin = ""
    if kind == "node":
        port = run_all.free_port(); origin = f"http://127.0.0.1:{port}"
        srv = subprocess.Popen([PY, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", str(site)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.2)
    c = [x.replace("{site}", str(site)).replace("{origin}", origin) for x in cmd]
    env = {"B": origin, "LEOF_SITE": str(site), "LEOF_QA_OUT": str(tmp / "out")}
    try:
        passed = run_all.run("PLANTED " + name, c, cwd=QA, env=env)
    finally:
        if srv: srv.terminate()
        shutil.rmtree(tmp, ignore_errors=True)
    results.append((name, passed))
print()
bad = [n for n, p in results if p]
for n, p in results:
    print(("OK    " if not p else "WRONG ") + f"planted failure in {n}: run_all reported " + ("PASS" if p else "FAIL"))
print(f"PLANT CHECK: {len(results) - len(bad)}/{len(results)} planted failures reported as FAIL")
sys.exit(1 if bad else 0)
