#!/usr/bin/env python3
"""Check every internal link/asset reference in a built site.

usage: check_links.py SITE_DIR BASE_PATH      (e.g. _site /   or  ../site-leof /leof/)
Checks href/src/srcset/poster on all HTML, url() in CSS, #fragments against element ids,
and every URL in assets/search-index.json. External (http/https/mailto/tel) links are counted, not fetched.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, unquote, urlparse

site = Path(sys.argv[1]).resolve()
base = sys.argv[2] if sys.argv[2].endswith("/") else sys.argv[2] + "/"


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for k in ("href", "src", "poster"):
            if a.get(k) is not None:
                self.refs.append((tag, k, a[k]))
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                self.refs.append((tag, "srcset", part.strip().split()[0]))


def resolve(url, page_rel):
    """Return (file path or None, fragment) for an internal URL, relative to the site root."""
    url, frag = urldefrag(url)
    u = urlparse(url)
    path = unquote(u.path)
    if path.startswith("/"):
        if not path.startswith(base):
            return "OUTSIDE_BASE", frag
        rel = path[len(base):]
    elif path == "":
        rel = page_rel
    else:
        rel = str((Path(page_rel).parent / path))
        rel = str(Path(rel))  # normalise
        import os
        rel = os.path.normpath(rel)
    f = site / rel
    if f.is_dir() or rel == "" or rel.endswith("/"):
        f = f / "index.html"
    return f, frag


pages = sorted(site.rglob("*.html"))
ids_cache, broken, checked, external, frag_checked = {}, [], 0, 0, 0
for page in pages:
    rel = page.relative_to(site).as_posix()
    p = P()
    p.feed(page.read_text(encoding="utf-8"))
    ids_cache[page] = p.ids
for page in pages:
    rel = page.relative_to(site).as_posix()
    p = P()
    p.feed(page.read_text(encoding="utf-8"))
    for tag, attr, url in p.refs:
        if re.match(r"^(https?:|mailto:|tel:|data:|javascript:)", url):
            external += 1
            continue
        if url.strip() == "" or url == "#":
            continue
        checked += 1
        f, frag = resolve(url, rel)
        if f == "OUTSIDE_BASE":
            broken.append((rel, url, "outside base path"))
            continue
        if not f.exists():
            broken.append((rel, url, "missing file"))
            continue
        if frag:
            frag_checked += 1
            ids = ids_cache.get(f)
            if ids is None and f.suffix == ".html":
                pp = P(); pp.feed(f.read_text(encoding="utf-8")); ids = ids_cache[f] = pp.ids
            if ids is not None and frag not in ids:
                broken.append((rel, url, f"missing #{frag}"))
css_checked = 0
for css in site.rglob("*.css"):
    for m in re.finditer(r"url\(['\"]?([^)'\"]+)['\"]?\)", css.read_text()):
        u = m.group(1)
        if u.startswith(("http", "data:")):
            continue
        css_checked += 1
        target = (css.parent / u.split("?")[0].split("#")[0]).resolve()
        if not target.exists():
            broken.append((css.relative_to(site).as_posix(), u, "css url missing"))
idx_checked = 0
ip = site / "assets" / "search-index.json"
if ip.exists():
    for r in json.loads(ip.read_text()):
        idx_checked += 1
        f, frag = resolve(base + r["u"], "index.html")
        if f == "OUTSIDE_BASE" or not f.exists():
            broken.append(("search-index.json", r["u"], "missing file"))
        elif frag and f.suffix == ".html" and frag not in ids_cache.get(f, set()):
            broken.append(("search-index.json", r["u"], f"missing #{frag}"))
print(f"site={site} base={base}")
print(f"pages scanned: {len(pages)}; internal references checked: {checked} (fragments: {frag_checked}); "
      f"css url() checked: {css_checked}; search-index urls checked: {idx_checked}; external links not fetched: {external}")
print(f"BROKEN: {len(broken)}")
for b in broken[:40]:
    print("  ", b)
sys.exit(1 if broken else 0)
