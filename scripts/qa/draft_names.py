"""Check every rendered draft pick against its own season's source label."""
import json
import re
from html import unescape
from pathlib import Path

root = Path(__file__).resolve().parents[2]
site = root / '_site'
count = 0
for source in sorted((root / 'data/public/drafts').glob('[0-9][0-9][0-9][0-9].json')):
    draft = json.loads(source.read_text())
    board = (site / 'drafts' / (source.stem + '.html')).read_text().split('id="draft-board"')[1].split('</table>')[0]
    labels = re.findall(r'franchises/(\d+)\.html">([^<]+)</a>', board)
    expected = []
    for pick in draft['picks']:
        name = pick['team_name'] or pick['display_name']
        expected.append((str(pick['roster_id']), 'Amygedden' if name == 'amygedden' else name))
    assert [(rid, unescape(label)) for rid, label in labels] == expected, source
    count += len(labels)

assert count > 0
for path in [*site.rglob('*.html'), site / 'assets/search-index.json']:
    text = path.read_text()
    assert 'amygedden' not in text and '(display name)' not in text, path
print(f'Passed {count} picks and site-wide label checks')
