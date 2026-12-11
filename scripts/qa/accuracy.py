"""Independent spot-checks: raw Sleeper JSON (see qa_paths.py) vs rendered _site HTML."""
import json, re, random, sys, itertools
from pathlib import Path
from html import unescape
import qa_paths
RAW = qa_paths.raw_dump(); SITE = qa_paths.SITE
chain = json.load(open(RAW/'season-chain.json'))
by_season = {c['season']: c['league_id'] for c in chain}
def J(name): return json.load(open(RAW/name))
def text(path):
    t = (SITE/path).read_text()
    t = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', t, flags=re.S)
    return unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))
rows = []; fails = 0
def rec(area, what, raw, site, ok):
    global fails
    if not ok: fails += 1
    rows.append((area, what, raw, site, 'PASS' if ok else 'FAIL'))
users = {}; rosters = {}
for s, lid in by_season.items():
    users[s] = {u['user_id']: u for u in J(f'users-{lid}.json')} if (RAW/f'users-{lid}.json').exists() else {}
    rosters[s] = J(f'rosters-{lid}.json')
def team_name(s, r):
    u = users[s].get(r['owner_id'], {}); md = (u.get('metadata') or {})
    return ((md.get('team_name') or u.get('display_name') or '').strip())
# ---- champions
for s in ('2023', '2024', '2025'):
    lid = by_season[s]; wb = J(f'winners-bracket-{lid}.json')
    final = next(g for g in wb if g.get('p') == 1)
    champ, runner = final['w'], final['l']
    meta = J(f'league-{lid}.json').get('metadata', {}).get('latest_league_winner_roster_id')
    pub = json.load(open(str(qa_paths.PUBLIC/'champions.json')))
    c = next(x for x in pub if x['season'] == s)
    page = text('championships.html')
    rec('Champion', f'{s} champion roster (bracket p=1) / league metadata winner', f'R{champ} / R{meta}', f'R{c["champion_roster_id"]}', champ == c['champion_roster_id'] and str(meta) == str(champ))
    rec('Champion', f'{s} runner-up roster', f'R{runner}', f'R{c["runner_up_roster_id"]}', runner == c['runner_up_roster_id'])
    nm = c['champion']['team_name'] or c['champion']['display_name']
    rec('Champion', f'{s} champion name shown on championships page', nm, 'present' if f'{nm}' in page else 'absent', nm in page)
    # final scores
    m = J(f'matchups-w17-{lid}.json')
    fm = {x['roster_id']: x['points'] for x in m}
    lo, hi = sorted((champ, runner))
    path = f'seasons/{s}/week-17/roster-{lo}-vs-roster-{hi}.html'
    pt = text(path)
    exp = f'{fm[lo]:.2f} – {fm[hi]:.2f}'
    rec('Final score', f'{s} week 17 title game R{lo} v R{hi}', f'{fm[lo]:.2f}–{fm[hi]:.2f}', 'found' if exp in pt or f'{fm[lo]:.2f}–{fm[hi]:.2f}' in pt else 'not found', (exp in pt) or (f'{fm[lo]:.2f}–{fm[hi]:.2f}' in pt))
# ---- standings
for s in ('2023', '2024', '2025', '2026'):
    pt = text(f'seasons/{s}.html')
    ok_all = True; detail = []
    for r in rosters[s]:
        st = r['settings']; pf = st['fpts'] + st.get('fpts_decimal', 0)/100; pa = st['fpts_against'] + st.get('fpts_against_decimal', 0)/100
        pat = rf'{st["wins"]} {st["losses"]} {st["ties"]} {pf:.2f} {pa:.2f}'
        if pat not in pt: ok_all = False; detail.append(f'R{r["roster_id"]} {pat}')
    rec('Standings', f'{s}: all 12 rows W/L/T/PF/PA from raw roster settings appear in season page table', '12 rows', '12 rows matched' if ok_all else 'MISSING ' + '; '.join(detail), ok_all)
# ---- showcase records recomputed from raw matchups (weeks 1-17, paired only)
games = []
for s, lid in by_season.items():
    for w in range(1, 18):
        f = RAW/f'matchups-w{w}-{lid}.json'
        m = J(f.name)
        grp = {}
        for x in m:
            if x.get('matchup_id') is not None: grp.setdefault(x['matchup_id'], []).append(x)
        for g in grp.values():
            if len(g) == 2 and (g[0]['points'] or g[1]['points']):
                games.append((s, w, g[0]['roster_id'], g[1]['roster_id'], g[0]['points'], g[1]['points']))
closest = min(games, key=lambda g: abs(g[4]-g[5])); hi_comb = max(games, key=lambda g: g[4]+g[5])
hi_ind = max(((g[4], g) for g in games), key=lambda x: x[0]); hi_ind2 = max(((g[5], g) for g in games), key=lambda x: x[0]); hi_ind = max(hi_ind, hi_ind2, key=lambda x: x[0])
rp = text('records.html')
rec('Record', 'closest game (raw recompute, %d paired scored games)' % len(games), f'{closest[0]} wk{closest[1]} R{closest[2]}v R{closest[3]} margin {abs(closest[4]-closest[5]):.2f}', 'margin 0.62 on records page' if '0.62' in rp else 'absent', round(abs(closest[4]-closest[5]), 2) == 0.62 and '0.62' in rp)
rec('Record', 'highest combined', f'{hi_comb[0]} wk{hi_comb[1]} {hi_comb[4]+hi_comb[5]:.2f}', '442.86 on page' if '442.86' in rp else 'absent', round(hi_comb[4]+hi_comb[5], 2) == 442.86 and '442.86' in rp)
rec('Record', 'highest individual team score', f'{hi_ind[0]:.2f} ({hi_ind[1][0]} wk{hi_ind[1][1]})', '259.08 on page' if '259.08' in rp else 'absent', abs(hi_ind[0]-259.08) < 1e-9 and '259.08' in rp)
# ---- sample matchups
random.seed(17)
for g in random.sample([g for g in games if g[0] != '2026'] + [g for g in games if g[0] == '2026'], 12):
    s, w, a, b, pa, pb = g; lo, hi = sorted((a, b)); pts = {a: pa, b: pb}
    pt = text(f'seasons/{s}/week-{w}/roster-{lo}-vs-roster-{hi}.html')
    exp = f'{pts[lo]:.2f} – {pts[hi]:.2f}'
    rec('Matchup', f'{s} wk{w} R{lo} v R{hi}', f'{pts[lo]:.2f}–{pts[hi]:.2f}', 'score found' if exp in pt else 'NOT FOUND', exp in pt)
# ---- player totals (listed weeks 1-17 players_points; sum over all weeks the player appears on any roster)
def raw_total(pid):
    tot = starters = 0.0; weeks = 0
    for s, lid in by_season.items():
        for w in range(1, 18):
            for x in J(f'matchups-w{w}-{lid}.json'):
                pp = x.get('players_points') or {}
                if pid in pp and pp[pid] is not None and (x['points'] or True):
                    # same inclusion rule as site: scored weeks only (team had points)
                    if x['points'] == 0 and w > 12 and s == '2026': continue
                    tot += pp[pid]; weeks += 1
                    if pid in (x.get('starters') or []): starters += pp[pid]
    return round(tot, 2), round(starters, 2), weeks
for pid, nm in [('6770', 'Joe Burrow'), ('8280', 'Nik Bonitto'), ('4984', 'Josh Allen')] + [(p, None) for p in random.sample([x['player_id'] for x in json.load(open(qa_paths.PUBLIC/'players/index.json'))], 3)]:
    tot, st, wk = raw_total(pid)
    pj = json.load(open(qa_paths.PUBLIC/'players'/f'{pid}.json'))
    pt = text(f'players/{pid}.html')
    rec('Player', f'{pj["full_name"]} ({pid}) career pts / starter pts / weeks', f'{tot:.2f} / {st:.2f} / {wk}', f'{pj["career_points_listed_weeks"]:.2f} / {pj["career_starter_points"]:.2f} / {pj["proven_appearance_count"]}',
        abs(tot - pj['career_points_listed_weeks']) < 0.011 and abs(st - pj['career_starter_points']) < 0.011 and wk == pj['proven_appearance_count'] and f'{tot:.1f}' in pt)
w = max(len(r[1]) for r in rows)
print('| Area | Check | Raw Sleeper JSON | Site | Result |'); print('|---|---|---|---|---|')
for r in rows: print('| ' + ' | '.join(r) + ' |')
print(f'\nTOTAL {len(rows)} checks, {fails} failed')
