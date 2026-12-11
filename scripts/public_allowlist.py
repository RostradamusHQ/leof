#!/usr/bin/env python3
"""Explicit public-data field allowlists (rc2; extended in rc3).

rc3 additions: personal/contact keys are rejected at any depth (not only at the top level), every file
under data/raw must match a known entity (unknown files fail), and retired Sleeper team photos listed in
data/branding/logo-blocklist.json are stripped from users.metadata.avatar and from derived data.
The retained manager identifiers and the reason each is kept are listed in MANAGER_IDENTIFIERS below
and in docs/PUBLIC-DATA-INVENTORY.md.

Re-applies the allowlists below to every file under data/raw/ so that no field outside the list can
reach the public repository, even if a file was written by an older version of the pipeline.
Run automatically by scripts/pull_sleeper.py after build_data.py. Safe to run repeatedly.

Usage: python scripts/public_allowlist.py [--check]
  --check   report fields that would be removed and exit 1 if any are found (used by the CI guard)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PUBLIC = ROOT / "data" / "public"

# Derived public datasets (data/public) are built from data/raw. These Sleeper passthrough keys are
# removed wherever they appear: losers-bracket "original" roster references (unused by the site) and the
# Sleeper league avatar id (the league crest is the approved LOEF crest in assets/).
DERIVED_DROP_KEYS = {"t1_original", "t2_original", "creator", "consenter_ids", "picked_by", "co_owners"}
DERIVED_DROP_TOP = {"seasons.json": {"avatar"}}

# entity -> allowed top-level fields
ALLOW = {
    "league": {"league_id", "name", "season", "status", "total_rosters", "previous_league_id", "draft_id",
               "sport", "season_type", "roster_positions", "scoring_settings", "settings", "metadata"},
    "users": {"user_id", "display_name", "is_owner", "is_bot", "league_id", "metadata"},
    "rosters": {"roster_id", "owner_id", "league_id", "players", "starters", "reserve", "taxi", "keepers",
                "settings", "metadata"},
    "matchups": {"roster_id", "matchup_id", "points", "custom_points", "starters", "starters_points",
                 "players", "players_points"},
    "bracket": {"r", "m", "t1", "t2", "w", "l", "t1_from", "t2_from", "p"},
    "draft": {"draft_id", "type", "status", "season", "season_type", "league_id", "start_time", "last_picked",
              "created", "settings", "metadata"},
    "draft_picks": {"draft_id", "pick_no", "round", "draft_slot", "roster_id", "player_id", "is_keeper", "metadata"},
    "transactions": {"transaction_id", "type", "status", "leg", "roster_ids", "adds", "drops", "draft_picks",
                     "waiver_budget", "created", "status_updated"},
    "traded_picks": {"season", "round", "roster_id", "owner_id", "previous_owner_id"},
}
# nested metadata allowlists: entity -> allowed metadata keys (None = keep all non-private keys)
META_ALLOW = {
    "league": {"auto_continue", "continued", "keeper_deadline", "latest_league_winner_roster_id"},
    "users": {"team_name"},          # rc5 (SEN-LOEF-011): metadata.avatar is no longer published (logos are resolved and locked)
    "rosters": {"record", "streak"},
    "draft": {"name", "scoring_type", "description"},
    "draft_picks": {"first_name", "last_name", "position", "team", "player_id", "status"},
}
PRIVATE_PREFIXES = ("allow_pn", "restrict_pn", "allow_sms", "p_nick_")
# Keys that must never appear at any depth in data/raw or data/public.
PERSONAL_ANY_DEPTH = {"email", "email_address", "phone", "phone_number", "contact", "contact_email",
                      "contact_phone", "creator", "consenter_ids", "picked_by", "co_owners", "real_name",
                      "first_name_owner", "last_name_owner", "address", "birthdate", "token", "session"}
# Manager identifiers that are retained, and why (rc3, owner directive t23u section 6).
MANAGER_IDENTIFIERS = {
    "users.user_id": "links one manager's franchise across seasons (Sleeper issues a new league id each season)",
    "users.display_name": "public Sleeper handle shown as the manager name where no team name exists (owner-approved)",
    "users.metadata.team_name": "the franchise name shown on the site",
    "users.is_owner / is_bot": "Sleeper league-role flags; used only to keep bots out of the franchise list",
    "rosters.owner_id": "joins a roster to its manager (users.user_id)",
    "rosters.roster_id": "the stable franchise number used for every join (matchups, brackets, drafts, trades)",
    "traded_picks.owner_id / previous_owner_id": "roster ids (not user ids) of the pick's current and previous holder",
    "transactions.roster_ids": "roster ids involved in a completed transaction",
}
BLOCKLIST = ROOT / "data" / "branding" / "logo-blocklist.json"


sys.path.insert(0, str(ROOT / "scripts"))
import avatar_hash  # noqa: E402  rc5 (SEN-LOEF-005): hashed blocklist

_BL_CACHE: dict = {}


def _blocklist() -> dict:
    if "bl" not in _BL_CACHE:
        _BL_CACHE["bl"] = avatar_hash.load(BLOCKLIST)
    return _BL_CACHE["bl"]


def is_retired(v) -> bool:
    return isinstance(v, str) and len(v) >= 32 and avatar_hash.is_blocked(v, _blocklist())


def _deep_personal(v, removed, where, path):
    if isinstance(v, list):
        return [_deep_personal(x, removed, where, path) for x in v]
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if k.lower() in PERSONAL_ANY_DEPTH or k.lower().startswith(PRIVATE_PREFIXES):
                removed.append(f"{where}: {path}.{k} (personal key at depth)")
                continue
            out[k] = _deep_personal(x, removed, where, f"{path}.{k}")
        return out
    if is_retired(v):
        removed.append(f"{where}: {path} (retired Sleeper team photo URL)")
        return None
    return v


def entity_for(path: Path) -> str | None:
    name = path.name
    if path.parent.name == "matchups":
        return "matchups"
    if path.parent.name == "transactions":
        return "transactions"
    return {
        "league.json": "league", "users.json": "users", "rosters.json": "rosters",
        "winners_bracket.json": "bracket", "losers_bracket.json": "bracket",
        "draft.json": "draft", "draft_picks.json": "draft_picks", "traded_picks.json": "traded_picks",
    }.get(name)


def filter_obj(obj, entity, removed, where):
    if isinstance(obj, list):
        return [filter_obj(x, entity, removed, where) for x in obj]
    if not isinstance(obj, dict):
        return obj
    allowed = ALLOW[entity]
    out = {}
    for k, v in obj.items():
        if k not in allowed:
            removed.append(f"{where}: {entity}.{k}")
            continue
        if k == "metadata" and isinstance(v, dict) and entity in META_ALLOW:
            mv = {}
            for mk, mvv in v.items():
                if mk in META_ALLOW[entity] and not mk.lower().startswith(PRIVATE_PREFIXES):
                    mv[mk] = mvv
                else:
                    removed.append(f"{where}: {entity}.metadata.{mk}")
            v = mv
        out[k] = _deep_personal(v, removed, where, f"{entity}.{k}")
    return out


def _drop(obj, keys, removed, where):
    if isinstance(obj, list):
        return [_drop(x, keys, removed, where) for x in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in keys:
                removed.append(f"{where}: {k}")
                continue
            out[k] = _drop(v, keys, removed, where)
        return out
    return obj


def clean_public(check: bool) -> tuple[int, list[str]]:
    removed: list[str] = []
    n = 0
    for f in sorted(PUBLIC.rglob("*.json")):
        data = json.loads(f.read_text())
        keys = set(DERIVED_DROP_KEYS) | DERIVED_DROP_TOP.get(f.name, set()) if f.parent == PUBLIC else set(DERIVED_DROP_KEYS)
        new = _drop(data, keys, removed, str(f.relative_to(ROOT)))
        new = _deep_personal(new, removed, str(f.relative_to(ROOT)), f.name)
        n += 1
        if not check and new != data:
            f.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n")
    return n, removed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    removed: list[str] = []
    n = 0
    for f in sorted(RAW.rglob("*.json")):
        if f.name == "fetch-meta.json":
            continue
        entity = entity_for(f)
        if entity is None:
            removed.append(f"{f.relative_to(ROOT)}: unexpected file in data/raw")
            continue
        data = json.loads(f.read_text())
        new = filter_obj(data, entity, removed, str(f.relative_to(ROOT)))
        n += 1
        if not args.check and new != data:
            f.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n")
    pn, prem = clean_public(args.check)
    removed += prem
    n += pn
    print(f"public-allowlist: checked {n} files; {len(removed)} field(s) outside the allowlist")
    for r in removed[:50]:
        print("  -", r)
    return 1 if (args.check and removed) else 0


def main_apply() -> int:
    """Programmatic entry used by pull_sleeper.py: apply (not just check)."""
    import sys as _s
    argv = _s.argv
    _s.argv = [argv[0]]
    try:
        return main()
    finally:
        _s.argv = argv


if __name__ == "__main__":
    sys.exit(main())
