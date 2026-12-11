#!/usr/bin/env python3
"""Sentinel refresh / branding / determinism harness for LOEF (offline, disposable copies only).

Every scenario: copy the repository into a temp dir, git init + commit (so branding_sync has a git HEAD baseline,
exactly as in the GitHub runner), copy a Sleeper dump (pull_sleeper.py layout), apply a mutation, then run the
same steps as .github/workflows/sleeper-refresh.yml (minus network, gitleaks and the PR push):
pull_sleeper.py -> branding_sync.py -> validate -> repo_guard -> allowlist --check -> approved images -> branding lock
-> build_site (/leof/) -> check_links -> site guard, then the workflow's own "data changed?" decision.

Usage: python sentinel_refresh_tests.py --repo REPO --dump DUMP --players players-nfl.json --out OUTDIR [scenario ...]
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument('--repo', required=True); ap.add_argument('--dump', required=True); ap.add_argument('--players', required=True)
ap.add_argument('--out', required=True); ap.add_argument('scenarios', nargs='*')
A = ap.parse_args()
REPO, DUMP, OUT = Path(A.repo).resolve(), Path(A.dump).resolve(), Path(A.out).resolve()
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
CUR = '1312484971373412352'; L2023 = '986064785181601792'; L2024 = '1048688520887455744'
STEPS = [
    ('pull_sleeper', [PY, 'scripts/pull_sleeper.py']),
    ('branding_sync', [PY, 'scripts/branding_sync.py']),
    ('gate1_validate', [PY, 'scripts/validate.py']),
    ('gate2_repo_guard', [PY, 'scripts/repo_guard.py']),
    ('gate3_allowlist', [PY, 'scripts/public_allowlist.py', '--check']),
    ('gate5_images', [PY, 'scripts/approved_images_check.py']),
    ('gate5b_lock', [PY, 'scripts/branding_lock.py', '--check']),
    ('gate6_build', [PY, 'scripts/build_site.py']),
    ('gate7_links', [PY, 'scripts/check_links.py', '_site', '/leof/']),
    ('site_guard', [PY, 'scripts/repo_guard.py', '--site', '_site']),
]

def sh(cmd, cwd, env=None, timeout=1500):
    e = dict(os.environ); e.update(env or {}); e.pop('GITLEAKS_PATH', None)
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr)

def J(p): return json.loads(Path(p).read_text())
def W(p, o): Path(p).write_text(json.dumps(o, indent=2) + '\n')

def tree_hash(root, subdirs=('data', 'assets', '_site')):
    h = hashlib.sha256(); n = 0
    for sd in subdirs:
        for p in sorted((root / sd).rglob('*')):
            if p.is_file():
                h.update(p.relative_to(root).as_posix().encode()); h.update(hashlib.sha256(p.read_bytes()).digest()); n += 1
    return h.hexdigest(), n

def setup(tag):
    tmp = Path(tempfile.mkdtemp(prefix=f'sen-{tag}-'))
    work = tmp / 'repo'
    shutil.copytree(REPO, work, ignore=shutil.ignore_patterns('_site', '.cache', 'tmp-sleeper-dump', '__pycache__', 'node_modules', 'results'))
    sh(['git', 'init', '-q', '-b', 'main'], work)
    sh(['git', '-c', 'user.name=sentinel', '-c', 'user.email=s@example.invalid', 'add', '-A'], work)
    sh(['git', '-c', 'user.name=sentinel', '-c', 'user.email=s@example.invalid', 'commit', '-q', '-m', 'baseline rc4'], work)
    dump = tmp / 'dump'; shutil.copytree(DUMP, dump)
    return tmp, work, dump

def run_refresh(work, dump, stop_on_fail=True):
    env = {'SLEEPER_ARCHIVE': str(dump), 'SLEEPER_PLAYERS': A.players, 'SITE_BASE_PATH': '/leof/'}
    res = []
    for name, cmd in STEPS:
        rc, out = sh(cmd, work, env)
        last = [l for l in out.strip().splitlines() if l.strip()][-3:] if out.strip() else []
        res.append({'step': name, 'rc': rc, 'tail': ' / '.join(last)[-400:]})
        if rc != 0 and stop_on_fail: break
    # the workflow's "data changed?" decision
    rc1, _ = sh(['git', 'diff', '--quiet', '--', 'data/raw', 'data/public', 'data/branding', 'assets/franchises'], work)
    _, untracked_b = sh(['git', 'ls-files', '--others', '--exclude-standard', '--', 'data/branding'], work)
    _, untracked_all = sh(['git', 'ls-files', '--others', '--exclude-standard', '--', 'data/raw', 'data/public', 'assets/franchises'], work)
    _, changed = sh(['git', 'diff', '--name-only', '--', 'data', 'assets'], work)
    would_open_pr = not (rc1 == 0 and not untracked_b.strip())
    return res, {'would_open_pr': would_open_pr, 'changed_files': changed.split(), 'untracked_data_files_ignored_by_pr_check': untracked_all.split(), 'untracked_branding': untracked_b.split()}

def summarize(tag, res, git, extra=None):
    ok_all = all(r['rc'] == 0 for r in res) and len(res) == len(STEPS)
    failed = next((r for r in res if r['rc'] != 0), None)
    hist = sorted({f for f in git['changed_files'] if re.search(r'/(2023|2024|2025)(/|\.|-)', f)})
    d = {'scenario': tag, 'all_steps_passed': ok_all, 'first_failure': failed, 'steps': res,
         'would_open_pr': git['would_open_pr'], 'n_changed_files': len(git['changed_files']),
         'historical_files_changed (2023-2025)': hist[:40], 'n_historical_changed': len(hist),
         'untracked_data_files_ignored_by_pr_check': git['untracked_data_files_ignored_by_pr_check'][:20],
         'untracked_branding': git['untracked_branding']}
    d.update(extra or {})
    (OUT / f'{tag}.json').write_text(json.dumps(d, indent=2))
    print(f"[{tag}] all_steps_passed={ok_all} first_failure={(failed or {}).get('step')} :: {((failed or {}).get('tail') or '')[:220]}")
    print(f"      would_open_pr={git['would_open_pr']} changed={len(git['changed_files'])} historical_changed={len(hist)} {hist[:6]}")
    for k, v in (extra or {}).items(): print(f'      {k}: {str(v)[:300]}')
    return d

# ---------------- scenarios ----------------
def sc_baseline():
    tmp, work, dump = setup('baseline'); res, git = run_refresh(work, dump)
    h1 = tree_hash(work)
    # determinism: second identical run on top of the first result, then from a fresh copy
    res2, _ = run_refresh(work, dump); h2 = tree_hash(work)
    tmp2, work2, dump2 = setup('baseline2'); run_refresh(work2, dump2); h3 = tree_hash(work2)
    summarize('S00_baseline_and_determinism', res, git, {'tree_hash_run1': h1, 'tree_hash_rerun_same_tree': h2, 'tree_hash_fresh_copy': h3,
              'deterministic': h1[0] == h2[0] == h3[0]})
    shutil.rmtree(tmp2, ignore_errors=True); return tmp

def sc_partial_empty_week():
    tmp, work, dump = setup('emptyweek'); W(dump / f'matchups-w5-{L2023}.json', [])
    res, git = run_refresh(work, dump); summarize('S01_partial_API_2023_week5_empty', res, git); return tmp

def sc_partial_missing_user():
    tmp, work, dump = setup('missinguser'); u = J(dump / f'users-{CUR}.json'); W(dump / f'users-{CUR}.json', u[:-1])
    res, git = run_refresh(work, dump); summarize('S02_partial_API_2026_users_missing_one', res, git); return tmp

def sc_missing_file():
    tmp, work, dump = setup('missingfile'); (dump / f'transactions-w3-{L2024}.json').unlink()
    res, git = run_refresh(work, dump); _, st = sh(['git', 'status', '--porcelain'], work)
    summarize('S03_interrupted_dump_missing_file', res, git, {'working_tree_left_modified_files': len(st.splitlines())}); return tmp

def sc_truncated_json():
    tmp, work, dump = setup('truncated'); p = dump / f'rosters-{CUR}.json'; p.write_text(p.read_text()[:500])
    res, git = run_refresh(work, dump); _, st = sh(['git', 'status', '--porcelain'], work)
    summarize('S04_interrupted_truncated_json', res, git, {'working_tree_left_modified_files': len(st.splitlines())}); return tmp

def sc_hist_score_change():
    tmp, work, dump = setup('histchange'); p = dump / f'matchups-w3-{L2024}.json'; m = J(p)
    m[0]['points'] = round(m[0]['points'] + 10, 2); W(p, m)
    res, git = run_refresh(work, dump); summarize('S05_historical_score_changed_matchup_only', res, git)
    tmp2, work2, dump2 = setup('histchange2'); p = dump2 / f'matchups-w3-{L2024}.json'; m = J(p); rid = m[0]['roster_id']
    m[0]['points'] = round(m[0]['points'] + 10, 2); W(p, m)
    rp = dump2 / f'rosters-{L2024}.json'; rs = J(rp)
    for r in rs:
        if r['roster_id'] == rid: r['settings']['fpts'] += 10
    W(rp, rs)
    res, git = run_refresh(work2, dump2); summarize('S06_historical_score_changed_consistently', res, git); shutil.rmtree(tmp2, ignore_errors=True); return tmp

def sc_branding_attack():
    tmp, work, dump = setup('branding'); p = dump / f'users-{CUR}.json'; us = J(p)
    xss = '<img src=x onerror=alert(1)>"\'><script>alert(2)</script>'
    rosters = {r['owner_id']: r['roster_id'] for r in J(dump / f'rosters-{CUR}.json')}
    for u in us:
        rid = rosters.get(u['user_id'])
        md = u.setdefault('metadata', {})
        md['avatar'] = 'https://sleepercdn.com/uploads/sentinel' + hashlib.md5(u['user_id'].encode()).hexdigest()
        u['avatar'] = hashlib.md5((u['user_id'] + 'x').encode()).hexdigest()
        if rid == 1: md['team_name'] = xss
        if rid == 7: md['team_name'] = '../../../assets/brand/leof-crest'
        if rid == 10: md['team_name'] = 'A' * 300
        if rid == 4: u['display_name'] = 'Renamed🙂‮RTL'
    W(p, us)
    before = {f: hashlib.sha256((work / f).read_bytes()).hexdigest() for f in [x.relative_to(work).as_posix() for x in (work / 'assets').rglob('*') if x.is_file()]}
    res, git = run_refresh(work, dump)
    after = {f: hashlib.sha256((work / f).read_bytes()).hexdigest() for f in before if (work / f).exists()}
    changed_assets = [f for f in before if before[f] != after.get(f)]
    site = work / '_site'
    raw_script = sum(1 for f in site.rglob('*.html') if '<script>alert(2)</script>' in f.read_text(errors='ignore') or '<img src=x onerror' in f.read_text(errors='ignore'))
    esc = sum(1 for f in site.rglob('*.html') if '&lt;script&gt;alert(2)' in f.read_text(errors='ignore'))
    js = [f.relative_to(site).as_posix() for f in site.rglob('*.json') if '<script>alert(2)</script>' in f.read_text(errors='ignore')]
    pend = J(work / 'data/branding/pending-logo-changes.json') if (work / 'data/branding/pending-logo-changes.json').exists() else {}
    evil = [p.as_posix() for p in site.rglob('*') if 'leof-crest' in p.name and 'brand' not in p.as_posix()]
    summarize('S07_branding_attack_avatars_names_xss', res, git, {
        'assets_changed_by_refresh': changed_assets, 'html_files_with_UNESCAPED_payload': raw_script, 'html_files_with_escaped_payload': esc,
        'json_files_carrying_raw_payload (search index etc.)': js[:5],
        'pending_entries': len(pend.get('pending', [])), 'pending_types': sorted({e.get('type') for e in pend.get('pending', [])}),
        'path_like_name_created_files': evil[:5]})
    return tmp

def sc_owner_change():
    tmp, work, dump = setup('ownerchange'); p = dump / f'users-{CUR}.json'; us = J(p)
    rp = dump / f'rosters-{CUR}.json'; rs = J(rp)
    new = {'user_id': '999999999999999999', 'display_name': 'NewManager', 'is_owner': False, 'is_bot': False, 'league_id': CUR, 'metadata': {'team_name': 'Brand New Team'}}
    old_owner = next(r['owner_id'] for r in rs if r['roster_id'] == 4)
    us = [u for u in us if u['user_id'] != old_owner] + [new]
    for r in rs:
        if r['roster_id'] == 4: r['owner_id'] = new['user_id']
    W(p, us); W(rp, rs)
    res, git = run_refresh(work, dump)
    st23 = {r['roster_id']: r for r in J(work / 'data/public/standings/2023.json')}
    fr = {r['roster_id']: r for r in J(work / 'data/public/franchises.json')}
    summarize('S08_roster_changes_owner', res, git, {'2023 R4 name kept': (st23[4]['display_name'], st23[4]['team_name']), '2026 franchise R4 now': (fr[4]['display_name'], fr[4]['team_name'], fr[4]['primary'], fr[4]['logo'])})
    return tmp

def sc_week14_complete():
    tmp, work, dump = setup('week14'); lp = dump / f'league-{CUR}.json'; lg = J(lp)
    lg['settings']['last_scored_leg'] = 14; lg['settings']['last_report'] = 14; W(lp, lg)
    m13 = {e['roster_id']: e for e in J(dump / f'matchups-w13-{CUR}.json')}
    p14 = dump / f'matchups-w14-{CUR}.json'; m14 = J(p14)
    for e in m14:
        src = m13[e['roster_id']]
        e['starters'] = src['starters']; e['players_points'] = src['players_points']; e['starters_points'] = src.get('starters_points'); e['players'] = src.get('players', e.get('players'))
        e['points'] = round(src['points'] + (e['roster_id'] * 0.37), 2)
    W(p14, m14)
    res, git = run_refresh(work, dump)
    extra = {}
    site = work / '_site'
    extra['week-14 page built'] = (site / 'seasons/2026/week-14.html').exists()
    home = (site / 'index.html').read_text() if (site / 'index.html').exists() else ''
    extra['homepage says through week 14'] = 'through week 14' in re.sub(r'<[^>]+>', ' ', home)
    # developer accuracy suites against this newer site
    env = {'LEOF_SITE': str(site), 'LEOF_QA_OUT': str(OUT / 'week14-devqa')}
    for s in ('accuracy_cards', 'accuracy_story'):
        rc, out = sh([PY, f'scripts/qa/{s}.py'], work, env)
        tot = [l for l in out.splitlines() if l.startswith('TOTAL')]
        wk14 = sum(1 for l in out.splitlines() if l.startswith('| 2026 | 14 |') or 'Week 14' in l)
        extra[f'dev {s}'] = f'rc={rc} {tot[-1] if tot else out[-200:]} ; rows mentioning 2026 week 14: {wk14}'
    summarize('S09_week14_completes_dev_tests_do_not_expand', res, git, extra); return tmp

def sc_season_complete():
    tmp, work, dump = setup('seasoncomplete')
    lp = work / 'data/raw/2026/league.json'; lg = J(lp); lg['status'] = 'complete'; W(lp, lg)
    rc, out = sh([PY, 'scripts/validate.py'], work)
    d = {'scenario': 'S10_validate_after_2026_season_completes', 'validate_rc': rc, 'tail': out.strip().splitlines()[-6:]}
    (OUT / 'S10_validate_after_2026_season_completes.json').write_text(json.dumps(d, indent=2))
    print('[S10_validate_after_2026_season_completes] validate rc=', rc, ' / '.join(out.strip().splitlines()[-4:])[:400]); return tmp

def sc_lock_bypasses():
    tmp, work, dump = setup('lockbypass'); res = {}
    def chk():
        rc, out = sh([PY, 'scripts/branding_lock.py', '--check'], work); return rc
    # 1 motto constant in build_site.py
    p = work / 'scripts/build_site.py'; o = p.read_text(); p.write_text(o.replace('Championships Are Won. Legacies Are Built.', 'Planted Motto.'))
    rc = chk(); sh([PY, 'scripts/build_site.py'], work, {'SITE_OUT': str(tmp / 's1')}); shown = 'Planted Motto.' in (tmp / 's1/index.html').read_text()
    res['motto changed in scripts/build_site.py: lock rc / shown on site'] = (rc, shown); p.write_text(o)
    # 2 crest image reference in templates/base.html swapped for a franchise logo
    p = work / 'templates/base.html'; o = p.read_text(); n = o.count('leof-crest')
    p.write_text(o.replace('assets/brand/leof-crest', 'assets/franchises/9/logo')); rc = chk()
    sh([PY, 'scripts/build_site.py'], work, {'SITE_OUT': str(tmp / 's2')}); shown = 'franchises/9/logo' in (tmp / 's2/index.html').read_text()
    res['header crest swapped in templates/base.html: refs / lock rc / visible'] = (n, rc, shown); p.write_text(o)
    # 3 a colour outside :root in leof.css
    p = work / 'assets/css/leof.css'; o = p.read_text(); p.write_text(o + '\nbody{background:#00ff00 !important}\n'); rc = chk()
    res['CSS colour rule outside :root (body background) : lock rc'] = rc; p.write_text(o)
    # 4 logo replaced AND lock re-written (--write) by a non-owner change
    lp = work / 'assets/franchises/7/logo.png'; lp.write_bytes(lp.read_bytes() + b'tamper'); sh([PY, 'scripts/branding_lock.py', '--write'], work); rc = chk()
    res['logo tampered + branding_lock --write run: lock rc (0 = undetected)'] = rc
    sh(['git', 'checkout', '-q', '--', '.'], work)
    # 5 franchise colour changed in data/public/franchises.json only
    p = work / 'data/public/franchises.json'; o = p.read_text(); d = json.loads(o); d[0]['primary'] = '#00FF00'; p.write_text(json.dumps(d)); rc = chk()
    sh([PY, 'scripts/build_site.py'], work, {'SITE_OUT': str(tmp / 's5')}); shown = sum('#00FF00' in f.read_text(errors='ignore') for f in (tmp / 's5').rglob('*.html'))
    res['colour changed only in data/public/franchises.json: lock rc / html pages showing it'] = (rc, shown); p.write_text(o)
    (OUT / 'S11_branding_lock_bypasses.json').write_text(json.dumps(res, indent=2))
    print('[S11_branding_lock_bypasses]'); [print('     ', k, '=>', v) for k, v in res.items()]
    return tmp

def sc_no_git_direct_builder():
    tmp, work, dump = setup('nogit'); shutil.rmtree(work / '.git')
    env = {'SLEEPER_ARCHIVE': str(dump), 'SLEEPER_PLAYERS': A.players}
    p = dump / f'users-{CUR}.json'; us = J(p)
    for u in us: u.setdefault('metadata', {})['avatar'] = 'https://sleepercdn.com/uploads/nogit' + u['user_id'][-6:]
    W(p, us)
    rc1, o1 = sh([PY, 'scripts/build_data.py'], work, env)
    rc2, o2 = sh([PY, 'scripts/branding_sync.py'], work)
    rc3, o3 = sh([PY, 'scripts/branding_lock.py', '--check'], work)
    d = {'build_data rc': rc1, 'build_data tail': o1.strip().splitlines()[-3:], 'branding_sync (no git) rc/tail': (rc2, o2.strip().splitlines()[-1:]), 'lock rc': rc3, 'lock tail': o3.strip().splitlines()[-3:]}
    (OUT / 'S12_direct_builder_without_git.json').write_text(json.dumps(d, indent=2)); print('[S12_direct_builder_without_git]', d); return tmp

def sc_dedupe_branch():
    tmp = Path(tempfile.mkdtemp(prefix='sen-guard-'))
    out = {}
    br = tmp / 'b.txt'; br.write_text('')
    rc, o = sh([PY, str(REPO / 'scripts/refresh_guard.py'), '--event', 'workflow_dispatch', '--run-id', '42', '--run-attempt', '1', '--existing-branches', str(br), '--now', '2026-12-09T15:03:00Z'], REPO, {'GITHUB_OUTPUT': str(tmp / 'o1')})
    o1 = (tmp / 'o1').read_text() if (tmp / 'o1').exists() else o
    name = re.search(r'branch=(\S+)', o1); out['manual run 1'] = o1.strip().splitlines()
    if name:
        br.write_text('refs/heads/' + name.group(1) + '\n')
        rc, o = sh([PY, str(REPO / 'scripts/refresh_guard.py'), '--event', 'workflow_dispatch', '--run-id', '42', '--run-attempt', '1', '--existing-branches', str(br), '--now', '2026-12-09T15:03:00Z'], REPO, {'GITHUB_OUTPUT': str(tmp / 'o2')})
        out['same run id+attempt with that branch already existing (collision)'] = (rc, ((tmp / 'o2').read_text() if (tmp / 'o2').exists() else '').strip().splitlines(), o.strip()[-300:])
    rc, o = sh([PY, str(REPO / 'scripts/refresh_guard.py'), '--event', 'schedule', '--run-id', '43', '--run-attempt', '1', '--existing-branches', str(br), '--now', '2026-12-09T15:03:00Z'], REPO, {'GITHUB_OUTPUT': str(tmp / 'o3')})
    out['scheduled run, same ISO week already refreshed'] = ((tmp / 'o3').read_text() if (tmp / 'o3').exists() else o).strip().splitlines()
    rc, o = sh([PY, str(REPO / 'scripts/refresh_guard.py'), '--event', 'schedule', '--run-id', '44', '--run-attempt', '1', '--existing-branches', '/nonexistent', '--now', '2026-12-09T15:03:00Z'], REPO, {'GITHUB_OUTPUT': str(tmp / 'o4')})
    out['scheduled run, branch list unavailable (ls-remote failed)'] = (rc, ((tmp / 'o4').read_text() if (tmp / 'o4').exists() else o).strip().splitlines()[-4:])
    (OUT / 'S13_refresh_guard.json').write_text(json.dumps(out, indent=2)); print('[S13_refresh_guard]', json.dumps(out)[:1500]); return tmp

ALL = {'baseline': sc_baseline, 'emptyweek': sc_partial_empty_week, 'missinguser': sc_partial_missing_user, 'missingfile': sc_missing_file,
       'truncated': sc_truncated_json, 'histchange': sc_hist_score_change, 'branding': sc_branding_attack, 'ownerchange': sc_owner_change,
       'week14': sc_week14_complete, 'seasoncomplete': sc_season_complete, 'lockbypass': sc_lock_bypasses, 'nogit': sc_no_git_direct_builder,
       'guard': sc_dedupe_branch}
for name in (A.scenarios or list(ALL)):
    t = time.time(); tmp = ALL[name]()
    shutil.rmtree(tmp, ignore_errors=True)
    print(f'      ({time.time() - t:.0f}s)', flush=True)
