#!/usr/bin/env python3
"""Branding-lock test (rc4, owner directive t24u).

Simulates a Sleeper refresh in which EVERY roster's Sleeper avatar changes (and several team names change),
runs both refresh code paths in a temporary copy of the repository, and proves that every approved logo,
franchise colour and league-branding file is byte-identical afterwards, the lock check passes, and each
change is only recorded in data/branding/pending-logo-changes.json (nothing applied).

  python scripts/qa/branding_lock_check.py          offline: the Sleeper dump in SLEEPER_ARCHIVE (default tmp-sleeper-dump)
  python scripts/qa/branding_lock_check.py --live   fetch the public Sleeper API (read-only GETs), then simulate the changes on it

Also plants tampering (a logo file, a colour, the palette, the motto) and requires branding_lock --check to FAIL.
"""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP = {".git", ".venv", "node_modules", "_site", "tmp-sleeper-dump", ".cache", "results", "__pycache__"}
fails = []


def ok(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + (("  -- " + detail) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def run(cmd, cwd, env=None, timeout=1500):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def mutate(dump: Path, current_id: str):
    n_av = n_nm = 0
    for f in sorted(dump.glob("users-*.json")):
        users = json.loads(f.read_text())
        latest = current_id in f.name
        for i, u in enumerate(users):
            tag = hashlib.sha256((f.name + str(u.get("user_id")) + "sim-refresh").encode()).hexdigest()[:32]
            u["avatar"] = tag
            md = u.setdefault("metadata", {})
            md["avatar"] = "https://sleepercdn.com/uploads/" + tag
            n_av += 1
            if latest and i < 4:
                md["team_name"] = ((md.get("team_name") or u.get("display_name") or "Team").strip()) + " (renamed in simulation)"
                n_nm += 1
        f.write_text(json.dumps(users, indent=2) + "\n")
    return n_av, n_nm


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(tag, work, orig_files, orig_brand):
    sys.path.insert(0, str(ROOT / "scripts"))
    import branding_lock
    changed = [f for f, h in orig_files.items() if not (work / f).is_file() or sha(work / f) != h]
    ok(tag + ": every locked file byte-identical (%d files: 12 franchise folders, crest, VS shield, favicon, fonts)" % len(orig_files), not changed, ", ".join(changed[:5]))
    extra = [f for f in branding_lock.locked_files(work) if f not in orig_files]
    ok(tag + ": no new file appeared in a locked folder", not extra, ", ".join(extra[:5]))
    nb = json.loads((work / "data/branding/franchises.json").read_text())["franchises"]
    diff = []
    for rid, old in orig_brand.items():
        for k in branding_lock.FRANCHISE_KEYS:
            if nb[rid].get(k) != old.get(k):
                diff.append("%s.%s" % (rid, k))
    ok(tag + ": colours, monogram and logo fields unchanged for all 12 franchises", not diff, ", ".join(diff[:6]))
    ok(tag + ": palette + motto + wordmark unchanged", branding_lock.palette(work) == branding_lock.palette(ROOT)
       and json.loads((work / "data/branding/franchises.json").read_text())["motto"] == json.loads((ROOT / "data/branding/franchises.json").read_text())["motto"])
    problems = branding_lock.check(work, ROOT / "data/branding/branding-lock.json")
    ok(tag + ": branding_lock --check against the ORIGINAL lock", not problems, "; ".join(problems[:4]))
    pp = work / "data/branding/pending-logo-changes.json"
    pend = json.loads(pp.read_text())["pending"] if pp.exists() else []
    av = {e["roster_id"] for e in pend if e.get("type") == "avatar_change"}
    nm = [e for e in pend if e.get("type") == "name_change"]
    ok(tag + ": all 12 changed Sleeper avatars recorded as pending (nothing applied)", av == set(range(1, 13)), "recorded for %s" % sorted(av))
    ok(tag + ": renamed teams recorded as pending name changes", len(nm) >= 1, "%d recorded" % len(nm))
    # rc5 (SEN-LOEF-005): pending records identify the franchise and change type but store no image location
    import avatar_hash
    ptxt = pp.read_text() if pp.exists() else ""
    ok(tag + ": pending records hold no avatar URL or id (hashes only)",
       not avatar_hash.URL_RE.search(ptxt) and not avatar_hash.HEX_ID_RE.search(ptxt)
       and all(e.get("new_avatar_url_sha256") and "team_name" in e for e in pend if e.get("type") == "avatar_change"),
       "url=%s id=%s entries=%s" % (bool(avatar_hash.URL_RE.search(ptxt)), bool(avatar_hash.HEX_ID_RE.search(ptxt)),
                                    [e.get("roster_id") for e in pend if e.get("type") == "avatar_change" and not (e.get("new_avatar_url_sha256") and "team_name" in e)]))
    rc, out = run([sys.executable, "scripts/public_allowlist.py", "--check"], work)
    ok(tag + ": public allowlist --check", rc == 0, out[-200:])
    rc, out = run([sys.executable, "scripts/repo_guard.py"], work)
    ok(tag + ": repo_guard", rc == 0, out[-200:])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--live", action="store_true"); ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "scripts"))
    import branding_lock
    tmp = Path(tempfile.mkdtemp(prefix="loef-brandlock-"))
    work = tmp / "repo"
    shutil.copytree(ROOT, work, ignore=lambda d, names: [n for n in names if n in SKIP])
    orig_files = {f: sha(ROOT / f) for f in branding_lock.locked_files(ROOT)}
    orig_brand = json.loads((ROOT / "data/branding/franchises.json").read_text())["franchises"]
    players = os.environ.get("SLEEPER_PLAYERS") or str(ROOT / ".cache/players-nfl.json")
    # players_copy (rc4): live runs must never overwrite the real player catalogue cache
    _pc = Path(tempfile.mkdtemp(prefix="loef-players-")) / "players-nfl.json"
    if Path(str(players)).exists():
        shutil.copy(str(players), _pc)
    players = str(_pc)
    dump = tmp / "dump"
    current = os.environ.get("SLEEPER_LEAGUE_ID", "1312484971373412352")
    if a.live:
        rc, out = run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts'); from pathlib import Path; import pull_sleeper as p; p.fetch_dump(Path(sys.argv[1]), p.CURRENT_LEAGUE_ID)", str(dump)], work)
        ok("live: fetched the public Sleeper API", rc == 0 and (dump / "season-chain.json").exists(), out[-300:])
        print("live fetch:", (dump / "fetch-meta.json").read_text().strip() if (dump / "fetch-meta.json").exists() else "no meta")
    else:
        shutil.copytree(os.environ.get("SLEEPER_ARCHIVE") or ROOT / "tmp-sleeper-dump", dump)
    n_av, n_nm = mutate(dump, current)
    print("simulation: %d user avatars changed, %d team names changed (%s)" % (n_av, n_nm, "live data" if a.live else "offline dump"))
    env = {"SLEEPER_ARCHIVE": str(dump), "SLEEPER_PLAYERS": players}
    py = sys.executable
    # Path A: build_data.py on its own
    rc, out = run([py, "scripts/build_data.py"], work, env)
    ok("A build_data.py standalone exits 0", rc == 0, out[-500:])
    verify("A", work, orig_files, orig_brand)
    # Path B: what sleeper-refresh.yml runs (fresh copy)
    shutil.rmtree(work); shutil.copytree(ROOT, work, ignore=lambda d, names: [n for n in names if n in SKIP])
    rc, out = run([py, "scripts/pull_sleeper.py"], work, env)
    ok("B pull_sleeper.py exits 0", rc == 0, out[-500:])
    rc, out = run([py, "scripts/branding_sync.py", "--baseline", str(ROOT / "data/branding/franchises.json")], work)
    ok("B branding_sync.py exits 0", rc == 0, out[-300:])
    verify("B", work, orig_files, orig_brand)
    # the built site must not publish the control files
    rc, out = run([py, "scripts/build_site.py"], work, {"SITE_OUT": str(tmp / "site"), "SITE_BASE_PATH": "/leof/"})
    ok("B: site builds", rc == 0, out[-200:])
    leaked = [p.name for p in (tmp / "site").rglob("*") if p.name in ("pending-logo-changes.json", "branding-lock.json", "logo-blocklist.json")]
    ok("B: pending / lock / blocklist control files are not published on the site", not leaked, ", ".join(leaked))
    # Tampering must be caught
    shutil.rmtree(work); shutil.copytree(ROOT, work, ignore=lambda d, names: [n for n in names if n in SKIP])
    def trip(name, fn):
        fn(); rc, _ = run([py, "scripts/branding_lock.py", "--check"], work)
        ok("planted: " + name + " -> branding_lock --check FAILS", rc != 0)
    lp = work / "assets/franchises/4/logo.png"; orig = lp.read_bytes()
    trip("a changed franchise logo", lambda: lp.write_bytes(orig + b"x")); lp.write_bytes(orig)
    bp = work / "data/branding/franchises.json"; borig = bp.read_text()
    def colour():
        d = json.loads(borig); d["franchises"]["6"]["accent"] = "#000000"; bp.write_text(json.dumps(d))
    trip("a changed franchise colour", colour); bp.write_text(borig)
    def motto():
        d = json.loads(borig); d["motto"] = "Changed"; bp.write_text(json.dumps(d))
    trip("a changed motto", motto); bp.write_text(borig)
    cp = work / "assets/css/leof.css"; corig = cp.read_text()
    trip("a changed palette colour", lambda: cp.write_text(corig.replace(":root {", ":root { --planted: #123456;", 1))); cp.write_text(corig)
    vp = work / "assets/brand/leof-vs-shield.svg"; vorig = vp.read_bytes()
    trip("a changed VS shield", lambda: vp.write_bytes(vorig + b" ")); vp.write_bytes(vorig)
    rc, _ = run([py, "scripts/branding_lock.py", "--check"], work)
    ok("control: untouched copy passes branding_lock --check", rc == 0)
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    print("BRANDING-LOCK TEST (%s): %s (%d failure(s))" % ("live API" if a.live else "offline dump", "PASS" if not fails else "FAIL", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
