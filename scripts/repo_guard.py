#!/usr/bin/env python3
"""Repository guard (rc2; rc3 adds checks 7-8): stops private information and unapproved assets from entering the public repository.

Checks the tracked files (git ls-files) plus untracked, non-ignored files, i.e. everything that could be committed:

  1. Allowed paths     only the approved top-level entries and file types (no dumps, caches, archives, keys).
  2. Images            every image file must be on the approved list in scripts/approved-images.txt.
  3. Player imagery    no references to Sleeper NFL player image URLs (sleepercdn.com/content/nfl/players,
                       sleepercdn.com/avatars/thumbs/...) and no assets/players/ paths in text files.
  4. Public data       data/raw and data/public contain only allowlisted fields (scripts/public_allowlist.py --check).
  5. Absolute paths    no machine-specific paths (/workspace/, /home/<user>/, C:\\Users\\) in scripts, workflows, templates.
  6. Secrets           gitleaks scan of the working tree when gitleaks is installed (GITLEAKS_PATH or on PATH);
                       in CI the dedicated gitleaks step covers git history as well.
  7. Retired logos     no file whose sha256 matches a retired photographic team logo, and no retired Sleeper
                       avatar URL or id, anywhere in the repository or the built site
                       (data/branding/logo-blocklist.json; owner directive t23u section 4).
  8. Acronym           no display use of the withdrawn acronym (scripts/qa/acronym_check.py; LOEF is official).

Usage: python scripts/repo_guard.py [--site _site]
  --site   also check a built site directory for images and player-image references
Exit code 1 if any check fails.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPROVED_LIST = ROOT / "scripts" / "approved-images.txt"

ALLOWED_TOP = {".github", ".gitignore", "README.md", "THIRD-PARTY.md", "requirements.txt",
               "assets", "content", "data", "docs", "scripts", "templates"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".avif", ".bmp", ".tif", ".tiff"}
ALLOWED_EXT = IMAGE_EXT | {".html", ".css", ".js", ".json", ".csv", ".md", ".py", ".yml", ".yaml", ".txt",
                           ".ttf", ".woff", ".woff2", ".xml", ".webmanifest", ".sh"}
ALLOWED_NOEXT = {".gitignore", "CODEOWNERS"}
DISALLOWED_DIR_PARTS = {"tmp-sleeper-dump", ".cache", "node_modules", ".venv", "__pycache__", "_site", "assets/players"}
PLAYER_IMG_RE = re.compile(r"sleepercdn\.com/(?:content/nfl/players|avatars/thumbs)|assets/players/", re.I)
ABS_PATH_RE = re.compile(r"(?<![\w.])/(?:workspace|home)/[\w.-]+|[A-Za-z]:\\\\Users\\\\")
TEXT_EXT = {".html", ".css", ".js", ".json", ".csv", ".md", ".py", ".yml", ".yaml", ".txt", ".svg", ".xml"}


def repo_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                             cwd=ROOT, capture_output=True, check=True).stdout.decode()
        files = [ROOT / p for p in out.split("\0") if p]
        return [f for f in files if f.is_file()]
    except Exception:
        return _gitignore_fallback(ROOT)


def _gitignore_fallback(root):
    """Files under root, minus .git and paths matched by root/.gitignore (used when root is not a git
    checkout, e.g. a freshly extracted source zip)."""
    import fnmatch
    pats = []
    gi = root / ".gitignore"
    if gi.exists():
        for ln in gi.read_text().splitlines():
            ln = ln.strip()
            if ln and not ln.startswith(("#", "!")):
                pats.append(ln.rstrip("/").lstrip("/"))
    out = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        parts = rel.split("/")
        if parts[0] == ".git":
            continue
        hit = False
        for pat in pats:
            if "/" in pat:
                if rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatch(rel, pat):
                    hit = True
            elif any(fnmatch.fnmatch(x, pat) for x in parts):
                hit = True
            if hit:
                break
        if not hit:
            out.append(p)
    return out


def approved_images() -> set[str]:
    approved = set()
    for line in APPROVED_LIST.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            approved.add(line)
    return approved


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", help="also check this built-site directory")
    args = ap.parse_args()
    failures: list[str] = []
    notes: list[str] = []
    files = repo_files()
    rels = [f.relative_to(ROOT).as_posix() for f in files]
    approved = approved_images()

    # 1. allowed paths
    for r in rels:
        top = r.split("/", 1)[0]
        if top not in ALLOWED_TOP:
            failures.append(f"path not allowed: {r}")
        if any(part in DISALLOWED_DIR_PARTS for part in r.split("/")) or r.startswith("assets/players/"):
            failures.append(f"disallowed directory: {r}")
        ext = Path(r).suffix.lower()
        if r == "assets/chronicles/LOEF_2026_The_Reckoning_Modern_Edition.pdf":
            import hashlib
            if hashlib.sha256((ROOT / r).read_bytes()).hexdigest() != "8d0fa376b55ff6e7a380f0f44b2a8071bc55b83a1b958341b94b93e191ddf04d":
                failures.append(f"unreviewed Chronicle PDF: {r}")
        elif ext not in ALLOWED_EXT and Path(r).name not in ALLOWED_NOEXT:
            failures.append(f"file type not allowed: {r}")

    # 2. images
    images = [r for r in rels if Path(r).suffix.lower() in IMAGE_EXT]
    for r in images:
        if r not in approved:
            failures.append(f"image not on approved list: {r}")
    for a in sorted(approved):
        if a not in rels:
            notes.append(f"approved image not present (ok if intentionally removed): {a}")

    # 3. player imagery references in text
    for f, r in zip(files, rels):
        if f.suffix.lower() not in TEXT_EXT:
            continue
        if r in {"scripts/repo_guard.py", "scripts/qa/rc2_targeted.js", "docs/IMAGE-RIGHTS.md", "scripts/release/package_release.py"}:
            continue  # these files quote the patterns they search for / document the removal
        try:
            t = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if PLAYER_IMG_RE.search(t):
            failures.append(f"player image reference: {r}")
        if r.startswith(("scripts/", ".github/", "templates/")) and ABS_PATH_RE.search(t):
            failures.append(f"machine-specific absolute path: {r}")

    # 4. public data allowlist
    res = subprocess.run([sys.executable, str(ROOT / "scripts" / "public_allowlist.py"), "--check"],
                         capture_output=True, text=True)
    if res.returncode != 0:
        failures.append("public-data allowlist: " + res.stdout.strip().splitlines()[0])

    # 5. built site
    if args.site:
        site = Path(args.site).resolve()
        for p in site.rglob("*"):
            if not p.is_file():
                continue
            r = p.relative_to(site).as_posix()
            if p.suffix.lower() in IMAGE_EXT:
                src = r  # site keeps the same assets/ layout
                if src not in approved:
                    failures.append(f"site image not on approved list: {r}")
            if r.startswith("data/raw/"):
                failures.append(f"site contains data/raw: {r}")
            if p.suffix.lower() in TEXT_EXT:
                try:
                    if PLAYER_IMG_RE.search(p.read_text(encoding="utf-8")):
                        failures.append(f"site player image reference: {r}")
                except UnicodeDecodeError:
                    pass

    # 7. retired photographic logos (rc3)
    import hashlib
    import json as _json
    bl_path = ROOT / "data" / "branding" / "logo-blocklist.json"
    bl = _json.loads(bl_path.read_text()).get("rosters", {}) if bl_path.exists() else {}
    bad_sha = {h for e in bl.values() for h in e.get("blocked_image_sha256", [])}
    sys.path.insert(0, str(ROOT / "scripts"))
    import avatar_hash  # rc5 (SEN-LOEF-005): ids/URLs are matched by SHA-256; the blocklist holds no plaintext
    bad_ids = bool(avatar_hash.hash_sets(bl)[0] or avatar_hash.hash_sets(bl)[1])
    if bl and any(k in e for e in bl.values() for k in ("blocked_avatar_ids", "blocked_avatar_urls")):
        failures.append("logo blocklist lists retired avatar locations in plaintext (use blocked_avatar_*_sha256)")
    if not bl:
        failures.append("logo blocklist missing: data/branding/logo-blocklist.json")
    targets = list(zip(files, rels))
    if args.site:
        s = Path(args.site).resolve()
        targets += [(p, "[site] " + p.relative_to(s).as_posix()) for p in s.rglob("*") if p.is_file()]
    for f, r in targets:
        b = f.read_bytes()
        if hashlib.sha256(b).hexdigest() in bad_sha:
            failures.append(f"retired photographic logo present: {r}")
        if f.suffix.lower() in TEXT_EXT and bad_ids:
            txt = b.decode("utf-8", "ignore")
            hit = avatar_hash.find_in_text(txt, bl)
            if hit:
                failures.append(f"retired Sleeper team photo referenced: {r}")
    for rid, e in bl.items():
        for n in ("logo.png", "logo.webp", "logo-128.png", "logo-small.png", "emblem.svg", "emblem-small.svg"):
            if not (ROOT / "assets" / "franchises" / rid / n).exists():
                failures.append(f"locked emblem file missing: assets/franchises/{rid}/{n}")

    # 8. acronym (display text must use LOEF)
    cmd = [sys.executable, str(ROOT / "scripts" / "qa" / "acronym_check.py")] + (["--site", args.site] if args.site else [])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        failures.append("acronym: " + res.stdout.strip().splitlines()[0])
    else:
        notes.append(res.stdout.strip().splitlines()[0])

    # 6. secrets (working tree)
    gitleaks = os.environ.get("GITLEAKS_PATH") or shutil.which("gitleaks")
    if gitleaks:
        res = subprocess.run([gitleaks, "dir", str(ROOT), "--no-banner", "--redact"], capture_output=True, text=True)
        if res.returncode != 0:
            failures.append("gitleaks found potential secrets in the working tree")
        else:
            notes.append("gitleaks (working tree): no leaks found")
    else:
        notes.append("gitleaks not installed locally; CI runs the gitleaks step")

    print(f"repo-guard: {len(rels)} files, {len(images)} images ({len(approved)} approved)")
    for n in notes:
        print("  note:", n)
    if failures:
        print(f"FAIL: {len(failures)} problem(s)")
        for x in failures[:100]:
            print("  -", x)
        return 1
    print("OK: repository guard passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
