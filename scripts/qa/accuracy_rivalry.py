"""Rivalry summary + season-specific-name accuracy, recomputed independently from the refreshed RAW dump (data/raw in repo,
which mirrors the live Sleeper pull) and compared with the rendered rivalry pages / draft / trade pages."""
import json, re, itertools
from pathlib import Path
from html import unescape
import qa_paths
ROOT = qa_paths.ROOT; RAW = qa_paths.RAW_REPO; SITE = qa_paths.SITE
seasons = ['2023','2024','2025','2026']
def J(p): return json.load(open(p))
# season names from raw users/rosters
names = {}
for s in seasons:
    us = {u['user_id']: u for u in J(RAW/s/'users.json')}
    for r in J(RAW/s/'rosters.json'):
        u = us.get(r['owner_id'], {}); md = u.get('metadata') or {}
        tn = re.sub(r'\s+',' ', md.get('team_name') or '').strip() or None
        names[(s, r['roster_id'])] = (tn, u.get('display_name'))
def nm(s, rid):
    tn, dn = names[(s, rid)]
    return 'Amygedden' if (tn or dn) == 'amygedden' else tn or dn
# games from raw matchups (paired, scored) weeks 1-17 ; regular 1-14, playoff 15-17 (winners bracket games?)
# Use published kind from public matchups for regular/playoff classification? independent: use week<=14 regular.
games = {}   # (season, week, frozenset ids) -> dict
for s in seasons:
    _ls = J(RAW/s/'league.json')
    _last = int((_ls.get('settings') or {}).get('last_scored_leg') or 17) if _ls.get('status') == 'in_season' else 17
    for w in range(1, 18):
        if w > _last: continue   # live/partial week of the in-progress season is not final
        p = RAW/s/'matchups'/f'week-{w:02d}.json'
        if not p.exists(): continue
        m = J(p); by = {}
        for e in m:
            if e.get('matchup_id') is not None: by.setdefault(e['matchup_id'], []).append(e)
        for pair in by.values():
            if len(pair) != 2: continue
            a, b = sorted(pair, key=lambda e: e['roster_id'])
            if not (a.get('points') or b.get('points')): continue
            games[(s, w, a['roster_id'], b['roster_id'])] = (a['points'], b['points'])
# public kind classification (regular / playoff) to split playoff meetings: use public matchups kind flags, cross-checked by week
kinds = {}
for s in seasons:
    for w in range(1, 18):
        p = ROOT/'data/public/matchups'/s/f'week-{w:02d}.json'
        if p.exists():
            for g in J(p)['games']:
                kinds[(s, w, min(g['roster_a'], g['roster_b']), max(g['roster_a'], g['roster_b']))] = g['kind']
rows = []; fails = 0
def rec(area, what, raw, site, ok):
    global fails; fails += (not ok); rows.append((area, what, raw, site, 'PASS' if ok else 'FAIL'))
def text(p):
    t = (SITE/p).read_text(); t = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', t, flags=re.S)
    return unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))

pairs = list(itertools.combinations(range(1, 13), 2))
stat_ok = name_ok = 0; stat_n = name_n = 0
for a, b in pairs:
    ms = []
    for (s, w, x, y), (pa, pb) in games.items():
        if {x, y} == {a, b}:
            pts_a = pa if x == a else pb; pts_b = pb if x == a else pa
            ms.append(dict(season=s, week=w, pa=pts_a, pb=pts_b, kind=kinds.get((s, w, a, b), 'regular')))
    ms.sort(key=lambda g: (int(g['season']), g['week']))
    page = SITE/'rivalries'/f'{a}-vs-{b}.html'
    if not page.exists(): continue
    html = page.read_text()
    # parse summary table
    tbl = re.search(r'<table class="data rivalry-table">(.*?)</table>', html, re.S).group(1)
    trs = re.findall(r'<tr>(.*?)</tr>', tbl, re.S)
    got = {}
    for tr in trs[1:]:
        cells = [unescape(re.sub(r'<[^>]+>',' ', c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
        got[cells[0]] = (re.sub(r'\s+',' ',cells[1]), re.sub(r'\s+',' ',cells[2]))
    def side(rid, oth, subset):
        res = []
        for g in subset:
            mine, theirs = (g['pa'], g['pb']) if rid == a else (g['pb'], g['pa'])
            res.append(('T' if mine == theirs else 'W' if mine > theirs else 'L', mine, theirs))
        w_ = sum(r[0]=='W' for r in res); l_ = sum(r[0]=='L' for r in res); t_ = sum(r[0]=='T' for r in res)
        longest = run = 0
        for r in res:
            run = run+1 if r[0]=='W' else 0; longest = max(longest, run)
        cur = 0
        for r in reversed(res):
            if r[0]=='W': cur += 1
            else: break
        marg = [r[1]-r[2] for r in res if r[0]=='W']
        return dict(w=w_, l=l_, t=t_, n=len(res), pct=(w_+0.5*t_)/len(res) if res else None, longest=longest, cur=cur, avg=sum(marg)/len(marg) if marg else None, nw=len(marg))
    reg = [g for g in ms if g['kind']=='regular']
    A = side(a, b, ms); B = side(b, a, ms); RA = side(a, b, reg); RB = side(b, a, reg)
    def rec2(s): return s.replace('–','-')
    checks = [
        ('Record, all meetings', f"{A['w']}-{A['l']}", f"{B['w']}-{B['l']}"),
        ('Win %, all meetings', f"{A['pct']*100:.1f}%" if A['pct'] is not None else '—', f"{B['pct']*100:.1f}%" if B['pct'] is not None else '—'),
        ('Win %, regular season', f"{RA['pct']*100:.1f}%" if RA['pct'] is not None else '—', f"{RB['pct']*100:.1f}%" if RB['pct'] is not None else '—'),
        ('Longest winning streak', str(A['longest']), str(B['longest'])),
        ('Current winning streak', str(A['current'] if 'current' in A else A['cur']), str(B['current'] if 'current' in B else B['cur'])),
    ]
    for label, ea, eb in checks:
        ga, gb = got.get(label, ('?', '?'))
        ok = rec2(ga).startswith(ea) and rec2(gb).startswith(eb)
        stat_n += 1; stat_ok += ok
        rec('Rivalry stats', f'R{a} v R{b}: {label}', f'{ea} / {eb}', f'{ga} / {gb}', ok)
    for label, e in (('Average margin of victory', (A, B)),):
        ga, gb = got.get(label, ('?', '?'))
        exp = []
        for S in e:
            exp.append(f"{S['avg']:.2f}" if S['avg'] is not None else '—')
        ok = ga.startswith(exp[0]) and gb.startswith(exp[1])
        stat_n += 1; stat_ok += ok
        rec('Rivalry stats', f'R{a} v R{b}: average margin of victory', ' / '.join(exp), f'{ga} / {gb}', ok)
    # notable meetings
    if ms:
        mg = lambda g: round(abs(g['pa']-g['pb']), 2)
        cands = {'Closest meeting': [g for g in ms if mg(g) == min(mg(x) for x in ms)],
                 'Biggest win': [g for g in ms if mg(g) == max(mg(x) for x in ms)],
                 'Highest combined score': [g for g in ms if round(g['pa']+g['pb'],2) == max(round(x['pa']+x['pb'],2) for x in ms)]}
        nl = re.search(r'<ul class="notable-list">(.*?)</ul>', html, re.S)
        nt = unescape(re.sub(r'<[^>]+>',' ', nl.group(1))) if nl else ''
        nt = re.sub(r'\s+',' ', nt)
        for lab in cands:
            keys = [f"{g['season']} week {g['week']}" for g in cands[lab]]
            key = ' or '.join(keys)
            seg = re.search(re.escape(lab) + r'(.*?)(?=Closest meeting|Biggest win|Highest combined score|Playoff meetings|$)', nt, re.S)
            ok = bool(seg) and any(k in seg.group(1) for k in keys)
            stat_n += 1; stat_ok += ok
            rec('Rivalry notable', f'R{a} v R{b}: {lab}', key, (seg.group(1).strip()[:70] if seg else 'missing'), ok)
    # meeting-card names per season
    cards = re.findall(r'<span class="mc-name">(.*?)</span>', html)
    exp_names = []
    for g in ms:
        exp_names += [nm(g['season'], a), nm(g['season'], b)]
    ok = sorted(unescape(c) for c in cards) == sorted(exp_names)
    name_n += 1; name_ok += ok
    rec('Season names', f'R{a} v R{b}: meeting-card names match season names with approved capitalization ({len(ms)} meetings)', f'{len(exp_names)} names', f'{len(cards)} names', ok)

# drafts and trades
for s in seasons:
    p = ROOT/'data/public/drafts'/f'{s}.json'
    d = J(p); bad = 0
    for pk in d['picks']:
        exp = names[(s, pk['roster_id'])]
        if (pk.get('team_name') or None) != exp[0]: bad += 1
    name_n += 1; name_ok += (bad == 0)
    rec('Season names', f'{s} draft picks: team name = that season raw users metadata.team_name', f'{len(d["picks"])} picks', f'{bad} mismatches', bad == 0)
bad = 0; n = 0
for t in J(ROOT/'data/public/trades/all.json'):
    for pt in t['parties']:
        n += 1
        if (pt.get('team_name') or None) != names[(str(t['season']), pt['roster_id'])][0]: bad += 1
name_n += 1; name_ok += (bad == 0)
rec('Season names', f'trade parties ({n}) team name = season raw name', n, f'{bad} mismatches', bad == 0)
# matchup box scores
bad = 0; n = 0
for s in seasons:
    for p in sorted((ROOT/'data/public/matchups'/s).glob('week-*.json')):
        for g in J(p)['games']:
            for side in 'ab':
                n += 1
                e = names[(s, g['roster_'+side])]
                if g['team_'+side] != (e[0] or e[1]): bad += 1
name_n += 1; name_ok += (bad == 0)
rec('Season names', f'box-score/week game names ({n}) = season raw name', n, f'{bad} mismatches', bad == 0)

out = ['| Area | Check | Raw | Site | Result |', '|---|---|---|---|---|']
for r in rows: out.append('| ' + ' | '.join(str(x) for x in r) + ' |')
out.append(f'\nTOTAL {len(rows)} checks, {fails} failed. Rivalry stats/notable: {stat_ok}/{stat_n}; season-name checks: {name_ok}/{name_n}')
print('\n'.join(out))
