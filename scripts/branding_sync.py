#!/usr/bin/env python3
"""Branding sync with protection for approved franchise logos (rc2; rc3 adds the logo blocklist).

rc3: rosters listed in data/branding/logo-blocklist.json are locked to their temporary original emblem.
Their retired Sleeper photos are never restored or re-downloaded; a new Sleeper avatar for such a roster
is only reported in data/branding/pending-logo-changes.json for owner review.

Runs after build_data.py has produced a fresh ``data/branding/franchises.json``. It compares that
fresh file with the committed branding snapshot (git HEAD) and enforces:

* A franchise whose logo is marked ``logo_approved: true`` is never overwritten by a temporary
  monogram and never silently replaced by a different Sleeper avatar.
* If Sleeper reports a different team avatar for an approved logo, the existing logo files and
  branding entry are restored and the change is recorded in
  ``data/branding/pending-logo-changes.json`` so the refresh pull request flags it for owner approval.
* Team-name / display-name changes from Sleeper flow through normally (they are data, not logos).
* A franchise with ``logo_override`` set in the committed branding (owner-chosen logo, e.g. a monogram)
  keeps that override and its committed logo files on every refresh.
* Franchises without an approved logo may receive a new Sleeper avatar, but never a temporary
  monogram in place of an existing non-temporary logo.

Usage: python scripts/branding_sync.py [--baseline FILE] [--dry-run]
The baseline defaults to the committed version of data/branding/franchises.json (git show HEAD:...).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "data" / "branding" / "franchises.json"
PENDING = ROOT / "data" / "branding" / "pending-logo-changes.json"
LOGO_FIELDS = ("logo", "logo_source", "logo_temporary", "sleeper_source_url", "logo_override",
               "logo_approved", "logo_sha256", "notes", "logo_label", "logo_small")


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


BLOCKLIST = ROOT / "data" / "branding" / "logo-blocklist.json"


def load_blocklist() -> dict:
    import avatar_hash  # rc5: hashed blocklist (SEN-LOEF-005)
    return avatar_hash.load(BLOCKLIST)


def _scrub(entry: dict) -> dict:
    """rc5 (SEN-LOEF-005): a pending record never carries an avatar location. Any URL or 32-hex avatar id in a
    value (including records written by an older version) is replaced by its SHA-256."""
    import avatar_hash
    out = {}
    for k, v in entry.items():
        if k in ("new_sleeper_avatar_url", "approved_logo_source_url"):
            rec = avatar_hash.avatar_record(v)
            pre = "new_avatar" if k.startswith("new") else "approved_avatar"
            out[pre + "_url_sha256"] = rec["avatar_url_sha256"]
            if k.startswith("new"):
                out["new_avatar_id_sha256"] = rec["avatar_id_sha256"]
                out["matches_retired_photo"] = avatar_hash.is_blocked(v)
            continue
        if isinstance(v, str) and (avatar_hash.URL_RE.search(v) or avatar_hash.HEX_ID_RE.search(v)):
            v = "sha256:" + avatar_hash.h(v)
        out[k] = v
    return out


def load_baseline(path: str | None):
    if path:
        p = Path(path)
        return json.loads(p.read_text()) if p.exists() else None
    try:
        out = subprocess.run(["git", "show", "HEAD:data/branding/franchises.json"], cwd=ROOT,
                             capture_output=True, check=True)
        return json.loads(out.stdout)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def logo_files(rid: str):
    d = ROOT / "assets" / "franchises" / rid
    return [d / n for n in ("logo.png", "logo.webp", "logo-128.png")]


def restore_logo_files(rid: str) -> bool:
    """Restore committed logo files for a franchise from git HEAD."""
    ok = True
    for f in logo_files(rid):
        rel = f.relative_to(ROOT).as_posix()
        try:
            out = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, check=True)
            f.write_bytes(out.stdout)
        except (subprocess.CalledProcessError, FileNotFoundError):
            ok = False
    return ok


def sync_public_export(branding) -> None:
    """Keep the logo fields of data/public/franchises.json/.csv equal to data/branding/franchises.json."""
    import csv
    pub = ROOT / "data" / "public" / "franchises.json"
    keys = ("logo", "logo_source", "logo_temporary", "logo_label", "notes", "sleeper_source_url",
            "primary", "accent", "on_primary", "color_name")   # rc4: colours are locked branding too
    if pub.exists():
        data = json.loads(pub.read_text())
        rows = data["franchises"] if isinstance(data, dict) and "franchises" in data else data
        for row in rows:
            src = branding["franchises"].get(str(row.get("roster_id")))
            if src:
                for k in keys:
                    if k in src:
                        row[k] = src[k]
        pub.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    csvp = ROOT / "data" / "public" / "franchises.csv"
    if csvp.exists():
        with csvp.open(newline="") as fh:
            reader = csv.DictReader(fh)
            fields = reader.fieldnames
            rows = list(reader)
        for row in rows:
            src = branding["franchises"].get(str(row.get("roster_id")))
            if src:
                for k in keys:
                    if k in src and k in row:
                        row[k] = "" if src[k] is None else str(src[k])
        with csvp.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", help="baseline branding JSON (default: git HEAD version)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    fresh = json.loads(BRAND.read_text())
    base = load_baseline(args.baseline)
    if base is None:
        print("branding-sync: no baseline branding found; nothing to protect")
        return 0
    pending = []
    notes = []
    blocklist = load_blocklist()
    import avatar_hash

    def is_blocked(u):
        return avatar_hash.is_blocked(u, blocklist)
    for rid, old in base["franchises"].items():
        new = fresh["franchises"].get(rid)
        if new is None:
            continue
        # rc4: a changed Sleeper team name or manager name is recorded for the owner to review.
        for fld in ("team_name", "display_name"):
            if (old.get(fld) or None) != (new.get(fld) or None):
                pending.append({
                    "roster_id": int(rid),
                    "type": "name_change",
                    "field": fld,
                    "approved_value": old.get(fld),
                    "sleeper_now_reports": new.get(fld),
                    "status": "recorded for owner review",
                    "note": "Official Sleeper data (shown in standings and history). It does not change the locked logo, colours or branding.",
                })
        if rid in blocklist or new.get("logo_source") == "temporary_original_emblem":
            # rc3: roster locked to its temporary original emblem. The blocked Sleeper photo is never
            # restored, even if the baseline still references it; a new Sleeper avatar is only reported.
            unreviewed = new.pop("sleeper_reported_avatar_unreviewed", None)
            if new.get("logo_source") != "temporary_original_emblem" or is_blocked(new.get("sleeper_source_url")):
                raise SystemExit(f"branding-sync: roster {rid} is locked by logo-blocklist.json but the fresh branding "
                                 f"is not the temporary original emblem; refusing to continue")
            if "logo_approved" in old:
                new["logo_approved"] = old["logo_approved"]
            h = sha256(ROOT / (new.get("logo") or f"assets/franchises/{rid}/logo.png"))
            bad = set(blocklist.get(rid, {}).get("blocked_image_sha256", []))
            if h in bad:
                raise SystemExit(f"branding-sync: roster {rid} logo matches a blocked photographic image")
            if h:
                new["logo_sha256"] = h
            if unreviewed:
                if isinstance(unreviewed, str):  # older build_data output: convert to hashes
                    unreviewed = avatar_hash.avatar_record(unreviewed)
                pending.append({
                    "roster_id": int(rid),
                    "type": "avatar_change",
                    "team_name": new.get("team_name"),
                    "manager": new.get("display_name"),
                    "locked_emblem": new.get("logo"),
                    "new_avatar_url_sha256": unreviewed.get("avatar_url_sha256"),
                    "new_avatar_id_sha256": unreviewed.get("avatar_id_sha256"),
                    "matches_retired_photo": False,
                    "how_to_view": "Open the league in the Sleeper app and look at this team's current avatar. "
                                   "The image location is not stored here (SEN-LOEF-005).",
                    "status": "pending owner review (roster locked to its temporary original emblem)",
                    "how_to_approve": "Only if the new image is original artwork the owner approves: add it under assets/franchises/%s/, "
                                      "update logo-blocklist.json and approved-images.txt, and remove this entry." % rid,
                })
            notes.append(f"roster {rid}: kept temporary original emblem (logo-blocklist.json)")
            continue
        approved = bool(old.get("logo_approved"))
        old_url, new_url = old.get("sleeper_source_url"), new.get("sleeper_source_url")
        new_temp = bool(new.get("logo_temporary"))
        old_temp = bool(old.get("logo_temporary"))
        keep_old = False
        reason = None
        if approved and new_temp and not old_temp and not old.get("logo_override"):
            keep_old, reason = True, "refresh produced a temporary monogram for an approved logo"
        elif approved and old_url != new_url:
            keep_old, reason = True, "Sleeper team avatar changed for an approved logo"
        elif not old_temp and new_temp and not old.get("logo_override"):
            keep_old, reason = True, "refresh produced a temporary monogram in place of an existing logo"
        if old.get("logo_override"):
            # Owner-chosen logo (e.g. a monogram instead of a Sleeper photo). build_data.py rewrites the
            # branding file and the logo files on every refresh, so restore the committed entry and files.
            keep_old, reason = True, "owner logo_override in the committed branding"
        if keep_old:
            for k in LOGO_FIELDS:
                if k in old:
                    new[k] = old[k]
                else:
                    new.pop(k, None)
            if old.get("logo_override"):
                new["logo"] = old["logo_override"]
                new["logo_source"] = "override"
                new["logo_temporary"] = False
            if not args.dry_run:
                restore_logo_files(rid)
            if approved and old_url != new_url:
                rec = avatar_hash.avatar_record(new_url)
                pending.append({
                    "roster_id": int(rid),
                    "type": "avatar_change",
                    "team_name": new.get("team_name"),
                    "manager": old.get("display_name"),
                    "approved_logo": old.get("logo"),
                    "approved_avatar_url_sha256": avatar_hash.avatar_record(old_url)["avatar_url_sha256"],
                    "new_avatar_url_sha256": rec["avatar_url_sha256"],
                    "new_avatar_id_sha256": rec["avatar_id_sha256"],
                    "matches_retired_photo": is_blocked(new_url),
                    "how_to_view": "Open the league in the Sleeper app and look at this team's current avatar. "
                                   "The image location is not stored here (SEN-LOEF-005).",
                    "status": "pending owner approval (nothing was applied)",
                    "how_to_approve": "Replace assets/franchises/%s/logo*.{png,webp} with the new image, update sleeper_source_url and logo_sha256, and remove this entry." % rid,
                })
            notes.append(f"roster {rid}: kept existing logo ({reason})")
        else:
            # record hash of current logo for future comparisons
            h = sha256(ROOT / (new.get("logo") or f"assets/franchises/{rid}/logo.png"))
            if h:
                new["logo_sha256"] = h
            if "logo_approved" in old:
                new["logo_approved"] = old["logo_approved"]
    # rc4: the owner-approved branding is locked. Whatever happened above, every locked field of every
    # franchise (colours, monogram, logo fields) is restored from the committed baseline.
    import branding_lock
    for rid, old in base["franchises"].items():
        new = fresh["franchises"].get(rid)
        if new is None:
            continue
        # A baseline that still points at a retired/blocked photo must never bring it back: for such a
        # roster only the colour and monogram keys are restored; its logo fields stay the locked emblem.
        photo_back = rid in blocklist or is_blocked(old.get("sleeper_source_url"))
        for k in branding_lock.FRANCHISE_KEYS:
            if photo_back and k.startswith(("logo", "sleeper_source")):
                if k == "logo_approved" and "logo_approved" in old:
                    new[k] = old[k]
                continue
            if k in old:
                new[k] = old[k]
            else:
                new.pop(k, None)
        new.pop("sleeper_reported_avatar_unreviewed", None)
    fresh["motto"] = base.get("motto", fresh.get("motto"))
    if not args.dry_run:
        sync_public_export(fresh)
        BRAND.write_text(json.dumps(fresh, indent=2, ensure_ascii=False) + "\n")
        if PENDING.exists():
            # rc4: merge with what an earlier run of this refresh already recorded (idempotent re-runs).
            try:
                prev = json.loads(PENDING.read_text()).get("pending", [])
            except ValueError:
                prev = []
            prev = [_scrub(e) for e in prev]
            keyf = lambda e: json.dumps({k: e.get(k) for k in ("roster_id", "type", "field", "new_avatar_url_sha256", "sleeper_now_reports")}, sort_keys=True)
            seen = {keyf(e) for e in pending}
            pending = pending + [e for e in prev if keyf(e) not in seen]
        pending = [_scrub(e) for e in pending]
        if pending:
            PENDING.write_text(json.dumps({"pending": pending}, indent=2, ensure_ascii=False) + "\n")
        # rc4: an existing pending file is never deleted here (running branding_sync twice must not erase
        # what the first run recorded). build_data.main() starts each refresh from a clean slate.
    for n in notes:
        print("branding-sync:", n)
    print(f"branding-sync: {len(pending)} logo change(s) pending owner approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
