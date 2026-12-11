#!/usr/bin/env python3
"""Branding lock (rc4, owner directive t24u).

The owner has approved, and locks, all 12 franchises' logos, franchise colours, and the league branding
(crest, wordmark, VS shield, motto, palette). data/branding/branding-lock.json records the approved state.

  python scripts/branding_lock.py --check    exit 1 if anything locked differs from the manifest
  python scripts/branding_lock.py --write    OWNER ONLY: re-record the manifest after the owner has approved a
                                              branding change (see docs/BRANDING-ADMIN.md)

Locked: every file under assets/franchises/*/ and assets/brand/ (logos, emblems, crest, VS shield, favicon),
assets/fonts/ (typography), the CSS palette (every :root custom-property block of assets/css/leof.css),
the motto, the wordmark text in templates/base.html, and for each franchise: colours, colour name, monogram
and the logo fields in data/branding/franchises.json.
A Sleeper refresh never changes any of them: a changed Sleeper avatar or team name is only recorded in
data/branding/pending-logo-changes.json for the owner to review.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "data" / "branding" / "branding-lock.json"
BRAND = ROOT / "data" / "branding" / "franchises.json"
FILE_DIRS = ("assets/franchises", "assets/brand", "assets/fonts")
FRANCHISE_KEYS = ("primary", "accent", "on_primary", "color_name", "monogram", "logo", "logo_source",
                  "logo_temporary", "logo_override", "primary_override", "accent_override", "logo_approved",
                  "logo_small", "logo_label", "sleeper_source_url", "logo_sha256")
WORDMARK = "L.O.E.F."


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def locked_files(root: Path = ROOT) -> list[str]:
    out = []
    for d in FILE_DIRS:
        base = root / d
        if base.is_dir():
            out += [f.relative_to(root).as_posix() for f in base.rglob("*") if f.is_file()]
    return sorted(out)


def palette(root: Path = ROOT) -> str:
    css = (root / "assets/css/leof.css").read_text()
    blocks = re.findall(r":root\s*\{[^}]*\}", css)
    return hashlib.sha256("\n".join(blocks).encode()).hexdigest()


def motto_text(branding: dict) -> str:
    return branding.get("motto", "")


def snapshot(root: Path = ROOT) -> dict:
    b = json.loads((root / "data/branding/franchises.json").read_text())
    return {
        "version": 1,
        "approved_by": "Chad Simpson (repository owner)",
        "note": "Owner-approved and locked. Only the owner changes this file, on purpose, with scripts/branding_lock.py --write (docs/BRANDING-ADMIN.md).",
        "motto": motto_text(b),
        "wordmark": WORDMARK,
        "palette_sha256": palette(root),
        "files": {f: sha(root / f) for f in locked_files(root)},
        "franchises": {rid: {k: fr.get(k) for k in FRANCHISE_KEYS} for rid, fr in sorted(b["franchises"].items(), key=lambda x: int(x[0]))},
    }


def check(root: Path = ROOT, lock_path: Path | None = None) -> list[str]:
    lp = lock_path or (root / "data/branding/branding-lock.json")
    if not lp.exists():
        return ["data/branding/branding-lock.json is missing"]
    lock = json.loads(lp.read_text())
    now = snapshot(root)
    problems = []
    if now["motto"] != lock["motto"]:
        problems.append("motto changed")
    if now["wordmark"] != lock["wordmark"] or WORDMARK not in (root / "templates/base.html").read_text():
        problems.append("wordmark changed (templates/base.html)")
    if now["palette_sha256"] != lock["palette_sha256"]:
        problems.append("CSS palette (:root blocks of assets/css/leof.css) changed")
    for f in sorted(set(lock["files"]) | set(now["files"])):
        if f not in now["files"]:
            problems.append(f"locked file removed: {f}")
        elif f not in lock["files"]:
            problems.append(f"new file under a locked folder (not in the lock): {f}")
        elif now["files"][f] != lock["files"][f]:
            problems.append(f"locked file changed: {f}")
    for rid, want in lock["franchises"].items():
        have = now["franchises"].get(rid)
        if have is None:
            problems.append(f"franchise {rid} missing from data/branding/franchises.json")
            continue
        for k, v in want.items():
            if have.get(k) != v:
                problems.append(f"franchise {rid}: {k} changed ({v!r} -> {have.get(k)!r})")
    for rid in now["franchises"]:
        if rid not in lock["franchises"]:
            problems.append(f"franchise {rid} is not in the lock")
    return problems


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--write" in argv:
        # keep logo_sha256 in franchises.json equal to the logo file the owner approved
        b = json.loads(BRAND.read_text())
        for fr in b["franchises"].values():
            lp = ROOT / (fr.get("logo") or "")
            if lp.is_file():
                fr["logo_sha256"] = sha(lp)
        BRAND.write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n")
        LOCK.write_text(json.dumps(snapshot(), indent=2, ensure_ascii=False) + "\n")
        print(f"branding-lock: wrote {LOCK.relative_to(ROOT)} ({len(json.loads(LOCK.read_text())['files'])} files, 12 franchises)")
        return 0
    problems = check()
    if problems:
        print("branding-lock: FAILED. Locked, owner-approved branding differs from data/branding/branding-lock.json:")
        for p in problems[:40]:
            print("  -", p)
        print("If the owner approved this change on purpose, follow docs/BRANDING-ADMIN.md (Part 'Replace a logo'); otherwise undo it.")
        return 1
    lock = json.loads(LOCK.read_text())
    print(f"branding-lock: OK ({len(lock['files'])} locked files, {len(lock['franchises'])} franchises, palette, motto, wordmark)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
