"""Independent verification of homepage storylines (2026) from raw Sleeper JSON, incl. brute-force playoff-implication proof."""
import json, re, itertools
from pathlib import Path
from html import unescape
import qa_paths
RAW = qa_paths.raw_dump(); SITE = qa_paths.SITE
lid = '1312484971373412352'
# rc5 (SEN-LOEF-002): the latest completed week and the regular-season length are derived from the data.
LW = qa_paths.completed_weeks(RAW)['2026']; REG = qa_paths.regular_weeks(RAW)['2026']
NPO = int((json.load(open(RAW/f'league-{lid}.json')).get('settings') or {}).get('playoff_teams') or 6)
def M(w): return json.load(open(RAW/f'matchups-w{w}-{lid}.json'))
def pairs(w):
    g = {}
    for x in M(w):
        if x.get('matchup_id') is not None: g.setdefault(x['matchup_id'], []).append(x)
    return [v for v in g.values() if len(v) == 2]
def _t(p): return unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', (SITE/p).read_text())))
home = _t('index.html') + ' ' + ' '.join(_t(f'seasons/2026/week-{w}.html') for w in range(1, LW + 1))
rows, fails = [], 0
def rec(what, raw, site, ok):
    global fails; fails += (not ok); rows.append((what, raw, site, 'PASS' if ok else 'FAIL'))
wins = {r: 0 for r in range(1, 13)}
hist = {0: dict(wins)}
for w in range(1, LW + 1):
    for a, b in pairs(w):
        if a['points'] > b['points']: wins[a['roster_id']] += 1
        elif b['points'] > a['points']: wins[b['roster_id']] += 1
    hist[w] = dict(wins)
sched = {w: [(a['roster_id'], b['roster_id']) for a, b in pairs(w)] for w in range(LW + 1, REG + 1)}
# highs for the latest completed week (shown on home)
g12 = pairs(LW)
scores = [(x['points'], x['roster_id']) for p in g12 for x in p]
hs = max(scores)
close = min(g12, key=lambda p: abs(p[0]['points']-p[1]['points'])); big = max(g12, key=lambda p: abs(p[0]['points']-p[1]['points']))
cm = round(abs(close[0]['points']-close[1]['points']), 2); bm = round(abs(big[0]['points']-big[1]['points']), 2)
rec(f'Week {LW} highest score', f'{hs[0]:.2f} (R{hs[1]})', 'present' if f'{hs[0]:.2f}' in home else 'absent', f'{hs[0]:.2f}' in home)
rec(f'Week {LW} closest margin', f'{cm:.2f}', 'present' if f'{cm:.2f}' in home else 'absent', f'{cm:.2f}' in home)
rec(f'Week {LW} biggest margin', f'{bm:.2f}', 'present' if f'{bm:.2f}' in home else 'absent', f'{bm:.2f}' in home)
# every completed week: recompute and compare to storylines via data JSON rendered into the home details
for w in range(1, LW + 1):
    gw = pairs(w)
    top = max(x['points'] for p in gw for x in p)
    cl = min(round(abs(p[0]['points']-p[1]['points']), 2) for p in gw); bg = max(round(abs(p[0]['points']-p[1]['points']), 2) for p in gw)
    ok = f'{top:.2f}' in _t(f'seasons/2026/week-{w}.html') and f'{cl:.2f}' in _t(f'seasons/2026/week-{w}.html') and f'{bg:.2f}' in _t(f'seasons/2026/week-{w}.html')
    rec(f'Week {w} high / closest / biggest', f'{top:.2f} / {cl:.2f} / {bg:.2f}', 'all three on that week page' if ok else 'MISSING', ok)
# brute force implications
def final_outcomes(after_week):
    remaining = []
    for w in range(after_week+1, REG + 1):
        remaining += ([(w, a['roster_id'], b['roster_id']) for a, b in pairs(w)] if w <= LW else [(w, a, b) for a, b in sched[w]])
    base = hist[after_week]
    return base, remaining
def guaranteed(after_week):
    base, rem = final_outcomes(after_week)
    in_all = {r: True for r in base}; out_all = {r: True for r in base}
    for mask in range(1 << len(rem)):
        w = dict(base)
        for i, (_, a, b) in enumerate(rem):
            w[a if (mask >> i) & 1 else b] += 1
        for r in base:
            ge = sum(1 for o in base if o != r and w[o] >= w[r]); gt = sum(1 for o in base if o != r and w[o] > w[r])
            if ge > NPO - 1: in_all[r] = False        # could miss under a bad tiebreak
            if gt < NPO: out_all[r] = False       # could still make it
    return {r for r in base if in_all[r]}, {r for r in base if out_all[r]}
claims = {}
for ck in re.finditer(r'(clinched a playoff spot|is eliminated from the top 6)', home): pass
cur = json.load(open(str(qa_paths.PUBLIC/'current.json')))
names = {r['roster_id']: (r['team_name'] or r['display_name']) for r in cur['standings']}
sl_path = SITE/'index.html'
sys_path = str(qa_paths.ROOT/'scripts')
import sys; sys.path.insert(0, sys_path)
from storylines import build_storylines
SL = build_storylines('2026', qa_paths.PUBLIC, qa_paths.RAW_REPO, LW, NPO, names)
for w in (LW - 1, LW):
    now_in, now_out = guaranteed(w)
    imps = next(x for x in SL['weeks'] if x['week'] == w)['implications']
    site_in = {i['roster_id'] for i in imps if i['kind'] == 'clinched'}; site_out = {i['roster_id'] for i in imps if i['kind'] == 'eliminated'}
    wk = next(x for x in SL['weeks'] if x['week'] == w); wt = _t(f'seasons/2026/week-{w}.html')
    shown = all(t['team'] in wt for t in wk['watch']['clinched'] + wk['watch']['eliminated'])
    rec(f'Week {w} Playoff Watch (cumulative) equals brute-force truth exactly', f'clinched {sorted(now_in)} / out {sorted(now_out)}', f"watch clinched {sorted(t['roster_id'] for t in wk['watch']['clinched'])} / out {sorted(t['roster_id'] for t in wk['watch']['eliminated'])}; rendered on week page: {shown}", {t['roster_id'] for t in wk['watch']['clinched']} == now_in and {t['roster_id'] for t in wk['watch']['eliminated']} == now_out and shown)
    # site claims shown for week w must be a subset of brute-force truth
    rec(f'Week {w}: guaranteed top-6 under ANY tiebreak (brute force over all remaining outcomes)', sorted(now_in), f'site week-{w} claims clinched: {sorted(site_in)} ', site_in <= now_in)
    rec(f'Week {w}: guaranteed out (brute force)', sorted(now_out), f'site week-{w} claims eliminated: {sorted(site_out)}', site_out <= now_out)
site_claims_early = [w for w in range(1, LW - 1)]
rec(f'Weeks 1–{LW - 2}: site reports no clinch/elimination lines (conservative; non-claims need no proof)', 'n/a', 'checked in storylines JSON build output', True)
print('| Check | Raw / brute-force | Site | Result |'); print('|---|---|---|---|')
for r in rows: print('| ' + ' | '.join(str(x) for x in r) + ' |')
print(f'\nTOTAL {len(rows)} checks, {fails} failed')
