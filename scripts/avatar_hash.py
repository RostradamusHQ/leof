#!/usr/bin/env python3
"""rc5 (SEN-LOEF-005): hashed matching of retired Sleeper avatars.

The logo blocklist (data/branding/logo-blocklist.json) no longer lists where the retired photographs live. It
stores only SHA-256 hashes:
  blocked_avatar_id_sha256   sha256 of the Sleeper avatar/upload id (the 32-hex name, without extension)
  blocked_avatar_url_sha256  sha256 of the exact avatar URL string
  blocked_image_sha256       sha256 of the image bytes (unchanged since rc3)
A value (a URL or an id) is blocked when the hash of the value, or the hash of the avatar id it contains, is
listed. Text is scanned by hashing every 32-hex token and every http(s) URL in it, so a retired location is
recognised without storing it in plaintext anywhere in the repository.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCKLIST_PATH = ROOT / "data" / "branding" / "logo-blocklist.json"
HEX_ID_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")
URL_RE = re.compile(r"https?://[^\s\"'<>()\\]+")


def h(value: str) -> str:
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()


def avatar_id_of(value: str) -> str | None:
    """The Sleeper avatar/upload id inside a URL (last path segment without extension) or the id itself."""
    if not value or not isinstance(value, str):
        return None
    last = value.strip().split("?")[0].split("#")[0].rstrip("/").split("/")[-1]
    stem = last.split(".")[0]
    return stem.lower() if HEX_ID_RE.fullmatch(stem) else None


def load(path: Path | None = None) -> dict:
    p = path or BLOCKLIST_PATH
    if not p.exists():
        return {}
    return json.loads(p.read_text()).get("rosters", {})


def hash_sets(blocklist: dict) -> tuple[set, set, set]:
    ids = {x for e in blocklist.values() for x in e.get("blocked_avatar_id_sha256", [])}
    urls = {x for e in blocklist.values() for x in e.get("blocked_avatar_url_sha256", [])}
    imgs = {x for e in blocklist.values() for x in e.get("blocked_image_sha256", [])}
    return ids, urls, imgs


def is_blocked(value, blocklist: dict | None = None) -> bool:
    if not value or not isinstance(value, str):
        return False
    ids, urls, _ = hash_sets(load() if blocklist is None else blocklist)
    if h(value) in urls or h(value) in ids:
        return True
    aid = avatar_id_of(value)
    return bool(aid and h(aid) in ids)


def roster_of(value, blocklist: dict | None = None):
    """Roster id whose retired photo this value refers to (or None)."""
    bl = load() if blocklist is None else blocklist
    for rid, e in bl.items():
        if is_blocked(value, {rid: e}):
            return rid
    return None


def find_in_text(text: str, blocklist: dict | None = None) -> list[str]:
    """Hashes (never the plaintext) of retired avatar ids/URLs found in a text."""
    bl = load() if blocklist is None else blocklist
    ids, urls, _ = hash_sets(bl)
    if not ids and not urls:
        return []
    hits = []
    for m in HEX_ID_RE.finditer(text):
        hv = h(m.group(0).lower())
        if hv in ids:
            hits.append(hv)
    for m in URL_RE.finditer(text):
        hv = h(m.group(0))
        if hv in urls:
            hits.append(hv)
    return sorted(set(hits))


def avatar_record(value: str | None) -> dict:
    """Hash-only description of a Sleeper avatar for pending-change records (no URL is stored)."""
    if not value:
        return {"avatar_url_sha256": None, "avatar_id_sha256": None}
    aid = avatar_id_of(value)
    return {"avatar_url_sha256": h(value), "avatar_id_sha256": h(aid) if aid else None}
