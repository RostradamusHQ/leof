#!/usr/bin/env python3
"""Approved-image gate (rc3): every image in the repository (and optionally a built site) must be on
scripts/approved-images.txt, and no image may match a retired photographic logo
(sha256 list in data/branding/logo-blocklist.json).

Usage: python scripts/approved_images_check.py [--site _site]    exit 1 on any failure
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from repo_guard import IMAGE_EXT, ROOT, approved_images, repo_files  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site")
    a = ap.parse_args()
    approved = approved_images()
    bl_path = ROOT / "data" / "branding" / "logo-blocklist.json"
    bl = json.loads(bl_path.read_text()).get("rosters", {}) if bl_path.exists() else {}
    bad = {h for e in bl.values() for h in e.get("blocked_image_sha256", [])}
    fails = []
    items = [(f, f.relative_to(ROOT).as_posix(), "") for f in repo_files() if f.suffix.lower() in IMAGE_EXT]
    if a.site:
        s = Path(a.site).resolve()
        items += [(p, p.relative_to(s).as_posix(), "[site] ") for p in s.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXT]
    for f, rel, tag in items:
        if rel not in approved:
            fails.append(f"{tag}image not on approved list: {rel}")
        if hashlib.sha256(f.read_bytes()).hexdigest() in bad:
            fails.append(f"{tag}retired photographic logo: {rel}")
    if not bl:
        fails.append("data/branding/logo-blocklist.json missing")
    print(f"approved-images: {len(items)} image file(s) checked against {len(approved)} approved paths and {len(bad)} retired hashes")
    for x in fails:
        print("  -", x)
    print("FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
