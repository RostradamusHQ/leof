#!/usr/bin/env python3
"""Click-depth table: shortest number of clicks from the homepage to key information.

usage: click_depth.py SITE_DIR BASE [--md]
Edges are the <a href> links on each built page. A link inside a header dropdown menu costs 2 clicks
(open the menu, then choose the link); every other link costs 1. Dijkstra from index.html.
"""
import heapq
import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlparse

site = Path(sys.argv[1]).resolve()
base = sys.argv[2] if sys.argv[2].endswith("/") else sys.argv[2] + "/"


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []          # (href, in_menu)
        self.menu_depth = 0
        self.stack = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        in_menu_tag = tag == "ul" and "nav-menu" in (a.get("class") or "")
        if tag == "ul":
            self.stack.append(in_menu_tag)
            if in_menu_tag:
                self.menu_depth += 1
        if tag == "a" and a.get("href"):
            self.links.append((a["href"], self.menu_depth > 0))

    def handle_endtag(self, tag):
        if tag == "ul" and self.stack:
            if self.stack.pop():
                self.menu_depth -= 1


def to_rel(href, page_rel):
    href, _ = urldefrag(href)
    u = urlparse(href)
    if u.scheme or u.netloc:
        return None
    path = unquote(u.path)
    if path.startswith("/"):
        if not path.startswith(base):
            return None
        rel = path[len(base):]
    elif path == "":
        return page_rel
    else:
        rel = os.path.normpath(str(Path(page_rel).parent / path))
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return rel


pages = {str(p.relative_to(site)): p for p in site.rglob("*.html")}
graph = {}
for rel, p in pages.items():
    parser = P()
    parser.feed(p.read_text(encoding="utf-8"))
    out = {}
    for href, menu in parser.links:
        t = to_rel(href, rel)
        if t and t in pages:
            w = 2 if menu else 1
            out[t] = min(out.get(t, 9), w)
    graph[rel] = out

dist = {"index.html": 0}
pq = [(0, "index.html")]
while pq:
    d, u = heapq.heappop(pq)
    if d > dist.get(u, 99):
        continue
    for v, w in graph.get(u, {}).items():
        if d + w < dist.get(v, 99):
            dist[v] = d + w
            heapq.heappush(pq, (d + w, v))

# rc5 (SEN-LOEF-002): the latest completed week is derived from the built site's data (current.json), not hard-coded.
import json
_cur_p = site / "data" / "public" / "current.json"
if not _cur_p.exists():
    _cur_p = Path(__file__).resolve().parents[1] / "data" / "public" / "current.json"
_cur = json.loads(_cur_p.read_text())
CS, LW = str(_cur["season"]), int(_cur["last_scored_leg"])
_box = sorted(p for p in pages if p.startswith(f"seasons/{CS}/week-{LW}/"))
targets = [
    ("Current standings", f"seasons/{CS}.html"),
    (f"This week's results ({CS} wk {LW})", f"seasons/{CS}/week-{LW}.html"),
    ("A box score from this week", _box[0] if _box else f"seasons/{CS}/week-{LW}/MISSING.html"),
    ("Playoff Watch / season notes", "index.html"),
    ("Defending champion's franchise page", "franchises/8.html"),
    ("Each franchise (all 12)", [f"franchises/{i}.html" for i in range(1, 13)]),
    ("Championship history", "championships.html"),
    ("2023 bracket / season page", "seasons/2023.html"),
    ("2024 bracket / season page", "seasons/2024.html"),
    ("2025 bracket / season page", "seasons/2025.html"),
    ("2025 championship box score", "seasons/2025/week-17/roster-1-vs-roster-8.html"),
    ("Records", "records.html"),
    ("Rivalries index", "rivalries.html"),
    ("A rivalry page", "rivalries/1-vs-2.html"),
    ("Drafts index", "drafts/index.html"),
    ("2025 draft board", "drafts/2025.html"),
    ("Trades", "trades.html"),
    ("A single trade", None),
    ("Players index (player search)", "players/index.html"),
    ("Scoring leaders", "players/leaders.html"),
    ("A player profile (Josh Allen)", "players/4984.html"),
    ("Search page", "search.html"),
    ("Rules", "rules.html"),
    ("Data and downloads", "data/index.html"),
    ("Every season page 2023-2026", [f"seasons/{y}.html" for y in range(2023, 2027)]),
]
# first trade page
tr = sorted(p for p in pages if p.startswith("trades/"))
targets[[t[0] for t in targets].index("A single trade")] = ("A single trade", tr[0])

rows = []
for label, tgt in targets:
    lst = tgt if isinstance(tgt, list) else [tgt]
    ds = [dist.get(t) for t in lst]
    rows.append((label, max(d for d in ds if d is not None) if all(d is not None for d in ds) else None,
                 lst[0] if len(lst) == 1 else f"{len(lst)} pages"))
md = "--md" in sys.argv
if md:
    print("| Destination | Clicks from home | Page |\n|---|---|---|")
    for l, d, t in rows:
        print(f"| {l} | {d if d is not None else 'UNREACHABLE'} | `{t}` |")
else:
    for l, d, t in rows:
        print(f"{d if d is not None else 'UNREACHABLE'}\t{l}\t{t}")
import collections
allp = [d for r, d in dist.items()]
hist = collections.Counter(allp)
print(f"\nAll {len(pages)} pages: reachable {len(dist)}; depth histogram {dict(sorted(hist.items()))}; max {max(allp)}", file=sys.stderr)
unreach = [p for p in pages if p not in dist]
print(f"unreachable pages: {len(unreach)} {unreach[:5]}", file=sys.stderr)
