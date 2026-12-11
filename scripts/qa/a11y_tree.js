// Accessibility-tree walkthrough (rc3). NOT a screen-reader test: it dumps Chrome's computed accessibility
// tree (what a screen reader is given) for representative pages and checks a few structural properties.
// Usage: node scripts/qa/a11y_tree.js <origin incl. base, e.g. http://127.0.0.1:8765/>   Env: LEOF_QA_OUT
const fs = require('fs'), path = require('path');
const { launch, page } = require('./lib.js');
const BASE = process.argv[2] || 'http://127.0.0.1:8765/';
const OUT = process.env.LEOF_QA_OUT || path.join(__dirname, 'results');
const FENCE = '~~~';
const PAGES = ['index.html', 'franchises/3.html', 'franchises/index.html', 'seasons/2026.html',
  'seasons/2025/week-17/roster-1-vs-roster-8.html', 'players/10857.html', 'search.html', 'championships.html'];
function walk(n, depth, lines, acc) {
  if (!n) return;
  const name = (n.name || '').replace(/\s+/g, ' ').slice(0, 90);
  if (!['generic', 'none', 'StaticText', 'InlineTextBox', 'LineBreak'].includes(n.role)) {
    lines.push('  '.repeat(Math.min(depth, 12)) + n.role + (name ? ' "' + name + '"' : '') + (n.level ? ' [h' + n.level + ']' : '') + (n.expanded !== undefined ? ' expanded=' + n.expanded : ''));
  }
  acc.push(n);
  for (const c of n.children || []) walk(c, depth + 1, lines, acc);
}
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await launch(); const report = []; let fails = 0;
  for (const u of PAGES) {
    const p = await page(b, 1280, 900, false);
    await p.goto(BASE + u, { waitUntil: 'networkidle0' });
    const snap = await p.accessibility.snapshot({ interestingOnly: true });
    const lines = [], acc = []; walk(snap, 0, lines, acc);
    const roles = acc.map(n => n.role);
    // rc3: headings come from the FULL accessibility tree. Puppeteer's interestingOnly pruning drops a
    // heading whose only child is a link (e.g. championships.html <h2><a>Team</a></h2>), which made the
    // rc2/rc3 report show a false h1>h3 skip. Screen readers use the full platform tree.
    const full = await p.accessibility.snapshot({ interestingOnly: false });
    const heads = []; (function hw(n) { if (!n) return; if (n.role === 'heading') heads.push(n); (n.children || []).forEach(hw); })(full);
    const h1 = heads.filter(h => h.level === 1).length;
    const unnamedLinks = acc.filter(n => n.role === 'link' && !(n.name || '').trim()).length;
    const unnamedButtons = acc.filter(n => n.role === 'button' && !(n.name || '').trim()).length;
    const unnamedImgs = acc.filter(n => n.role === 'image' && !(n.name || '').trim()).length;
    const skips = []; let prev = 0; for (const h of heads) { if (prev && h.level > prev + 1) skips.push('h' + prev + '>h' + h.level + ' ' + (h.name || '').slice(0, 40)); prev = h.level; }
    const checks = { banner: roles.includes('banner'), navigation: roles.includes('navigation'), main: roles.includes('main'), contentinfo: roles.includes('contentinfo'), one_h1: h1 === 1, unnamed_links: unnamedLinks, unnamed_buttons: unnamedButtons, unnamed_images: unnamedImgs, heading_skips: skips };
    const ok = checks.banner && checks.navigation && checks.main && checks.contentinfo && checks.one_h1 && !unnamedLinks && !unnamedButtons && !unnamedImgs && !skips.length;
    if (!ok) fails++;
    report.push('### ' + u + ' — ' + (ok ? 'PASS' : 'CHECK') + '\n' + JSON.stringify(checks) + '\nHeadings: ' + heads.map(h => 'h' + h.level + ' ' + (h.name || '').slice(0, 50)).join(' | ') + '\n' + FENCE + '\n' + lines.slice(0, 120).join('\n') + (lines.length > 120 ? '\n... (' + (lines.length - 120) + ' more nodes)' : '') + '\n' + FENCE + '\n');
    await p.close();
  }
  await b.close();
  const tag = BASE.includes('/leof/') ? 'leof' : 'local';
  fs.writeFileSync(path.join(OUT, 'a11y-tree-' + tag + '.md'), '# Accessibility-tree walkthrough (' + BASE + ')\n\nAutomated dump of the Chrome accessibility tree. This is not a screen-reader test.\n\n' + report.join('\n'));
  console.log('a11y-tree ' + tag + ': ' + (PAGES.length - fails) + '/' + PAGES.length + ' pages pass structural checks; written a11y-tree-' + tag + '.md');
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = fails ? 1 : 0;
})();
