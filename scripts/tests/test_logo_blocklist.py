#!/usr/bin/env python3
"""Tests for the rc3 logo blocklist (owner directive t23u section 4).

Run: python scripts/tests/test_logo_blocklist.py   (exit 0 = all pass). No network, works on temp copies.
Covers build_data.build_branding (blocked photo never used; locked roster keeps its emblem; a new Sleeper
avatar is only reported), branding_sync (never restores a retired photo; reports the new avatar for review),
public_allowlist (strips retired URLs) and the committed blocklist itself.

rc5 (SEN-LOEF-005): the committed blocklist holds only SHA-256 hashes, so these tests add a SYNTHETIC retired
avatar (made-up id, its hashes added to a temporary copy of the blocklist) for each locked roster and exercise
the real code against it. No real retired location is needed or stored.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import avatar_hash  # noqa: E402
import build_data  # noqa: E402
import branding_sync  # noqa: E402
import public_allowlist  # noqa: E402

BL_FILE = json.loads((ROOT / "data" / "branding" / "logo-blocklist.json").read_text())
BL = BL_FILE["rosters"]
results = []


def syn_url(rid: str) -> str:
    sid = hashlib.sha256(("loef-test-retired-" + rid).encode()).hexdigest()[:32]
    return "https://sleepercdn.com/uploads/" + sid + ".jpg"


def install_synthetic_blocklist(tmp: Path) -> Path:
    syn = json.loads(json.dumps(BL_FILE))
    for rid, e in syn["rosters"].items():
        u = syn_url(rid)
        e["blocked_avatar_url_sha256"] = e["blocked_avatar_url_sha256"] + [avatar_hash.h(u)]
        e["blocked_avatar_id_sha256"] = e["blocked_avatar_id_sha256"] + [avatar_hash.h(avatar_hash.avatar_id_of(u))]
    path = tmp / "logo-blocklist.json"
    path.write_text(json.dumps(syn))
    build_data.BLOCKLIST_PATH = path
    branding_sync.BLOCKLIST = path
    public_allowlist.BLOCKLIST = path
    public_allowlist._BL_CACHE.clear()
    avatar_hash.BLOCKLIST_PATH = path
    return path


def check(name, cond):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fake_bundle(rid: str, avatar_url: str):
    uid = BL[rid]["user_id"]
    users = [{"user_id": uid, "display_name": "Mgr" + rid, "avatar": None,
              "metadata": {"team_name": BL[rid]["team_name"], "avatar": avatar_url}}]
    rosters = [{"roster_id": int(rid), "owner_id": uid}]
    standings = [{"roster_id": int(rid), "owner_id": uid, "team_name": BL[rid]["team_name"],
                  "team_name_raw": BL[rid]["team_name"], "display_name": "Mgr" + rid}]
    return {"users": users, "rosters": rosters}, standings


def run_build(tmp: Path, rid: str, avatar_url: str):
    assets = tmp / "assets" / "franchises"
    (assets / rid).mkdir(parents=True, exist_ok=True)
    for n in ("logo.png", "logo.webp", "logo-128.png"):
        src = ROOT / "assets" / "franchises" / rid / n
        shutil.copy(src, assets / rid / n)
    cache = tmp / "cache"
    cache.mkdir(exist_ok=True)
    fname = avatar_url.rstrip("/").split("/")[-1]
    (cache / ("meta-" + fname)).write_bytes(b"\x89PNG\r\n\x1a\n" + b"planted-photo" * 50)  # a 'downloaded' photo
    build_data.ASSET_FR, build_data.AVATAR_CACHE, build_data.BRAND_OUT = assets, cache, tmp / "branding"
    (tmp / "branding").mkdir(exist_ok=True)
    before = {n: sha(assets / rid / n) for n in ("logo.png", "logo.webp", "logo-128.png")}
    latest, standings = fake_bundle(rid, avatar_url)
    branding = build_data.build_branding(latest, standings, [])
    after = {n: sha(assets / rid / n) for n in ("logo.png", "logo.webp", "logo-128.png")}
    return branding["franchises"][rid], before, after


def main() -> int:
    check("blocklist covers rosters 2, 3, 5, 6, 8", sorted(BL, key=int) == ["2", "3", "5", "6", "8"])
    check("every roster has blocked id/URL hashes and image hashes",
          all(e["blocked_avatar_id_sha256"] and len(e["blocked_avatar_url_sha256"]) == len(e["blocked_avatar_id_sha256"])
              and len(e["blocked_image_sha256"]) == 3 for e in BL.values()))
    raw_bl = (ROOT / "data" / "branding" / "logo-blocklist.json").read_text()
    check("blocklist stores no plaintext avatar id or URL (rc5)",
          not avatar_hash.URL_RE.search(raw_bl) and not avatar_hash.HEX_ID_RE.search(raw_bl)
          and not any(k in e for e in BL.values() for k in ("blocked_avatar_ids", "blocked_avatar_urls")))
    for rid, e in BL.items():
        for n in ("logo.png", "logo.webp", "logo-128.png"):
            p = ROOT / "assets" / "franchises" / rid / n
            check(f"roster {rid} {n} is not a retired photo", p.exists() and sha(p) not in e["blocked_image_sha256"])
        check(f"roster {rid} emblem.svg present", (ROOT / e["emblem_source"]).exists())

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        install_synthetic_blocklist(tmp)
        check("hashed matching: synthetic retired URL, its id, and other URL forms are blocked",
              all(avatar_hash.is_blocked(v) for v in (syn_url("2"), avatar_hash.avatar_id_of(syn_url("2")),
                  syn_url("2").replace("/uploads/", "/avatars/").replace(".jpg", ""), syn_url("2").replace(".jpg", ".png"))))
        check("hashed matching: an unknown avatar is not blocked",
              not avatar_hash.is_blocked("https://sleepercdn.com/uploads/ffffffffffffffffffffffffffffffff.jpg"))
        # 1. blocked URL reported by Sleeper -> emblem kept, URL dropped, files untouched
        fr, before, after = run_build(tmp, "2", syn_url("2"))
        check("build_data: blocked avatar -> temporary_original_emblem", fr["logo_source"] == "temporary_original_emblem")
        check("build_data: blocked avatar URL not recorded", fr["sleeper_source_url"] is None)
        check("build_data: emblem files untouched (cached photo ignored)", before == after)
        check("build_data: label 'Temporary original emblem'", fr.get("logo_label") == "Temporary original emblem")
        check("build_data: no unreviewed flag for a known-blocked URL", "sleeper_reported_avatar_unreviewed" not in fr)
        # 2. a NEW, unknown Sleeper avatar for a locked roster -> still emblem, only reported
        new_url = "https://sleepercdn.com/uploads/ffffffffffffffffffffffffffffffff.jpg"
        fr2, b2, a2 = run_build(tmp, "8", new_url)
        check("build_data: locked roster ignores a new avatar", fr2["logo_source"] == "temporary_original_emblem" and b2 == a2)
        check("build_data: new avatar flagged for owner review by hash only (no URL)",
              fr2.get("sleeper_reported_avatar_unreviewed") == avatar_hash.avatar_record(new_url) and new_url not in json.dumps(fr2))

        # 3. branding_sync: baseline still points at the retired photo and is approved
        fresh = {"franchises": {"8": dict(fr2)}}
        base = {"franchises": {"8": {"roster_id": 8, "display_name": "KalCraig", "logo": "assets/franchises/8/logo.png",
                                     "logo_source": "sleeper_metadata_avatar", "logo_temporary": False,
                                     "sleeper_source_url": syn_url("8"), "logo_approved": True}}}
        bpath, fpath, ppath = tmp / "base.json", tmp / "fresh.json", tmp / "pending.json"
        bpath.write_text(json.dumps(base))
        fpath.write_text(json.dumps(fresh))
        branding_sync.BRAND, branding_sync.PENDING = fpath, ppath
        branding_sync.sync_public_export = lambda b: None

        def no_restore(rid):
            raise AssertionError("restore_logo_files must not run for a locked roster")
        branding_sync.restore_logo_files = no_restore
        argv = sys.argv
        sys.argv = ["branding_sync.py", "--baseline", str(bpath)]
        try:
            rc = branding_sync.main()
        finally:
            sys.argv = argv
        out = json.loads(fpath.read_text())["franchises"]["8"]
        check("branding_sync: exit 0", rc == 0)
        check("branding_sync: retired photo URL not restored", out["sleeper_source_url"] is None)
        check("branding_sync: emblem kept", out["logo_source"] == "temporary_original_emblem")
        pend = json.loads(ppath.read_text())["pending"] if ppath.exists() else []
        check("branding_sync: new avatar listed in pending-logo-changes (by hash)",
              any(p.get("new_avatar_url_sha256") == avatar_hash.h(new_url) and p.get("roster_id") == 8 for p in pend))
        ptxt = ppath.read_text() if ppath.exists() else ""
        check("branding_sync: pending record carries no avatar URL or id (rc5)",
              not avatar_hash.URL_RE.search(ptxt) and not avatar_hash.HEX_ID_RE.search(ptxt) and new_url not in ptxt)
        # an older-format pending file with plaintext URLs is converted to hashes on the next run
        ppath.write_text(json.dumps({"pending": [{"roster_id": 2, "type": "avatar_change", "new_sleeper_avatar_url": syn_url("2")}]}))
        fpath.write_text(json.dumps(fresh))
        sys.argv = ["branding_sync.py", "--baseline", str(bpath)]
        try:
            branding_sync.main()
        finally:
            sys.argv = argv
        ptxt = ppath.read_text()
        pend2 = json.loads(ptxt)["pending"]
        check("branding_sync: an old plaintext pending record cannot reintroduce a retired URL",
              syn_url("2") not in ptxt and not avatar_hash.URL_RE.search(ptxt)
              and any(p.get("roster_id") == 2 and p.get("matches_retired_photo") is True for p in pend2))
        check("branding_sync: unreviewed flag removed from branding", "sleeper_reported_avatar_unreviewed" not in out)

        # 4. branding_sync refuses a fresh file that puts a blocked photo back
        bad = dict(fr2)
        bad.update({"logo_source": "sleeper_metadata_avatar", "sleeper_source_url": syn_url("8")})
        fpath.write_text(json.dumps({"franchises": {"8": bad}}))
        sys.argv = ["branding_sync.py", "--baseline", str(bpath)]
        try:
            branding_sync.main()
            refused = False
        except SystemExit:
            refused = True
        finally:
            sys.argv = argv
        check("branding_sync: refuses a blocked photo in fresh branding", refused)

        # 5. public_allowlist strips avatars from raw users (rc5: every metadata.avatar) and retired URLs from derived data
        removed = []
        users = [{"user_id": BL["5"]["user_id"], "display_name": "x",
                  "metadata": {"team_name": "t", "avatar": syn_url("5")}}]
        out = public_allowlist.filter_obj(users, "users", removed, "test")
        check("public_allowlist: raw users.metadata.avatar stripped", "avatar" not in out[0]["metadata"] and removed)
        removed = []
        users = [{"user_id": "1", "display_name": "x", "metadata": {"team_name": "t", "avatar": "https://sleepercdn.com/uploads/ffffffffffffffffffffffffffffffff.jpg"}}]
        out = public_allowlist.filter_obj(users, "users", removed, "test")
        check("public_allowlist: any users.metadata.avatar stripped (SEN-LOEF-011)", "avatar" not in out[0]["metadata"] and removed)
        removed = []
        derived = public_allowlist._deep_personal({"rows": [{"sleeper_source_url": syn_url("6")}]},
                                                  removed, "test", "x")
        check("public_allowlist: derived retired URL nulled", derived["rows"][0]["sleeper_source_url"] is None and removed)

    failed = [n for n, ok in results if not ok]
    print(f"logo-blocklist tests: {len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
