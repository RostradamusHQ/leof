#!/usr/bin/env python3
"""Refresh-path safety check (rc3).

Copies the repository to a temporary directory and runs BOTH refresh code paths there:
  A. scripts/build_data.py on its own (the path that caused the rc3 incident);
  B. what .github/workflows/sleeper-refresh.yml runs: scripts/pull_sleeper.py, then scripts/branding_sync.py.
After each path it proves: data/raw and data/public pass the public allowlist; repo_guard passes;
data/raw users carry no avatar or personal field that the committed data did not have and no blocked
photo URL; every approved image is byte-identical; logo/colour overrides and locked emblems are kept;
no retired photo hash exists anywhere. Then it plants a users avatar + personal field in data/raw and
requires the allowlist check and repo_guard to FAIL.

Offline by default (SLEEPER_ARCHIVE, default <repo>/tmp-sleeper-dump). --live fetches the public
Sleeper API (read-only GETs) into the temporary copy. Exit 0 only if every check passes.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP = {".git", ".venv", "node_modules", "_site", "tmp-sleeper-dump", ".cache", "results", "__pycache__"}
fails = []


def ok(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + (("  -- " + detail) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def approved(root):
    return [l.strip() for l in (root / "scripts/approved-images.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")]


def users_fields(root):
    out = {}
    for f in sorted((root / "data/raw").glob("*/users.json")):
        for u in json.loads(f.read_text()):
            out.setdefault(f.parent.name, {})[u.get("user_id")] = (sorted(u.keys()), sorted((u.get("metadata") or {}).items()))
    return out


def brand_keep(root):
    b = json.loads((root / "data/branding/franchises.json").read_text())["franchises"]
    keys = ("logo", "logo_source", "logo_override", "primary_override", "accent_override", "logo_label", "logo_small")
    return {rid: {k: fr.get(k) for k in keys} for rid, fr in b.items()}


def run(cmd, cwd, env=None, timeout=900):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr)


def checks(tag, work, orig_imgs, orig_users, orig_brand, blocked_urls, retired):
    py = sys.executable
    rc, out = run([py, "scripts/public_allowlist.py", "--check"], work)
    ok(tag + ": public allowlist --check", rc == 0, out[-300:])
    rc, out = run([py, "scripts/repo_guard.py"], work)
    ok(tag + ": repo_guard", rc == 0, out[-300:])
    changed = [p for p, h in orig_imgs.items() if not (work / p).is_file() or sha((work / p).read_bytes()) != h]
    ok(tag + ": approved images byte-identical (%d)" % len(orig_imgs), not changed, ", ".join(changed[:6]))
    nu = users_fields(work)
    extra = []
    for season, users in nu.items():
        for uid, (keys, md) in users.items():
            o = orig_users.get(season, {}).get(uid)
            ok_keys = set(o[0]) if o else set()
            ok_md = {k for k, _ in o[1]} if o else set()
            if o and (set(keys) - ok_keys or {k for k, _ in md} - ok_md):
                extra.append("%s/%s:%s" % (season, uid, sorted((set(keys) - ok_keys) | ({k for k, _ in md} - ok_md))))
    ok(tag + ": data/raw users gained no field (avatar/personal)", not extra, "; ".join(extra[:5]))
    # rc5 (SEN-LOEF-005): retired locations are matched by SHA-256 everywhere in data/ (raw, public, branding,
    # pending records and the blocklist itself, which must hold no plaintext).
    sys.path.insert(0, str(work / "scripts"))
    import avatar_hash
    blk = avatar_hash.load(work / "data/branding/logo-blocklist.json")
    hits = sorted({x for f in (work / "data").rglob("*.json") for x in avatar_hash.find_in_text(f.read_text(), blk)})
    ok(tag + ": no retired avatar id/URL anywhere in data/ (hash match, incl. pending records)", not hits, "%d hash hit(s)" % len(hits))
    pend = work / "data/branding/pending-logo-changes.json"
    ptxt = pend.read_text() if pend.exists() else ""
    ok(tag + ": pending-logo-changes holds no avatar URL or id", not avatar_hash.URL_RE.search(ptxt) and not avatar_hash.HEX_ID_RE.search(ptxt))
    us = "".join(f.read_text() for f in (work / "data/raw").glob("*/users.json"))
    ok(tag + ": data/raw users carry no avatar field (SEN-LOEF-011)", '"avatar"' not in us)
    bad = [str(f.relative_to(work)) for f in (work / "assets").rglob("*") if f.is_file() and sha(f.read_bytes()) in retired]
    ok(tag + ": no retired photo hash in assets", not bad, ", ".join(bad[:3]))
    nb = brand_keep(work)
    diff = [rid for rid in orig_brand if nb.get(rid) != orig_brand[rid]]
    ok(tag + ": overrides / locked emblems / logo fields kept for all rosters", not diff,
       "; ".join("%s: %s -> %s" % (r, orig_brand[r], nb.get(r)) for r in diff[:3]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="fetch the public Sleeper API instead of using SLEEPER_ARCHIVE")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    archive = Path(os.environ.get("SLEEPER_ARCHIVE") or ROOT / "tmp-sleeper-dump")
    players = Path(os.environ.get("SLEEPER_PLAYERS") or ROOT / ".cache/players-nfl.json")
    # players_copy (rc4): live runs must never overwrite the real player catalogue cache
    _pc = Path(tempfile.mkdtemp(prefix="loef-players-")) / "players-nfl.json"
    if Path(str(players)).exists():
        shutil.copy(str(players), _pc)
    players = str(_pc)
    tmp = Path(tempfile.mkdtemp(prefix="loef-refresh-check-"))
    work = tmp / "repo"
    shutil.copytree(ROOT, work, ignore=lambda d, names: [n for n in names if n in SKIP])
    if (ROOT / ".cache/sleeper-avatars").is_dir():
        shutil.copytree(ROOT / ".cache/sleeper-avatars", work / ".cache/sleeper-avatars")
    orig_imgs = {p: sha((ROOT / p).read_bytes()) for p in approved(ROOT) if (ROOT / p).is_file()}
    orig_users = users_fields(ROOT)
    orig_brand = brand_keep(ROOT)
    bl = json.loads((ROOT / "data/branding/logo-blocklist.json").read_text())
    bl_text = json.dumps(bl)
    blocked_urls = []  # rc5: the blocklist holds no plaintext URLs any more (see avatar_hash.py)
    retired = set(re.findall(r"\b[0-9a-f]{64}\b", bl_text))
    print("refresh-path check in", work, "(live API)" if a.live else "(archive %s)" % archive)
    env = {"SLEEPER_PLAYERS": str(players)}
    if not a.live:
        env["SLEEPER_ARCHIVE"] = str(archive)
    py = sys.executable
    def path_a():
        # A: build_data.py on its own (live mode: against the dump that path B just fetched)
        enva = dict(env)
        if a.live:
            enva["SLEEPER_ARCHIVE"] = str(work / "tmp-sleeper-dump")
        rc, out = run([py, "scripts/build_data.py"], work, enva)
        ok("A build_data.py standalone exits 0", rc == 0, out[-400:])
        checks("A", work, orig_imgs, orig_users, orig_brand, blocked_urls, retired)
    def path_b():
        # B: the workflow path
        envb = dict(env)
        if a.live:
            envb.pop("SLEEPER_ARCHIVE", None)
        rc, out = run([py, "scripts/pull_sleeper.py"], work, envb, timeout=1800)
        ok("B pull_sleeper.py exits 0", rc == 0, out[-400:])
        if a.live:
            m = work / "tmp-sleeper-dump/fetch-meta.json"
            print("live fetch:", m.read_text().strip() if m.exists() else "no fetch-meta")
        rc, out = run([py, "scripts/branding_sync.py", "--baseline", str(ROOT / "data/branding/franchises.json")], work)
        ok("B branding_sync.py exits 0", rc == 0, out[-400:])
        checks("B", work, orig_imgs, orig_users, orig_brand, blocked_urls, retired)
    steps = ["B", "A"] if a.live else ["A", "B"]
    for st in steps:
        if st == "A":
            path_a()
        else:
            path_b()
    # Planted: users avatar (a blocked photo URL) + a personal field in data/raw
    uf = sorted((work / "data/raw").glob("*/users.json"))[0]
    saved = uf.read_text()
    users = json.loads(saved)
    # rc5: a SYNTHETIC retired avatar (its hashes added to the temp copy's blocklist) stands in for a real one
    sys.path.insert(0, str(work / "scripts"))
    import avatar_hash
    syn = "https://sleepercdn.com/uploads/" + hashlib.sha256(b"loef-refresh-check-retired").hexdigest()[:32] + ".jpg"
    blp = work / "data/branding/logo-blocklist.json"
    bld = json.loads(blp.read_text())
    first = sorted(bld["rosters"])[0]
    bld["rosters"][first]["blocked_avatar_url_sha256"].append(avatar_hash.h(syn))
    bld["rosters"][first]["blocked_avatar_id_sha256"].append(avatar_hash.h(avatar_hash.avatar_id_of(syn)))
    blp.write_text(json.dumps(bld, indent=2) + "\n")
    users[0].setdefault("metadata", {})["avatar"] = syn
    users[0]["email"] = "planted@example.invalid"
    uf.write_text(json.dumps(users, indent=2) + "\n")
    rc, _ = run([py, "scripts/public_allowlist.py", "--check"], work)
    ok("planted personal field + avatar: allowlist --check FAILS", rc != 0)
    rc, _ = run([py, "scripts/repo_guard.py"], work)
    ok("planted personal field + avatar: repo_guard FAILS", rc != 0)
    uf.write_text(saved)
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    print("REFRESH-PATH CHECK: %s (%d failure(s))" % ("PASS" if not fails else "FAIL", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
