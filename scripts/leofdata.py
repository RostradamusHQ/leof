"""Shared helpers for LOEF Sleeper archive work. No network I/O here."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Detroit")

USER_META_KEEP = {"team_name", "avatar"}
USER_META_STRIP = {
    "allow_pn",
    "allow_sms",
    "league_report_pn",
    "mascot_message",
    "mention_pn",
    "player_like_pn",
    "player_nickname_update",
    "show_mascots",
    "team_name_update",
    "trade_block_pn",
    "transaction_commissioner",
    "transaction_free_agent",
    "transaction_trade",
    "transaction_waiver",
    "user_message_pn",
}

SENSITIVE_FIELD_NAMES = USER_META_STRIP | {
    "email",
    "phone",
    "phone_number",
    "real_name",
    "first_name_user",
    "birth_date",
    "birth_city",
    "high_school",
    "password",
    "token",
    "secret",
    "ssn",
}

# Known, documented official-PF discrepancies (rc5, SEN-LOEF-001). Keyed by exact season and roster; the value is
# the exact difference "official roster fpts minus the sum of regular-season weekly matchup points", which has
# stayed the same at every refresh (docs/DATA-NOTES.md). Only that exact difference for that season and roster is a
# warning; any other difference fails validation once the season is complete. Official values are never changed.
KNOWN_PF_DIFFERENCES = {
    ("2026", 1): 0.50,
    ("2026", 2): -1.00,
    ("2026", 5): 0.50,
}


def regular_season_weeks(league: dict):
    """Number of regular-season weeks, from the league settings (playoff_week_start - 1); None if unknown."""
    pws = (league.get("settings") or {}).get("playoff_week_start")
    try:
        pws = int(pws)
    except (TypeError, ValueError):
        return None
    return pws - 1 if pws > 1 else None


def load_json(path: Path):
    with path.open() as f:
        return json.load(f)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})


def ms_to_local(ms) -> str | None:
    if not ms:
        return None
    try:
        dt = datetime.fromtimestamp(int(ms) / 1000, tz=TZ)
    except (TypeError, ValueError, OSError, OverflowError):
        return None
    return dt.strftime("%Y-%m-%d %H:%M:%S %Z")


def fpts_from_settings(settings: dict, key: str = "fpts") -> float:
    if not settings:
        return 0.0
    whole = settings.get(key) or 0
    dec = settings.get(f"{key}_decimal") or 0
    return float(whole) + float(dec) / 100.0


def rounded(n: float, digits: int = 2) -> float:
    return round(float(n) + 0.0, digits)


def display_text(value: str | None) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def sanitize_user(user: dict) -> dict:
    # rc2 allowlist: the personal Sleeper profile avatar (user.avatar) is a person's image and is not published.
    # metadata.avatar is the team logo uploaded for the league and is kept for branding provenance.
    meta = user.get("metadata") or {}
    clean_meta = {k: v for k, v in meta.items() if k in USER_META_KEEP}
    return {
        "user_id": user.get("user_id"),
        "display_name": user.get("display_name"),
        "is_owner": user.get("is_owner"),
        "is_bot": user.get("is_bot"),
        "league_id": user.get("league_id"),
        "metadata": clean_meta,
    }


def sanitize_draft_pick(pick: dict) -> dict:
    meta = pick.get("metadata") or {}
    return {
        "draft_id": pick.get("draft_id"),
        "pick_no": pick.get("pick_no"),
        "round": pick.get("round"),
        "draft_slot": pick.get("draft_slot"),
        "roster_id": pick.get("roster_id"),
        "player_id": pick.get("player_id"),
        "is_keeper": pick.get("is_keeper"),
        "metadata": {
            "first_name": meta.get("first_name"),
            "last_name": meta.get("last_name"),
            "position": meta.get("position"),
            "team": meta.get("team"),
            "player_id": meta.get("player_id"),
            "status": meta.get("status"),
        },
    }


def player_label(player_id, catalog: dict, fallback: dict | None = None) -> dict:
    pid = str(player_id) if player_id is not None else ""
    entry = catalog.get(pid) if catalog else None
    first = last = full = position = team = None
    if isinstance(entry, dict):
        first = entry.get("first_name")
        last = entry.get("last_name")
        full = entry.get("full_name") or " ".join(x for x in (first, last) if x)
        position = entry.get("position")
        team = entry.get("team")
    if fallback:
        first = first or fallback.get("first_name")
        last = last or fallback.get("last_name")
        position = position or fallback.get("position")
        team = team or fallback.get("team")
        if not full:
            full = " ".join(x for x in (first, last) if x)
    if not full:
        full = f"Unknown player ({pid})" if pid else "Unknown player"
    return {
        "player_id": pid,
        "full_name": full,
        "position": position,
        "team": team,
    }


def used_player_record(player_id, catalog: dict, fallback: dict | None = None) -> dict:
    label = player_label(player_id, catalog, fallback)
    # Public athlete identity only — no birth, school, or injury fields.
    return label


# Stable franchise colors assigned by roster_id (not NFL trademarks).
# Each pair is (primary, accent) as hex.
FRANCHISE_COLORS = {
    # Jewel tones that sit on the crest's near-black purple and share gold/cream/bronze accents.
    # rc3: rosters 2, 3, 5, 6, 8 match their temporary original emblem colour pairs (owner decision).
    1: {"primary": "#2A1440", "accent": "#D4A537", "on_primary": "#F0E0B8", "name": "Imperial Purple and Gold"},
    2: {"primary": "#5C1530", "accent": "#E8D5A3", "on_primary": "#F0E0B8", "name": "Burgundy and Champagne"},
    3: {"primary": "#1C3A2A", "accent": "#D4A537", "on_primary": "#F0E0B8", "name": "Forest and Gold"},
    4: {"primary": "#1A1A3A", "accent": "#C5C0D0", "on_primary": "#F0E0B8", "name": "Indigo and Silver"},
    5: {"primary": "#6B1220", "accent": "#D9DEE6", "on_primary": "#F0E0B8", "name": "Crimson and Silver"},
    6: {"primary": "#16383A", "accent": "#E07A2E", "on_primary": "#F0E0B8", "name": "Teal and Ember"},
    7: {"primary": "#2B1A14", "accent": "#D4A537", "on_primary": "#F0E0B8", "name": "Espresso and Gold"},
    8: {"primary": "#4A1035", "accent": "#8EC5E8", "on_primary": "#F0E0B8", "name": "Wine and Forget-me-not Blue"},
    9: {"primary": "#1A2838", "accent": "#C4B8A0", "on_primary": "#F0E0B8", "name": "Steel and Parchment"},
    10: {"primary": "#3E240C", "accent": "#D4A537", "on_primary": "#F0E0B8", "name": "Bronze and Gold"},
    11: {"primary": "#14301C", "accent": "#E8D5A3", "on_primary": "#F0E0B8", "name": "Hunter and Champagne"},
    12: {"primary": "#1A1650", "accent": "#D4A537", "on_primary": "#F0E0B8", "name": "Royal and Gold"},
}

_MONOGRAM_STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "it"}


def franchise_colors(roster_id: int) -> dict:
    return dict(FRANCHISE_COLORS.get(int(roster_id), {
        "primary": "#0B1F3A",
        "accent": "#C9A84C",
        "on_primary": "#F4ECD8",
        "name": "Navy and Gold",
    }))


def monogram(team_name: str | None, display_name: str | None, roster_id: int) -> str:
    name = display_text(team_name)
    words = [w for w in re.findall(r"[A-Za-z0-9]+", name) if w.lower() not in _MONOGRAM_STOP]
    if not words:
        words = re.findall(r"[A-Za-z0-9]+", name)
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    if words:
        w = words[0]
        return (w[:2] if len(w) >= 2 else w).upper()
    d = display_text(display_name)
    letters = re.findall(r"[A-Za-z0-9]+", d)
    if letters:
        w = letters[0]
        return (w[:2] if len(w) >= 2 else w).upper()
    return f"F{int(roster_id)}"


def matchup_path(season, week, roster_a, roster_b) -> str:
    """Canonical shareable path: season + week + roster IDs (ascending), never team names."""
    lo, hi = sorted((int(roster_a), int(roster_b)))
    return f"seasons/{int(season)}/week-{int(week)}/roster-{lo}-vs-roster-{hi}.html"


def rivalry_path(roster_a, roster_b) -> str:
    lo, hi = sorted((int(roster_a), int(roster_b)))
    return f"rivalries/{lo}-vs-{hi}.html"


def trade_path(transaction_id) -> str:
    return f"trades/{transaction_id}.html"


def player_path(player_id) -> str:
    return f"players/{player_id}.html"
