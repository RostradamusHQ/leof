#!/usr/bin/env python3
"""Official acronym check (rc3): the league is the League of Extraordinary Footballers, LOEF.

Fails if display text anywhere in the public output or the documentation uses the withdrawn acronym
(LEOF, L.E.O.F., Leof). Technical identifiers that legitimately keep the legacy spelling are allowed and
listed in docs/ACRONYM-INVENTORY.md: the repository name and /leof/ base path (lowercase "leof"), file
names such as leof.css / leof-crest-*.png / leofdata.py, and the QA environment variables LEOF_ROOT,
LEOF_SITE, LEOF_RAW_DUMP, LEOF_QA_OUT.

Usage: python scripts/qa/acronym_check.py [--site _site]   (exit 1 on any display LEOF)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BAD = re.compile(r"L\.E\.O\.F\.?|\bLEOF\b(?!_(?:ROOT|SITE|RAW_DUMP|QA_OUT)\b)|\bLeof\b")
TEXT_EXT = {".html", ".md", ".py", ".js", ".css", ".yml", ".yaml", ".txt", ".svg", ".json", ".xml", ".webmanifest"}
# Historical evidence copied verbatim from earlier releases, and the inventory that quotes the old forms.
EXEMPT = ("docs/qa/results/", "docs/ACRONYM-INVENTORY.md", "scripts/qa/acronym_check.py")


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT,
                             capture_output=True, check=True).stdout.decode()
        return [ROOT / p for p in out.split("\0") if p]
    except Exception:
        sys.path.insert(0, str(ROOT / "scripts"))
        from repo_guard import _gitignore_fallback
        return _gitignore_fallback(ROOT)


def scan(files, base: Path, exempt=()) -> list[str]:
    hits = []
    for f in files:
        if not f.is_file() or f.suffix.lower() not in TEXT_EXT:
            continue
        rel = f.relative_to(base).as_posix()
        if rel.startswith(exempt):
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for m in BAD.finditer(line):
                hits.append(f"{rel}:{i}: {line[max(0, m.start() - 40):m.end() + 40].strip()}")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", action="append", default=[], help="built site directory (repeatable)")
    a = ap.parse_args()
    hits = scan(tracked_files(), ROOT, EXEMPT)
    n_site = 0
    for s in a.site:
        sp = Path(s).resolve()
        files = [p for p in sp.rglob("*") if p.is_file()]
        n_site += len(files)
        hits += [f"[site {s}] {h}" for h in scan(files, sp)]
    print(f"acronym-check: repository files + {n_site} built-site files scanned; display LEOF occurrences: {len(hits)}")
    for h in hits[:60]:
        print("  -", h)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
