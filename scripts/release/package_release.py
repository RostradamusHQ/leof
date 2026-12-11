#!/usr/bin/env python3
"""Build the release packages from a clean, parentless release commit and audit them (rc4: LOEF names; rc5: hashed retired-avatar audit).

Outputs (default: ../release/rc5 next to the repository):
  loef-v1.0.0-rc5-source.zip              git archive of the release ref (clean history tree), top folder loef-v1.0.0-rc5/
  loef-v1.0.0-rc5-site.zip                prebuilt site with SITE_BASE_PATH=/leof/, top folder leof/ (the legacy path)
  loef-historical-datasets-v1.0.0-rc5.zip derived public datasets only (data/public) + DATASETS-README.md
The ZIP names use the official acronym LOEF; the site folder and base path keep the technical leof spelling.
  SHA256SUMS.txt                          checksums of every file in the release folder

Audits (printed and written to release-audit.txt):
  * image files in each zip compared with scripts/approved-images.txt
  * no Sleeper NFL player image URLs / assets/players in any zip
  * no data/raw in site or datasets zip; personal/user-level field names absent from every JSON in the zips
  * repository guard on the source tree

Usage: python scripts/release/package_release.py [--ref v1.0.0-rc5] [--out DIR]
rc4 audits added: retired photographic logos (sha256) in every zip and in every blob reachable from the ref;
history blob audit (images on the approved list, no player paths, ref must be parentless); acronym check.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "v1.0.0-rc5"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".avif"}
# Actual Sleeper player-image URL patterns (and the removed assets/players/ folder). Prose that merely mentions
# "headshots" is not a reference to an image.
PLAYER_RE = re.compile(rb"sleepercdn\.com/(?:content/nfl/players|avatars/thumbs)|assets/players/", re.I)
# Files that quote the search patterns themselves (kept in sync with scripts/repo_guard.py).
PATTERN_DEFINITION_FILES = {"scripts/repo_guard.py", "scripts/qa/rc2_targeted.js", "docs/IMAGE-RIGHTS.md",
                            "scripts/release/package_release.py"}
PERSONAL_KEYS = {"creator", "consenter_ids", "picked_by", "co_owners", "t1_original", "t2_original",
                 # contact details and notification settings (docs/PUBLIC-DATA-ALLOWLIST.md: "No emails, phone
                 # numbers or notification settings are stored")
                 "email", "email_address", "phone", "phone_number", "contact", "contact_email", "contact_phone"}
PERSONAL_PREFIXES = ("p_nick_", "allow_pn", "restrict_pn", "allow_sms")


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, **kw)


def approved() -> set[str]:
    out = set()
    for line in (ROOT / "scripts" / "approved-images.txt").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(line)
    return out


def _is_users_file(where: str) -> bool:
    name = Path(where).name
    return name == "users.json" or name.startswith("users-")


def json_personal_fields(data, where, found, in_metadata=False):
    """Flag personal/user-level keys. metadata.avatar in a Sleeper users file is the league team logo and is
    allowlisted by scripts/public_allowlist.py (META_ALLOW["users"]), so it is accepted here as well."""
    if isinstance(data, dict):
        for k, v in data.items():
            if k.lower() in PERSONAL_KEYS or k.lower().startswith(PERSONAL_PREFIXES):
                found.append(f"{where}: {k}")
            elif k == "avatar" and not (in_metadata and _is_users_file(where)):
                found.append(f"{where}: {k}")
            json_personal_fields(v, where, found, in_metadata=(k == "metadata"))
    elif isinstance(data, list):
        for x in data:
            json_personal_fields(x, where, found, in_metadata=False)


def retired_hashes() -> set[str]:
    p = ROOT / "data" / "branding" / "logo-blocklist.json"
    bl = json.loads(p.read_text()).get("rosters", {}) if p.exists() else {}
    return {h for e in bl.values() for h in e.get("blocked_image_sha256", [])}


RETIRED = retired_hashes()
sys.path.insert(0, str(ROOT / "scripts"))
import avatar_hash  # noqa: E402  rc5 (SEN-LOEF-005): retired avatar ids/URLs matched by SHA-256
BLOCKLIST = avatar_hash.load(ROOT / "data" / "branding" / "logo-blocklist.json")
TEXT_SUFFIX = {".html", ".json", ".css", ".js", ".md", ".txt", ".csv", ".yml", ".yaml", ".svg", ".py", ".sh", ".xml", ".webmanifest"}


def audit_zip(path: Path, approved_set: set[str], strip_prefix: str, allow_raw: bool) -> list[str]:
    lines = [f"== {path.name}"]
    problems = []
    images = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        for n in names:
            rel = n[len(strip_prefix):] if n.startswith(strip_prefix) else n
            if Path(n).suffix.lower() in IMAGE_EXT:
                images.append(rel)
                if hashlib.sha256(z.read(n)).hexdigest() in RETIRED:
                    problems.append(f"retired photographic logo: {n}")
            if not allow_raw and (rel.startswith("data/raw/") or "/data/raw/" in rel):
                problems.append(f"contains data/raw: {n}")
            if Path(n).suffix.lower() in {".html", ".json", ".css", ".js", ".md", ".txt", ".csv", ".yml", ".svg", ".py"}:
                data = z.read(n)
                if avatar_hash.find_in_text(data.decode("utf-8", "ignore"), BLOCKLIST):
                    problems.append(f"retired avatar id/URL reference: {n}")
                if PLAYER_RE.search(data) and rel not in PATTERN_DEFINITION_FILES:
                    problems.append(f"player-image reference: {n}")
                if n.endswith(".json"):
                    try:
                        found: list[str] = []
                        json_personal_fields(json.loads(data), rel, found)
                        problems += [f"personal field {f}" for f in found]
                    except Exception:
                        pass
    bad_imgs = [i for i in images if i not in approved_set and not i.startswith("docs/")]
    # docs images are approved too (design reference) -> check list
    bad_imgs = [i for i in images if i not in approved_set]
    lines.append(f"  files: {len(names)}; image files: {len(images)}; images outside approved list: {len(bad_imgs)}")
    for i in sorted(images):
        lines.append(f"    image: {i}{'' if i in approved_set else '   <-- NOT APPROVED'}")
    lines.append(f"  retired photographic logos checked: {len(RETIRED)} hashes")
    lines.append(f"  retired avatar ids/URLs checked (hashed): {len(avatar_hash.hash_sets(BLOCKLIST)[0])} ids, {len(avatar_hash.hash_sets(BLOCKLIST)[1])} URLs")
    lines.append(f"  problems: {len(problems)}")
    for p in problems[:40]:
        lines.append(f"    - {p}")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=VERSION)
    ap.add_argument("--out", default=str(ROOT.parent / "release" / "rc5"))
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    report: list[str] = []

    # 1. source zip from git (committed tree only)
    src = out / f"loef-{VERSION}-source.zip"
    run(["git", "archive", "--format=zip", f"--prefix=loef-{VERSION}/", "-o", str(src), args.ref])

    # 2. site zip (production base path) built from a clean export of the ref
    tmp = Path("/tmp/loef-release-build")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir()
    tar = run(["git", "archive", "--format=tar", args.ref]).stdout
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
    # Built OUTSIDE the exported source tree, so the repository guard never mistakes build output for repo files.
    site_out = Path("/tmp/loef-release-site-leof")
    if site_out.exists():
        shutil.rmtree(site_out)
    env = {"SITE_BASE_PATH": "/leof/", "SITE_OUT": str(site_out)}
    import os
    e = dict(os.environ, **env)
    subprocess.run([py, "scripts/build_site.py"], cwd=tmp, env=e, check=True, capture_output=True)
    site_zip = out / f"loef-{VERSION}-site.zip"
    with zipfile.ZipFile(site_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(site_out.rglob("*")):
            if p.is_file():
                z.write(p, "leof/" + p.relative_to(site_out).as_posix())

    # 3. datasets zip: derived public datasets only
    ds_zip = out / f"loef-historical-datasets-{VERSION}.zip"
    prefix = f"loef-historical-datasets-{VERSION}/"
    with zipfile.ZipFile(ds_zip, "w", zipfile.ZIP_DEFLATED) as z:
        readme = out / "DATASETS-README.md"
        z.write(readme, prefix + "README.md")
        pub = tmp / "data" / "public"
        for p in sorted(pub.rglob("*")):
            if p.is_file():
                z.write(p, prefix + "public/" + p.relative_to(pub).as_posix())

    # audits
    ap_set = approved()
    report += audit_zip(src, ap_set, f"loef-{VERSION}/", allow_raw=True)
    report += audit_zip(site_zip, ap_set, "leof/", allow_raw=False)
    report += audit_zip(ds_zip, ap_set, prefix, allow_raw=False)
    # Give the export a throwaway git index so the guard applies the repository .gitignore (e.g. __pycache__
    # written by the build) exactly as it does in a checkout. Nothing is committed.
    subprocess.run(["git", "init", "-q"], cwd=tmp, check=True, capture_output=True)
    g = subprocess.run([py, "scripts/repo_guard.py", "--site", str(site_out)], cwd=tmp, capture_output=True, text=True)
    report.append("== repository guard (exported source tree + built site)")
    report += ["  " + l for l in g.stdout.strip().splitlines()]
    # history audit: every object reachable from the ref
    parents = run(["git", "rev-list", "--parents", "-n", "1", args.ref], text=True).stdout.split()
    objs = run(["git", "rev-list", "--objects", args.ref], text=True).stdout.splitlines()
    commits = run(["git", "rev-list", args.ref], text=True).stdout.split()
    hist_problems, img_paths, img_blobs = [], set(), set()
    for ln in objs:
        parts = ln.split(" ", 1)
        if len(parts) == 2 and Path(parts[1]).suffix.lower() in IMAGE_EXT:
            img_paths.add(parts[1]); img_blobs.add(parts[0])
            if parts[1] not in ap_set:
                hist_problems.append(f"history image not approved: {parts[1]}")
            if hashlib.sha256(run(["git", "cat-file", "blob", parts[0]]).stdout).hexdigest() in RETIRED:
                hist_problems.append(f"history contains retired photographic logo: {parts[1]}")
        if len(parts) == 2 and Path(parts[1]).suffix.lower() in TEXT_SUFFIX:
            txt = run(["git", "cat-file", "blob", parts[0]]).stdout.decode("utf-8", "ignore")
            if avatar_hash.find_in_text(txt, BLOCKLIST):
                hist_problems.append(f"history contains a retired avatar id/URL: {parts[1]}")
        if len(parts) == 2 and ("assets/players/" in parts[1]):
            hist_problems.append(f"history player path: {parts[1]}")
    if len(parents) != 1:
        hist_problems.append("release commit is not parentless")
    for c in commits:
        if avatar_hash.find_in_text(run(["git", "cat-file", "commit", c]).stdout.decode("utf-8", "ignore"), BLOCKLIST):
            hist_problems.append(f"commit message/metadata contains a retired avatar id/URL: {c}")
    report.append("== git history of " + args.ref)
    report.append(f"  commits reachable: {len(commits)} (parentless: {len(parents) == 1}); objects: {len(objs)}; image paths: {len(img_paths)}; image blobs: {len(img_blobs)}")
    report.append(f"  problems: {len(hist_problems)}")
    report += ["    - " + x for x in hist_problems[:40]]
    a = subprocess.run([py, "scripts/qa/acronym_check.py", "--site", str(site_out)], cwd=tmp, capture_output=True, text=True)
    report.append("== official acronym (LOEF) in exported source + built site")
    report += ["  " + l for l in a.stdout.strip().splitlines()]
    (out / "release-audit.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))

    # checksums
    sums = []
    for p in sorted(out.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            sums.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")
    return 0 if not any("<-- NOT APPROVED" in l or l.strip().startswith("- ") for l in report) and g.returncode == 0 and a.returncode == 0 and not hist_problems else 1


if __name__ == "__main__":
    sys.exit(main())
