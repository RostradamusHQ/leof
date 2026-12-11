#!/usr/bin/env python3
"""Sentinel player-profile sampler: recompute per-player totals from an independent Sleeper API capture.
Usage: python sentinel_players.py --api DIR --repo DIR --site DIR [--n 40] [--seed 7]"""
import argparse, json, random, re, html
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('--api'); ap.add_argument('--repo'); ap.add_argument('--site'); ap.add_argument('--n', type=int, default=40); ap.add_argument('--seed', type=int, default=7)
a = ap.parse_args(); API = Path(a.api); PUB = Path(a.repo) / 'data/public'; SITE = Path(a.site)
chain = json.loads((API / 'season-chain.json').read_text())
tot = {}
for c in chain:
    s = c['season']; lg = json.loads((API / s / 'league.json').read_text()); last = lg['settings'].get('last_scored_leg') or 0
    for w in range(1, last + 1):
        for e in json.loads((API / s / f'matchups-w{w:02d}.json').read_text()):
            st = set(e.get('starters') or [])
            for pid, pp in (e.get('players_points') or {}).items():
                t = tot.setdefault(pid, [0, 0, 0.0, 0.0]); t[0] += 1; t[2] += pp
                if pid in st: t[1] += 1; t[3] += pp
files = sorted(p.stem for p in PUB.glob('players/*.json') if p.stem.isdigit())
random.seed(a.seed); sample = random.sample(files, min(a.n, len(files)))
# always include the top career scorer
sample += [max(tot, key=lambda k: tot[k][3])]
fails = 0; rows = []
for pid in sample:
    d = json.loads((PUB / f'players/{pid}.json').read_text()); t = tot.get(pid, [0, 0, 0.0, 0.0])
    ok = (d.get('proven_appearance_count'), d.get('proven_start_count')) == (t[0], t[1]) and abs((d.get('career_points_listed_weeks') or 0) - t[2]) < 0.02 and abs((d.get('career_starter_points') or 0) - t[3]) < 0.02
    page = SITE / f'players/{pid}.html'
    ptxt = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page.read_text()))) if page.exists() else ''
    shown = f"{t[3]:,.2f}" in ptxt or f"{t[3]:.2f}" in ptxt or f"{t[3]:.1f}" in ptxt
    fails += (not ok)
    rows.append(f"| {pid} | {d.get('full_name')} | {t[0]}/{t[1]}/{t[2]:.2f}/{t[3]:.2f} | {d.get('proven_appearance_count')}/{d.get('proven_start_count')}/{d.get('career_points_listed_weeks')}/{d.get('career_starter_points')} | starter pts on page: {shown} | {'PASS' if ok else 'FAIL'} |")
print('| player | name | API appearances/starts/points/starter points | dataset | page | result |\n|---|---|---|---|---|---|')
print('\n'.join(rows)); print(f'\nTOTAL {len(rows)} players sampled, {fails} failed')
