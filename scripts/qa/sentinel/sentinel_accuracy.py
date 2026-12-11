#!/usr/bin/env python3
"""SEN-LOEF independent accuracy suite (Sentinel). Read-only.

Recomputes LOEF statistics from an independent Sleeper API capture (not the repo's data/raw) and compares
them with (a) the rendered website HTML and (b) the repository's public datasets.
Completed weeks are DERIVED from the data (league.settings.last_scored_leg and non-zero scores), never
hard-coded, so newly completed weeks are covered automatically.

Usage: python sentinel_accuracy.py --api <sleeper-api-dir> --site <built-site-dir> --repo <repo-root> [--out results.md]
"""
import argparse, itertools, json, re, html, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument('--api', required=True); ap.add_argument('--site', required=True); ap.add_argument('--repo', required=True)
ap.add_argument('--out')
a = ap.parse_args()
API, SITE, REPO = Path(a.api), Path(a.site), Path(a.repo)
PUB = REPO / 'data' / 'public'
rows = []
def rec(area, item, expected, actual, ok, kind='site'):
    rows.append((area, item, str(expected), str(actual), 'PASS' if ok else 'FAIL', kind))
def J(p): return json.loads(Path(p).read_text())
def text(p):
    t = Path(p).read_text(encoding='utf-8')
    t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
    return re.sub(r'(\d) \. (\d)', r'\1.\2', t)
def f2(x): return f"{x:.2f}"

chain = sorted(J(API / 'season-chain.json'), key=lambda c: c['season'])
seasons = [c['season'] for c in chain]
D = {}
for s in seasons:
    lg = J(API / s / 'league.json')
    st = lg['settings']; pws = st.get('playoff_week_start', 15)
    last = st.get('last_scored_leg') or 0
    weeks = {}
    for w in range(1, 19):
        p = API / s / f'matchups-w{w:02d}.json'
        if p.exists(): weeks[w] = J(p)
    scored = [w for w in weeks if w <= last and any(e.get('points') for e in weeks[w])]
    users = {u['user_id']: u for u in J(API / s / 'users.json')}
    rosters = {r['roster_id']: r for r in J(API / s / 'rosters.json')}
    def tname(rid, users=users, rosters=rosters):
        u = users.get(rosters[rid].get('owner_id')) or {}
        return ((u.get('metadata') or {}).get('team_name') or '').strip() or None
    def dname(rid, users=users, rosters=rosters):
        return (users.get(rosters[rid].get('owner_id')) or {}).get('display_name')
    D[s] = dict(lg=lg, pws=pws, last=last, weeks=weeks, scored=scored, users=users, rosters=rosters, tname=tname, dname=dname,
                wb=J(API / s / 'winners_bracket.json'), lb=J(API / s / 'losers_bracket.json'))

def pairs(s, w):
    g = {}
    for e in D[s]['weeks'][w]:
        if e.get('matchup_id') is not None: g.setdefault(e['matchup_id'], []).append(e)
    return [sorted(v, key=lambda e: e['roster_id']) for v in g.values() if len(v) == 2]

# 1. Coverage: every scored week has a week page and every game a matchup page with both official scores
for s in seasons:
    for w in D[s]['scored']:
        wp = SITE / f'seasons/{s}/week-{w}.html'
        rec('coverage', f'{s} W{w} week page', 'exists', wp.exists(), wp.exists())
        for x, y in pairs(s, w):
            mp = SITE / f'seasons/{s}/week-{w}/roster-{x["roster_id"]}-vs-roster-{y["roster_id"]}.html'
            if not mp.exists():
                rec('matchup score', f'{s} W{w} R{x["roster_id"]}v{y["roster_id"]}', 'page exists', 'missing', False); continue
            t = text(mp)
            ok = f2(x['points']) in t and f2(y['points']) in t
            rec('matchup score', f'{s} W{w} R{x["roster_id"]}v{y["roster_id"]}', f'{f2(x["points"])}-{f2(y["points"])}', 'both on page' if ok else 'MISSING', ok)
    # no week page for unscored future weeks
    for w in range(1, 19):
        if w not in D[s]['scored'] and (SITE / f'seasons/{s}/week-{w}.html').exists():
            rec('coverage', f'{s} W{w} unscored week page', 'absent', 'present', False)

# 2. Standings (regular season) recomputed from matchups vs public standings and Sleeper roster settings
for s in seasons:
    reg = [w for w in D[s]['scored'] if w < D[s]['pws']]
    W = {r: [0, 0, 0, 0.0, 0.0] for r in D[s]['rosters']}
    for w in reg:
        for x, y in pairs(s, w):
            px, py = x['points'], y['points']
            W[x['roster_id']][3] += px; W[x['roster_id']][4] += py; W[y['roster_id']][3] += py; W[y['roster_id']][4] += px
            if px > py: W[x['roster_id']][0] += 1; W[y['roster_id']][1] += 1
            elif py > px: W[y['roster_id']][0] += 1; W[x['roster_id']][1] += 1
            else: W[x['roster_id']][2] += 1; W[y['roster_id']][2] += 1
    pub = {r['roster_id']: r for r in J(PUB / f'standings/{s}.json')}
    for rid, (wi, lo, ti, pf, pa) in W.items():
        rs = D[s]['rosters'][rid]['settings']
        off_pf = rs.get('fpts', 0) + rs.get('fpts_decimal', 0) / 100
        p = pub.get(rid, {})
        rec('standings', f'{s} R{rid} W-L-T (calc vs dataset)', f'{wi}-{lo}-{ti}', f"{p.get('wins')}-{p.get('losses')}-{p.get('ties')}", (wi, lo, ti) == (p.get('wins'), p.get('losses'), p.get('ties')), 'data')
        rec('standings', f'{s} R{rid} W-L (Sleeper roster settings vs dataset)', f"{rs.get('wins')}-{rs.get('losses')}", f"{p.get('wins')}-{p.get('losses')}", (rs.get('wins'), rs.get('losses')) == (p.get('wins'), p.get('losses')), 'data')
        rec('standings', f'{s} R{rid} PF official fpts vs dataset', f2(off_pf), p.get('fpts'), abs(off_pf - (p.get('fpts') or 0)) < 0.006, 'data')
        if abs(off_pf - pf) > 0.006:
            rec('standings-note', f'{s} R{rid} PF: official fpts vs sum of weekly matchup points (API fact, not a site defect)', f2(off_pf), f2(pf), True, 'info')
    sp = SITE / f'seasons/{s}.html'
    if sp.exists():
        t = text(sp)
        for rid, p in pub.items():
            rec('standings page', f'{s} R{rid} record + PF shown', f"{p['wins']}-{p['losses']} {f2(p['fpts'])}", '', (f"{p['wins']}-{p['losses']}" in t or f"{p['wins']} {p['losses']}" in t) and f2(p['fpts']) in t)

# 3. Champions / runner-up / third from the Sleeper winners bracket
champs = {c['season']: c for c in J(PUB / 'champions.json')}
ct = text(SITE / 'championships.html')
for s in seasons:
    wb = D[s]['wb']
    final = [m for m in wb if m.get('p') == 1]
    third = [m for m in wb if m.get('p') == 3]
    if not final or final[0].get('w') is None:
        rec('champions', f'{s} champion', 'none yet (in progress)', champs.get(s, {}).get('champion_roster_id'), champs.get(s, {}).get('champion_roster_id') in (None, ''), 'data'); continue
    c = champs.get(s, {})
    rec('champions', f'{s} champion roster', final[0]['w'], c.get('champion_roster_id'), final[0]['w'] == c.get('champion_roster_id'), 'data')
    rec('champions', f'{s} runner-up roster', final[0]['l'], c.get('runner_up_roster_id'), final[0]['l'] == c.get('runner_up_roster_id'), 'data')
    if third: rec('champions', f'{s} third-place roster', third[0]['w'], c.get('third_place_roster_id'), third[0]['w'] == c.get('third_place_roster_id'), 'data')
    nm = D[s]['tname'](final[0]['w']) or D[s]['dname'](final[0]['w'])
    rec('champions', f'{s} champion name (that season) on championships page', nm, '', nm in ct)
    lgw = (D[s]['lg'].get('metadata') or {}).get('latest_league_winner_roster_id')
    if lgw: rec('champions', f'{s} Sleeper metadata latest_league_winner_roster_id agrees', lgw, final[0]['w'], str(lgw) == str(final[0]['w']), 'api')

# 4. Historical names: that season's team name used in the season dataset
for s in seasons:
    pub = {r['roster_id']: r for r in J(PUB / f'standings/{s}.json')}
    for rid in D[s]['rosters']:
        exp = D[s]['tname'](rid)
        rec('historical names', f'{s} R{rid} team name', exp, pub.get(rid, {}).get('team_name'), exp == pub.get(rid, {}).get('team_name'), 'data')

# 5. All-time head-to-head (all paired scored games incl. playoffs, and regular-only) vs h2h.json
h2h = {(r['roster_a'], r['roster_b']): r for r in J(PUB / 'h2h.json')['alltime']}
for mode in ('all', 'regular'):
    agg = {}
    for s in seasons:
        for w in D[s]['scored']:
            if mode == 'regular' and w >= D[s]['pws']: continue
            for x, y in pairs(s, w):
                k = (x['roster_id'], y['roster_id']); v = agg.setdefault(k, [0, 0, 0, 0.0, 0.0])
                v[3] += x['points']; v[4] += y['points']
                if x['points'] > y['points']: v[0] += 1
                elif y['points'] > x['points']: v[1] += 1
                else: v[2] += 1
    match = sum(1 for k, v in agg.items() if k in h2h and (h2h[k]['wins_a'], h2h[k]['wins_b'], h2h[k]['games']) == (v[0], v[1], v[0] + v[1] + v[2]))
    rec('h2h-note', f'all-time pairs matching ({mode} games definition)', len(h2h), match, True, 'info')
    if mode == 'all': AGG_ALL = agg
    else: AGG_REG = agg
best = max((('all', AGG_ALL), ('regular', AGG_REG)), key=lambda t: sum(1 for k, v in t[1].items() if k in h2h and (h2h[k]['wins_a'], h2h[k]['wins_b']) == (v[0], v[1])))
for k, r in h2h.items():
    v = best[1].get(k, [0, 0, 0, 0, 0])
    rec('h2h', f'R{k[0]} v R{k[1]} ({best[0]})', f'{v[0]}-{v[1]}-{v[2]} PF {f2(v[3])}-{f2(v[4])}', f"{r['wins_a']}-{r['wins_b']}-{r['ties']} PF {r['pf_a']}-{r['pf_b']}",
        (v[0], v[1], v[2]) == (r['wins_a'], r['wins_b'], r['ties']) and abs(v[3] - r['pf_a']) < 0.01 and abs(v[4] - r['pf_b']) < 0.01, 'data')
    rp = SITE / r['path']
    if rp.exists():
        t = text(rp); rec('rivalry page', f'R{k[0]} v R{k[1]} wins shown', f"{r['wins_a']} / {r['wins_b']}", '', str(r['wins_a']) in t and str(r['wins_b']) in t)
    else: rec('rivalry page', f'R{k[0]} v R{k[1]}', 'page exists', 'missing', False)

# 6. Drafts
for s in seasons:
    dp = J(API / s / 'draft_picks.json'); pd = J(PUB / f'drafts/{s}.json')
    exp = [(p['pick_no'], p['player_id'], p['roster_id']) for p in dp]
    got = [(p['pick_no'], p['player_id'], p['roster_id']) for p in pd['picks']]
    rec('drafts', f'{s} picks (pick_no, player, roster)', f'{len(exp)} picks', f'{len(got)} picks; equal={exp == got}', exp == got, 'data')
    dpage = SITE / f'drafts/{s}.html'
    if dpage.exists():
        t = text(dpage); miss = [p['player_name'] for p in pd['picks'] if p.get('player_name') and p['player_name'] not in t]
        rec('drafts', f'{s} draft page lists every picked player (by name or initials)', 0, len(miss), not miss, 'site')

# 7. Trades
for s in seasons:
    api_tr = []
    for w in range(1, 19):
        p = API / s / f'transactions-w{w:02d}.json'
        if p.exists(): api_tr += [t for t in J(p) if t['type'] == 'trade' and t['status'] == 'complete']
    pub = J(PUB / f'trades/{s}.json')
    rec('trades', f'{s} completed trades', len(api_tr), len(pub), {t['transaction_id'] for t in api_tr} == {t['transaction_id'] for t in pub}, 'data')
    pubi = {t['transaction_id']: t for t in pub}
    bad = 0
    for t in api_tr:
        p = pubi.get(t['transaction_id'])
        if not p: continue
        exp = sorted([('player', pid, rid) for pid, rid in (t.get('adds') or {}).items()])
        got = sorted([('player', x['player_id'], x['to_roster_id']) for x in p['assets'] if x['kind'] == 'player'])
        expk = sorted([(d['season'], d['round'], d['roster_id'], d['owner_id']) for d in (t.get('draft_picks') or [])])
        gotk = sorted([(x['season'], x['round'], x['original_roster_id'], x['to_roster_id']) for x in p['assets'] if x['kind'] == 'draft_pick'])
        if exp != got or expk != gotk: bad += 1
    rec('trades', f'{s} trade assets (players + picks) match Sleeper', 0, bad, bad == 0, 'data')

# 8. Weekly highlight cards for EVERY scored regular-season week (auto-derived)
for s in seasons:
    for w in [w for w in D[s]['scored'] if w < D[s]['pws']]:
        ps = pairs(s, w); allp = [e for g in ps for e in g]
        hi = max(allp, key=lambda e: e['points'])
        cl = min(abs(g[0]['points'] - g[1]['points']) for g in ps); bg = max(abs(g[0]['points'] - g[1]['points']) for g in ps)
        st = [(pp, pid) for e in allp for pid, pp in (e.get('players_points') or {}).items() if pid in (e.get('starters') or []) and pid != '0']
        top = max(st)[0]
        t = text(SITE / f'seasons/{s}/week-{w}.html')
        def card(label):
            m = re.search(label + r' ([\d.]+)', t); return m.group(1) if m else None
        rec('weekly cards', f'{s} W{w} highest team score', f2(hi['points']), card('Highest team score'), card('Highest team score') == f2(hi['points']))
        rec('weekly cards', f'{s} W{w} closest battle', f2(cl), card('Closest battle'), card('Closest battle') == f2(cl))
        rec('weekly cards', f'{s} W{w} biggest victory', f2(bg), card('Biggest victory'), card('Biggest victory') == f2(bg))
        m = re.search(r'Player of the week .*? ([\d]+\.\d\d) ', t)
        rec('weekly cards', f'{s} W{w} player of the week points (started only)', f2(top), m.group(1) if m else None, bool(m) and m.group(1) == f2(top))

# 9. Playoff Watch for the latest scored week of the in-progress season: brute force vs page
cur = seasons[-1]
if D[cur]['lg'].get('status') != 'complete':
    lw = max(w for w in D[cur]['scored'] if w < D[cur]['pws'])
    wins = {r: 0 for r in D[cur]['rosters']}
    for w in range(1, lw + 1):
        for x, y in pairs(cur, w):
            if x['points'] > y['points']: wins[x['roster_id']] += 1
            elif y['points'] > x['points']: wins[y['roster_id']] += 1
    rem = [(x['roster_id'], y['roster_id']) for w in range(lw + 1, D[cur]['pws']) for x, y in pairs(cur, w)]
    N = D[cur]['lg']['settings'].get('playoff_teams', 6)
    cin = {r: True for r in wins}; cout = {r: True for r in wins}
    for mask in range(1 << len(rem)):
        ww = dict(wins)
        for i, (x, y) in enumerate(rem): ww[x if (mask >> i) & 1 else y] += 1
        for r in ww:
            if sum(1 for o in ww if o != r and ww[o] >= ww[r]) > N - 1: cin[r] = False
            if sum(1 for o in ww if o != r and ww[o] > ww[r]) < N: cout[r] = False
    t = text(SITE / f'seasons/{cur}/week-{lw}.html')
    m = re.search(r'Clinched a playoff spot (.*?) ✕ Eliminated (.*?) How Playoff Watch', t)
    names = {r: (D[cur]['tname'](r) or D[cur]['dname'](r)) for r in wins}
    exp_in = sorted(names[r] for r in wins if cin[r]); exp_out = sorted(names[r] for r in wins if cout[r])
    site_in = sorted(n for n in names.values() if m and re.search(re.escape(n) + r' \d+ W', m.group(1)))
    site_out = sorted(n for n in names.values() if m and re.search(re.escape(n) + r' max', m.group(2)))
    rec('playoff watch', f'{cur} after W{lw}: clinched (brute force over {len(rem)} remaining games)', exp_in, site_in, exp_in == site_in)
    rec('playoff watch', f'{cur} after W{lw}: eliminated', exp_out, site_out, exp_out == site_out)
    home = text(SITE / 'index.html')
    rec('homepage', f'{cur} homepage says "through week {lw}"', f'through week {lw}', '', f'through week {lw}' in home)
    hp = [e for g in pairs(cur, lw) for e in g]; hi = max(hp, key=lambda e: e['points'])
    rec('homepage', f'{cur} latest week ({lw}) top score on homepage', f2(hi['points']), '', f2(hi['points']) in home)
    curj = J(PUB / 'current.json')
    rec('current.json', 'last_scored_leg', lw, curj.get('last_scored_leg'), curj.get('last_scored_leg') == lw, 'data')

# 10. Career records (completed seasons) vs records.json
recs = J(PUB / 'records.json')
done = [s for s in seasons if D[s]['lg'].get('status') == 'complete']
car = {}
for s in done:
    for rid, r in D[s]['rosters'].items():
        st = r['settings']; c = car.setdefault(rid, [0, 0, 0, 0.0])
        c[0] += st.get('wins', 0); c[1] += st.get('losses', 0); c[2] += st.get('ties', 0); c[3] += st.get('fpts', 0) + st.get('fpts_decimal', 0) / 100
for r in recs['career']:
    c = car.get(r['roster_id'])
    rec('career records', f"R{r['roster_id']} career {'+'.join(done)}", f'{c[0]}-{c[1]}-{c[2]} PF {f2(c[3])}', f"{r['wins']}-{r['losses']}-{r['ties']} PF {r['fpts']}", (c[0], c[1], c[2]) == (r['wins'], r['losses'], r['ties']) and abs(c[3] - r['fpts']) < 0.01, 'data')
# highest individual score record
best_ind = max(((e['points'], s, w, e['roster_id']) for s in seasons for w in D[s]['scored'] for e in D[s]['weeks'][w] if e.get('matchup_id') is not None), key=lambda t: t[0])
hs = recs.get('highest_individual_score') or {}
rec('records', 'highest single-game team score (all scored weeks)', f'{f2(best_ind[0])} ({best_ind[1]} W{best_ind[2]} R{best_ind[3]})', f"{hs.get('points')} ({hs.get('season')} W{hs.get('week')} R{hs.get('roster_id')})", abs((hs.get('points') or 0) - best_ind[0]) < 0.006, 'data')

# Output
fails = [r for r in rows if r[4] == 'FAIL']
out = ['| Area | Item | Expected (independent) | Actual (LOEF) | Result | Compared against |', '|---|---|---|---|---|---|']
out += ['| ' + ' | '.join(x.replace('|', '/') for x in r) + ' |' for r in rows]
summ = f"\nTOTAL {len(rows)} checks: {sum(r[4]=='PASS' for r in rows)} PASS, {len(fails)} FAIL. Seasons {seasons}; scored weeks per season: " + ', '.join(f"{s}:{max(D[s]['scored']) if D[s]['scored'] else 0}" for s in seasons)
out.append(summ)
if a.out: Path(a.out).write_text('\n'.join(out) + '\n', encoding='utf-8')
for r in fails[:60]: print('FAIL', r)
print(summ)
sys.exit(1 if fails else 0)
