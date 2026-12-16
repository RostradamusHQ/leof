"""Display calculations only. Never write back to Sleeper or public snapshots."""
import json


def careers(rows, current):
    live = current['status'] == 'in_season' and current['last_scored_leg']
    standings = {s['roster_id']: s for s in current['standings']}
    result = []
    for old in rows:
        row = old.copy()
        if live:
            s = standings[row['roster_id']]
            for key in ('wins', 'losses', 'ties', 'fpts', 'fpts_against'):
                row[key] += s[key]
            row['seasons'] += 1
            if current['last_scored_leg'] >= current['playoff_week_start'] - 1:
                row['playoff_apps'] += int(s['rank'] <= current['playoff_teams'])
            row.update(team_name=s['team_name'], display_name=s['display_name'])
        games = row['wins'] + row['losses'] + row['ties']
        row['pct'] = (row['wins'] + .5 * row['ties']) / max(games, 1)
        result.append(row)
    return sorted(result, key=lambda r: (-r['titles'], -r['pct'], -r['fpts'], r['roster_id']))


def opening_override(ch):
    if not ch or str(ch['season']) != '2026' or not ch.get('provisional'):
        return False
    pairs = {frozenset((g['t1'], g['t2'])) for g in ch['losers_bracket'] if g['r'] == 1}
    return pairs != {frozenset((4, 1)), frozenset((5, 9))}


def steals(draft, public, current):
    year = int(draft['season'])
    if year < 2024:
        return []
    rows = []
    for pick in draft['picks']:
        path = public / 'players' / f"{pick['player_id']}.json"
        if not path.exists():
            return []
        starts = [a for a in json.loads(path.read_text())['appearances']
                  if a['started'] and a['kind'] == 'regular' and int(a['season']) >= year
                  and (str(a['season']) != str(current['season']) or a['week'] <= current['last_scored_leg'])]
        points = round(sum(a['points'] for a in starts), 2)
        rows.append(dict(pick, starts=len(starts), points=points))
    for row in rows:
        row['rank'] = 1 + sum(p['points'] > row['points'] for p in rows)
        row['gain'] = row['pick_no'] - row['rank']
    return sorted((r for r in rows if r['starts'] and r['points'] > 0 and r['gain'] > 0),
                  key=lambda r: (-r['gain'], r['rank']))
