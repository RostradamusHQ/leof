from decimal import Decimal, ROUND_HALF_UP
import json

def enrich(rows, season, public):
    """Only use completed regular-season box scores. Fail on partial or duplicate coverage."""
    weeks = min(season['playoff_week_start'] - 1, season.get('last_scored_leg') or 0)
    totals = {row['roster_id']: Decimal(0) for row in rows}
    for week in range(1, weeks + 1):
        path = public / 'matchups' / str(season['season']) / f'week-{week:02}.json'
        seen = set()
        for game in json.loads(path.read_text(), parse_float=Decimal)['games']:
            if game['kind'] != 'regular' or not game['scored'] or game['week'] != week:
                raise ValueError(f'Unexpected matchup in {path}')
            for side, other in [('a', 'b'), ('b', 'a')]:
                rid = game['roster_' + side]
                opt = game['optimal_' + other]
                if rid in seen or not opt or opt['players_missing_eligibility'] or opt['points'] < game['points_' + other]:
                    raise ValueError(f'Check optimal lineup for opponent of roster {rid} in {path}')
                seen.add(rid)
                totals[rid] += opt['points']
        if seen != totals.keys():
            raise ValueError(f'Incomplete schedule in {path}')
    for row in rows:
        maximum = totals[row['roster_id']]
        row['maxpa'] = maximum if weeks else None
        row['eff'] = (Decimal(str(row['fpts_against'])) * 100 / maximum).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP) if maximum else None
        potential = Decimal(str(row.get('ppts') or 0))
        row['lineup_eff'] = (Decimal(str(row['fpts'])) * 100 / potential).quantize(
            Decimal('0.1'), rounding=ROUND_HALF_UP) if potential > 0 else None
