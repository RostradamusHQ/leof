#!/usr/bin/env python3
"""Generate the temporary original franchise emblems (rc3, owner directive t23u section 4).

Rosters 2, 3, 5, 6 and 8 previously used photographic Sleeper team avatars. Those images are retired and
blocked (data/branding/logo-blocklist.json). This script draws an original vector emblem for each: a
heraldic shield in a distinct two-colour pair, a symbol that fits the current franchise name, and the
franchise-name initials set in Cinzel Bold (SIL OFL, assets/fonts/LICENSE-Cinzel.txt) converted to paths,
so the SVG renders identically everywhere. No NFL marks, no real people, no photographs.

Output: assets/franchises/<roster_id>/emblem.svg. Rasterise with scripts/emblems/rasterize.js
(logo.png 512, logo.webp, logo-128.png). Requires fontTools (pip install fonttools) for this generator
only; the site build does not need it.
"""
from __future__ import annotations

import math
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "assets" / "fonts" / "Cinzel-700.ttf"

SHIELD = "M256 22 L452 66 Q466 69 466 84 V236 C466 356 382 440 256 494 C130 440 46 356 46 236 V84 Q46 69 60 66 Z"

EMBLEMS = {
    2: {"name": "Get ARich or Die Trying", "initials": "GA", "field": "#5C1530", "metal": "#E8D5A3",
        "deep": "#3A0C1E", "colours": "Burgundy and Champagne", "symbol": "crown_coin",
        "idea": "a crowned gold coin (riches) over the initials"},
    3: {"name": "Dike Dynasty", "initials": "DD", "field": "#1C3A2A", "metal": "#D4A537",
        "deep": "#10251A", "colours": "Forest and Gold", "symbol": "tower",
        "idea": "a crenellated dynasty keep with a pennant"},
    5: {"name": "The Good Guys", "initials": "GG", "field": "#6B1220", "metal": "#D9DEE6",
        "deep": "#450A14", "colours": "Crimson and Silver", "symbol": "halo_star",
        "idea": "a halo over a lawman's six-point star"},
    6: {"name": "Blaze World", "initials": "BW", "field": "#16383A", "metal": "#E07A2E",
        "deep": "#0C2324", "colours": "Teal and Ember", "symbol": "flame_globe",
        "idea": "a flame rising from a globe"},
    8: {"name": "Forgot About Trey", "initials": "FA", "field": "#4A1035", "metal": "#8EC5E8",
        "deep": "#2E0820", "colours": "Wine and Forget-me-not Blue", "symbol": "forget_me_not",
        "idea": "a forget-me-not flower with three leaves (trey = three)"},
}


def text_path(text: str, size: float, cx: float, baseline: float, tracking: float = 0.0) -> str:
    font = TTFont(str(FONT))
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upem = font["head"].unitsPerEm
    s = size / upem
    names = [cmap[ord(c)] for c in text]
    widths = [font["hmtx"][n][0] * s for n in names]
    total = sum(widths) + tracking * (len(names) - 1)
    x = cx - total / 2
    parts = []
    for n, w in zip(names, widths):
        pen = SVGPathPen(gs)
        gs[n].draw(TransformPen(pen, (s, 0, 0, -s, x, baseline)))
        parts.append(pen.getCommands())
        x += w + tracking
    return " ".join(parts)


def star(cx, cy, r_out, r_in, points=5, rot=-90):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180 / points)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)


def symbol(kind: str, metal: str, field: str, deep: str) -> str:
    if kind == "crown_coin":
        return (
            f'<circle cx="256" cy="186" r="62" fill="{metal}"/>'
            f'<circle cx="256" cy="186" r="50" fill="none" stroke="{deep}" stroke-width="5"/>'
            f'<polygon points="{star(256, 188, 30, 13)}" fill="{deep}"/>'
            f'<path d="M206 112 L214 70 L236 94 L256 60 L276 94 L298 70 L306 112 Z" fill="{metal}" stroke="{deep}" stroke-width="4" stroke-linejoin="round"/>'
            f'<circle cx="214" cy="68" r="7" fill="{metal}"/><circle cx="256" cy="58" r="8" fill="{metal}"/><circle cx="298" cy="68" r="7" fill="{metal}"/>'
        )
    if kind == "tower":
        return (
            f'<path d="M200 252 V140 H214 V118 H234 V140 H246 V118 H266 V140 H278 V118 H298 V140 H312 V252 Z" fill="{metal}"/>'
            f'<path d="M238 252 V214 A18 18 0 0 1 274 214 V252 Z" fill="{deep}"/>'
            f'<rect x="248" y="160" width="16" height="26" rx="8" fill="{deep}"/>'
            f'<path d="M256 118 V62" stroke="{metal}" stroke-width="5"/>'
            f'<path d="M258 62 L300 74 L258 88 Z" fill="{metal}"/>'
            f'<rect x="186" y="250" width="140" height="10" rx="3" fill="{metal}"/>'
        )
    if kind == "halo_star":
        return (
            f'<ellipse cx="256" cy="82" rx="54" ry="14" fill="none" stroke="{metal}" stroke-width="8"/>'
            f'<polygon points="{star(256, 186, 76, 42, points=6)}" fill="{metal}"/>'
            + "".join(f'<circle cx="{256 + 76 * math.cos(math.radians(-90 + i * 60)):.1f}" cy="{186 + 76 * math.sin(math.radians(-90 + i * 60)):.1f}" r="8" fill="{metal}"/>' for i in range(6))
            + f'<circle cx="256" cy="186" r="26" fill="{field}" stroke="{deep}" stroke-width="4"/>'
            f'<polygon points="{star(256, 187, 16, 7)}" fill="{metal}"/>'
        )
    if kind == "flame_globe":
        return (
            f'<circle cx="256" cy="210" r="50" fill="{deep}" stroke="{metal}" stroke-width="7"/>'
            f'<ellipse cx="256" cy="210" rx="22" ry="50" fill="none" stroke="{metal}" stroke-width="4"/>'
            f'<path d="M206 210 H306 M214 184 H298 M214 236 H298" stroke="{metal}" stroke-width="4"/>'
            f'<path d="M256 52 C276 86 304 104 300 140 C298 160 284 170 274 172 C282 156 276 138 264 128 C262 146 252 156 244 162 C232 152 230 136 236 120 C220 132 210 150 214 170 C196 160 192 140 200 118 C212 90 244 84 256 52 Z" fill="{metal}"/>'
        )
    if kind == "forget_me_not":
        petals = "".join(
            f'<circle cx="{256 + 40 * math.cos(math.radians(-90 + i * 72)):.1f}" cy="{170 + 40 * math.sin(math.radians(-90 + i * 72)):.1f}" r="30" fill="{metal}" stroke="{deep}" stroke-width="4"/>'
            for i in range(5))
        leaves = "".join(
            f'<path d="M256 238 C{256 + dx * 0.4:.0f} {238 - 8:.0f} {256 + dx:.0f} {226:.0f} {256 + dx * 1.15:.0f} {214:.0f} C{256 + dx * 0.7:.0f} {250:.0f} {256 + dx * 0.3:.0f} {252:.0f} 256 242 Z" fill="{metal}" opacity="0.85"/>'
            for dx in (-58, 58))
        return (
            leaves + f'<path d="M256 210 V262" stroke="{metal}" stroke-width="6"/>'
            f'<path d="M256 262 C250 250 248 242 256 230 C264 242 262 250 256 262 Z" fill="{metal}"/>'
            + petals + f'<circle cx="256" cy="170" r="20" fill="#F0D36B" stroke="{deep}" stroke-width="4"/>'
        )
    raise ValueError(kind)


def emblem_svg(rid: int, e: dict) -> str:
    initials = text_path(e["initials"], 132, 256, 392, tracking=6)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-labelledby="t{rid}">
<title id="t{rid}">{e["name"]} — temporary original emblem</title>
<!-- Temporary original emblem for LOEF roster {rid} ({e["name"]}): {e["idea"]}. {e["colours"]}. Generated by scripts/emblems/make_emblems.py. Initials: Cinzel Bold (SIL OFL) outlines. -->
<path d="{SHIELD}" fill="{e["metal"]}"/>
<path d="{SHIELD}" fill="{e["field"]}" transform="translate(256 258) scale(0.93) translate(-256 -258)"/>
<path d="{SHIELD}" fill="none" stroke="{e["metal"]}" stroke-width="3" opacity="0.7" transform="translate(256 258) scale(0.86) translate(-256 -258)"/>
<path d="M92 286 H420" stroke="{e["metal"]}" stroke-width="3" opacity="0.55"/>
{symbol(e["symbol"], e["metal"], e["field"], e["deep"])}
<path d="{initials}" fill="{e["metal"]}" stroke="{e["deep"]}" stroke-width="2" paint-order="stroke"/>
<polygon points="{star(200, 432, 9, 4)}" fill="{e["metal"]}"/><polygon points="{star(256, 446, 11, 5)}" fill="{e["metal"]}"/><polygon points="{star(312, 432, 9, 4)}" fill="{e["metal"]}"/>
</svg>
'''


def emblem_small_svg(rid: int, e: dict) -> str:
    """Simplified small variant (rendered at 32 px or less): shield and initials only, no symbol."""
    initials = text_path(e["initials"], 200, 256, 330, tracking=4)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-labelledby="ts{rid}">
<title id="ts{rid}">{e["name"]} — temporary original emblem (small)</title>
<!-- Small variant of the temporary original emblem for LOEF roster {rid}: shield + initials only. Generated by scripts/emblems/make_emblems.py. -->
<path d="{SHIELD}" fill="{e["metal"]}"/>
<path d="{SHIELD}" fill="{e["field"]}" transform="translate(256 258) scale(0.9) translate(-256 -258)"/>
<path d="{initials}" fill="{e["metal"]}"/>
</svg>
'''


def main():
    for rid, e in EMBLEMS.items():
        d = ROOT / "assets" / "franchises" / str(rid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "emblem.svg").write_text(emblem_svg(rid, e), encoding="utf-8")
        (d / "emblem-small.svg").write_text(emblem_small_svg(rid, e), encoding="utf-8")
        print("wrote", (d / "emblem.svg").relative_to(ROOT), "and emblem-small.svg")


if __name__ == "__main__":
    main()
