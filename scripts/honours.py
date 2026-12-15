"""Regular season only. Keep median results separate from league standings."""
from collections import Counter
from decimal import Decimal
import json
from statistics import median


def rank_week(scores):
    middle = median(scores.values())
    for rid, points in scores.items():
        place = 1 + sum(other > points for other in scores.values())
        result = 'W' if points > middle else 'L' if points < middle else 'T'
        yield rid, points, place, middle, result


def read_season(public, season):
    year = str(season['season'])
    rows = json.loads((public / 'standings' / (year + '.json')).read_text())
    names = {r['roster_id']: r['team_name'] or r['display_name'] for r in rows}
    weeks = min(season['playoff_week_start'] - 1, season['last_scored_leg'] or 0)
    entries = []
    for week in range(1, weeks + 1):
        file = public / 'matchups' / year / f'week-{week:02}.json'
        games = json.loads(file.read_text(), parse_float=Decimal)['games']
        scores, paths, outcomes = {}, {}, {}
        for g in games:
            if not g['scored'] or g['kind'] != 'regular' or str(g['season']) != year or g['week'] != week:
                raise ValueError(f'Unexpected matchup in {file}')
            for side in 'ab':
                rid = g['roster_' + side]
                if rid in scores:
                    raise ValueError(f'Duplicate team in {file}')
                scores[rid] = Decimal(g['points_' + side])
                paths[rid] = g['path']
                outcomes[rid] = 'T' if not g['winner'] else 'W' if g['winner'] == rid else 'L'
        if scores.keys() != names.keys():
            raise ValueError(f'Incomplete field in {file}')
        for rid, points, place, middle, result in rank_week(scores):
            entries.append(dict(rid=rid, week=week, year=year, points=points, place=place,
                                middle=middle, result=result, path=paths[rid], actual=outcomes[rid]))
    return names, entries


def summarize(names, entries):
    rows = []
    for rid, name in names.items():
        games = [g for g in entries if g['rid'] == rid]
        medals = Counter(g['place'] for g in games)
        streak = dry = best = longest = 0
        for g in games:
            streak = streak + 1 if g['place'] <= 3 else 0
            dry = 0 if streak else dry + 1
            best, longest = max(best, streak), max(longest, dry)
        def record(key):
            c = Counter(g[key] for g in games)
            return '–'.join(str(c[k]) for k in ('WLT' if c['T'] else 'WL'))
        podium = [medals[k] for k in (1, 2, 3)]
        wins = sum(g['result'] == 'W' for g in games)
        rows.append(dict(rid=rid, name=name, games=games, medals=podium, total=sum(podium),
                         best=best, longest=longest, record=record('actual'), against=record('result'),
                         wins=wins, diff=wins-sum(g['actual'] == 'W' for g in games)))
    return sorted(rows, key=lambda r: (-r['total'], *[-n for n in r['medals']], r['name'].lower()))
