"""Check podium ties, exact midpoints, weekly outcomes and streaks."""
import sys
from pathlib import Path
from decimal import Decimal
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from honours import rank_week, summarize


class HonoursTests(unittest.TestCase):
    def test_shared_medal(self):
        rows = list(rank_week({1: 10, 2: 10, 3: 8, 4: 4}))
        self.assertEqual([r[2] for r in rows], [1, 1, 3, 4])

    def test_median(self):
        rows = list(rank_week({1: 10, 2: 8, 3: 8, 4: 4}))
        self.assertEqual([r[4] for r in rows], list('WTTL'))
        pair = list(rank_week({1: Decimal('100'), 2: Decimal('100.01')}))
        self.assertEqual(pair[0][3], Decimal('100.005'))
        self.assertEqual([r[4] for r in pair], ['L', 'W'])

    def test_streaks_and_records(self):
        games = [dict(rid=1, place=p, result=m, actual=a) for p, m, a in
                 zip([1, 3, 5, 6, 7, 2], 'WWWWLW', 'LWLLLW')]
        row = summarize({1: 'Test'}, games)[0]
        self.assertEqual((row['total'], row['best'], row['longest']), (3, 2, 3))
        self.assertEqual((row['record'], row['against'], row['diff']), ('2–4', '5–1', 3))


if __name__ == '__main__':
    unittest.main()
