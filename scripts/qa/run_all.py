#!/usr/bin/env python3
"""One-command reproducible QA for the LOEF site (rc3). Cross-platform (Windows, macOS, Linux).

    python scripts/qa/run_all.py              # data, guards, builds (both bases), links, tests, accuracy
    python scripts/qa/run_all.py --browser    # + browser QA on both bases (needs Chrome + scripts/qa npm ci)

Prerequisites: Python 3.12+ with  pip install -r requirements.txt.  Optional tools are used when found and
reported as SKIP otherwise: gitleaks (GITLEAKS_PATH or PATH; v8.30.1), actionlint (ACTIONLINT_PATH or PATH;
v1.7.12), Node 20+ with scripts/qa/node_modules (npm ci) and Chrome/Chromium (CHROME_PATH).
Outputs go to LEOF_QA_OUT (default scripts/qa/results/run_all/). Exit code 1 if any step FAILS.
SKIP is never reported as PASS.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "scripts" / "qa"
PY = sys.executable
OUT = Path(os.environ.get("LEOF_QA_OUT") or QA / "results" / "run_all").resolve()
rows: list[tuple[str, str, str]] = []


def run(name, cmd, cwd=ROOT, env=None, ok_codes=(0,)):
    log = OUT / (name.replace(" ", "_").replace("/", "-") + ".log")
    e = dict(os.environ)
    e.update(env or {})
    t = time.time()
    # rc3: every step has its own timeout (default 600 s, LEOF_QA_STEP_TIMEOUT) and runs in its own
    # process group, so a hung step (and any Chrome it started) is killed and cannot stall the run.
    limit = int(os.environ.get("LEOF_QA_STEP_TIMEOUT", "600"))
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, start_new_session=True)
        try:
            out, _ = p.communicate(timeout=limit)
            code = p.returncode
        except subprocess.TimeoutExpired:
            import signal
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = p.communicate()
            out = (out or "") + f"\nTIMEOUT: killed after {limit}s"
            code = 124
        out = out or ""
    except Exception as ex:  # noqa: BLE001
        out, code = f"could not run: {ex}", 99
    log.write_text(out, encoding="utf-8")
    last = next((ln.strip() for ln in reversed(out.strip().splitlines()) if ln.strip()), "")
    status = "PASS" if code in ok_codes else "FAIL"
    rows.append((name, status, f"{last[:110]} ({time.time() - t:.0f}s)"))
    print(f"[{status}] {name}: {last[:110]}", flush=True)
    return code in ok_codes


def skip(name, why):
    rows.append((name, "SKIP", why))
    print(f"[SKIP] {name}: {why}", flush=True)


def tool(env_var, exe):
    p = os.environ.get(env_var) or shutil.which(exe)
    return p if p and Path(p).exists() else None


def free_port():
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--browser", action="store_true", help="also run the browser QA (Chrome + Node)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    site_root = OUT / "site-root"
    srv_leof = OUT / "srv-leof"
    site_leof = srv_leof / "leof"
    for d in (site_root, srv_leof):
        shutil.rmtree(d, ignore_errors=True)
    srv_leof.mkdir(parents=True)

    gl = tool("GITLEAKS_PATH", "gitleaks")
    genv = {"GITLEAKS_PATH": gl} if gl else {}
    # The seven deploy gates, in deploy order (gate 6/7 run for both bases).
    run("gate1 validate", [PY, "scripts/validate.py"])
    run("gate2 repo_guard", [PY, "scripts/repo_guard.py"], env=genv)
    run("gate3 public_allowlist", [PY, "scripts/public_allowlist.py", "--check"])
    if gl and (ROOT / ".git").exists():
        run("gate4 gitleaks history", [gl, "git", str(ROOT), "--no-banner", "--redact"])
    elif gl:
        run("gate4 gitleaks dir (no .git here)", [gl, "dir", str(ROOT), "--no-banner", "--redact"])
    else:
        skip("gate4 gitleaks", "gitleaks not found (set GITLEAKS_PATH); CI runs it")
    run("gate5 approved_images", [PY, "scripts/approved_images_check.py"])
    run("gate5b branding lock", [PY, "scripts/branding_lock.py", "--check"])
    run("workflow publish check (+selftest)", [PY, "scripts/qa/workflow_publish_check.py", "--selftest"])
    run("gate6 build base /", [PY, "scripts/build_site.py"], env={"SITE_OUT": str(site_root), "SITE_BASE_PATH": "/"})
    run("gate6 build base /leof/", [PY, "scripts/build_site.py"], env={"SITE_OUT": str(site_leof), "SITE_BASE_PATH": "/leof/"})
    run("gate7 links /", [PY, "scripts/check_links.py", str(site_root), "/"])
    run("gate7 links /leof/", [PY, "scripts/check_links.py", str(site_leof), "/leof/"])
    run("site guard /leof/", [PY, "scripts/repo_guard.py", "--site", str(site_leof)], env=genv)
    run("site images+acronym /", [PY, "scripts/approved_images_check.py", "--site", str(site_root)])
    run("acronym both sites", [PY, "scripts/qa/acronym_check.py", "--site", str(site_root), "--site", str(site_leof)])
    run("click depth", [PY, "scripts/click_depth.py", str(site_root), "/"])
    run("test logo blocklist", [PY, "scripts/tests/test_logo_blocklist.py"])
    run("test refresh guard", [PY, "scripts/tests/test_refresh_guard.py"])
    run("test season complete (SEN-LOEF-001)", [PY, "scripts/tests/test_season_complete.py"])
    # rc3: both refresh code paths in a temporary copy (allowlisted raw data, blocked photos stay
    # blocked, approved logos/overrides untouched, planted personal field caught). Needs a Sleeper dump.
    arch = Path(os.environ.get("SLEEPER_ARCHIVE") or ROOT / "tmp-sleeper-dump")
    if (arch / "season-chain.json").exists():
        run("refresh path check", [PY, "scripts/qa/refresh_path_check.py"], env={"SLEEPER_ARCHIVE": str(arch)})
    else:
        skip("refresh path check", f"no Sleeper dump at {arch} (set SLEEPER_ARCHIVE; --live variant fetches the API)")
    # rc4: simulated refresh in which every roster's Sleeper avatar changes: every approved logo, colour and
    # branding file must stay byte-identical (the --live variant does the same on the live API).
    if (arch / "season-chain.json").exists():
        run("branding lock test (simulated avatar change)", [PY, "scripts/qa/branding_lock_check.py"], env={"SLEEPER_ARCHIVE": str(arch)})
    else:
        skip("branding lock test", f"no Sleeper dump at {arch}")
    # rc5: Sentinel's independent harness (unmodified, scripts/qa/sentinel/) via its adapter: S10 + S09
    if (arch / "season-chain.json").exists():
        run("Sentinel S10+S09 (independent, via adapter)", [PY, "scripts/qa/sentinel_adapter.py"], env={"SLEEPER_ARCHIVE": str(arch)})
    else:
        skip("Sentinel S10+S09", f"no Sleeper dump at {arch}")
    for s in ("accuracy", "accuracy_cards", "accuracy_story", "accuracy_rivalry"):
        run(s, [PY, f"scripts/qa/{s}.py"], env={"LEOF_SITE": str(site_root), "LEOF_QA_OUT": str(OUT)})
    al = tool("ACTIONLINT_PATH", "actionlint")
    if al:
        wf = sorted(str(p) for p in (ROOT / ".github" / "workflows").glob("*.yml"))
        run("actionlint", [al, "-color=false", *wf])  # explicit files: works without a .git directory
    else:
        skip("actionlint", "actionlint not found (set ACTIONLINT_PATH)")

    if a.browser:
        node = shutil.which("node")
        chrome = os.environ.get("CHROME_PATH") or "/usr/bin/google-chrome"
        if not node or not (QA / "node_modules" / "puppeteer-core").exists() or not Path(chrome).exists():
            skip("browser QA", "needs node, scripts/qa/node_modules (npm ci) and Chrome (CHROME_PATH)")
        else:
            procs = []
            try:
                p1, p2 = free_port(), free_port()
                for port, d in ((p1, site_root), (p2, srv_leof)):
                    procs.append(subprocess.Popen([PY, "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", str(d)],
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
                time.sleep(1.5)
                for tag, origin, site in (("root", f"http://127.0.0.1:{p1}", site_root), ("leof", f"http://127.0.0.1:{p2}/leof", site_leof)):
                    env = {"B": origin, "LEOF_SITE": str(site), "LEOF_QA_OUT": str(OUT / f"browser-{tag}"), "CHROME_PATH": chrome}
                    for s in ("overflow", "axe", "kb", "bracket"):
                        run(f"{s} {tag}", ["node", f"{s}.js", origin], cwd=QA, env=env)
                    for s in ("cards_align", "journeys", "anchor", "cards_container"):
                        run(f"{s} {tag}", ["node", f"{s}.js"], cwd=QA, env=env)
                    run(f"rc2_targeted {tag}", ["node", "rc2_targeted.js", origin + "/"], cwd=QA, env=env)
                    run(f"a11y_tree {tag}", ["node", "a11y_tree.js", origin + "/"], cwd=QA, env=env)
                # rc3: exit-code honesty - one planted failure per browser/site check must be reported FAIL.
                run("planted failures reported", [PY, "scripts/qa/plant_failures.py", str(site_root)], cwd=ROOT,
                    env={"LEOF_QA_STEP_TIMEOUT": "1500"})
            finally:
                for p in procs:
                    p.terminate()
    else:
        skip("browser QA", "not requested (use --browser)")

    lines = ["| Step | Result | Detail |", "|---|---|---|"] + [f"| {n} | {s} | {d.replace('|', '/')} |" for n, s, d in rows]
    (OUT / "SUMMARY.md").write_text("# run_all summary\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    fails = [n for n, s, _ in rows if s == "FAIL"]
    print(f"\nrun_all: {sum(s == 'PASS' for _, s, _ in rows)} PASS, {len(fails)} FAIL, {sum(s == 'SKIP' for _, s, _ in rows)} SKIP -> {OUT / 'SUMMARY.md'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
