"""Achievement-card accuracy: every COMPLETED regular-season week of every season (weeks derived from the data, rc5) recomputed from RAW Sleeper
matchup JSON and compared to the rendered week pages. Also checks scoreboard cards (winner emphasis, margin)."""
import json, re
from pathlib import Path
from html import unescape
import qa_paths
RAW = qa_paths.raw_dump(); SITE = qa_paths.SITE
chain = json.load(open(RAW/'season-chain.json')); lid = {c['season']: c['league_id'] for c in chain}
LAST = qa_paths.completed_weeks(RAW)  # rc5 (SEN-LOEF-002): derived, grows as weeks are finalized
rows = []; fails = 0
def rec(s, w, what, raw, site, ok):
    global fails
    fails += (not ok); rows.append((s, w, what, raw, site, ok))
for s, last in LAST.items():
    for w in range(1, last + 1):
        m = json.load(open(RAW/f'matchups-w{w}-{lid[s]}.json'))
        pairs = {}
        for e in m:
            if e.get('matchup_id') is not None: pairs.setdefault(e['matchup_id'], []).append(e)
        games = [p for p in pairs.values() if len(p) == 2]
        hi = max((e for g in games for e in g), key=lambda e: e['points'])
        close = min(games, key=lambda g: abs(g[0]['points'] - g[1]['points']))
        big = max(games, key=lambda g: abs(g[0]['points'] - g[1]['points']))
        potw = max(((pp, e['roster_id']) for g in games for e in g for pid, pp in (e.get('players_points') or {}).items() if pid in (e.get('starters') or []) and pid != '0'), key=lambda x: x[0])
        pot_ids = {pid for g in games for e in g for pid, pp in (e.get('players_points') or {}).items() if pid in (e.get('starters') or []) and pid != '0' and round(pp, 2) == round(potw[0], 2)}
        html = (SITE/f'seasons/{s}/week-{w}.html').read_text()
        cards = re.findall(r'<a class="ach" href="([^"]+)">.*?ach-kicker">([^<]+)<.*?ach-value">([^<]+)<', html, re.S)
        cd = {k: (h, v) for h, k, v in cards}
        pm = re.search(r'ach-player">.*?ach-value">([^<]+)<.*?class="ach-who" href="[^"]*players/(\d+)\.html"', html, re.S)
        def pth(g): a, b = sorted(e['roster_id'] for e in g); return f'seasons/{s}/week-{w}/roster-{a}-vs-roster-{b}.html'
        h, v = cd.get('Highest team score', ('', ''))
        rec(s, w, 'Highest team score', f"{hi['points']:.2f} (R{hi['roster_id']})", v, v == f"{hi['points']:.2f}" and h.endswith(pth([e for g in games for e in g if e is hi] and next(g for g in games if hi in g))))
        h, v = cd.get('Closest battle', ('', ''))
        mc = abs(close[0]['points'] - close[1]['points'])
        rec(s, w, 'Closest battle (margin)', f"{mc:.2f}", v, v == f"{mc:.2f}" and h.endswith(pth(close)))
        h, v = cd.get('Biggest victory', ('', ''))
        mb = abs(big[0]['points'] - big[1]['points'])
        rec(s, w, 'Biggest victory (margin)', f"{mb:.2f}", v, v == f"{mb:.2f}" and h.endswith(pth(big)))
        rec(s, w, 'Player of the Week (started only)', f"{potw[0]:.2f} (player {sorted(pot_ids)[0] if len(pot_ids)==1 else sorted(pot_ids)})", f"{pm.group(1)} (player {pm.group(2)})" if pm else 'missing', bool(pm) and pm.group(1) == f"{potw[0]:.2f}" and pm.group(2) in pot_ids)
        # scoreboard cards on the week page: 6 cards, winner emphasis on the higher score, margin text
        sb = re.findall(r'<article class="mcard.*?</article>', html, re.S)
        ok = len(sb) == len(games)
        for g, card in zip(sorted(games, key=lambda g: g[0]['matchup_id']), sb):
            sc = [(m[0], m[1], f"{m[2]}.{m[3]}") for m in re.findall(r'mc-score side-([ab])( is-win| is-lose)?[^"]*">\s*<span class="sc-num"><span class="sc-int">(\d+)</span>\.<span class="sc-frac">(\d+)</span>', card)]
            mg = re.search(r'Margin ([\d.]+)', card)
            if len(sc) != 2 or not mg or '>Final<' not in card: ok = False; continue
            winner_side = [x for x in sc if 'is-win' in x[1]]
            mx = max(float(x[2]) for x in sc)
            ok = ok and len(winner_side) == 1 and float(winner_side[0][2]) == mx and mg.group(1) == f"{abs(g[0]['points'] - g[1]['points']):.2f}"
        rec(s, w, 'Scoreboard: card count, FINAL, winner emphasis, margin', f"{len(games)} games", f"{len(sb)} cards", ok)
out = ['| Season | Week | Check | Raw Sleeper JSON | Site | Result |', '|---|---|---|---|---|---|']
for s, w, what, raw, site, ok in rows: out.append(f"| {s} | {w} | {what} | {raw} | {site} | {'PASS' if ok else 'FAIL'} |")
out.append(f"\nTOTAL {len(rows)} checks over {sum(LAST.values())} weeks, {fails} failed")
print('\n'.join(out))
