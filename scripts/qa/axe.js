const { launch, page } = require('./lib');
const fs = require('fs');
const axeSrc = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const origin = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const pages = ['/', '/franchises/8.html', '/players/6770.html', '/seasons/2025.html', '/championships.html', '/seasons/2025/week-17/roster-1-vs-roster-8.html', '/records.html', '/search.html?q=burrow', '/players/leaders.html', '/rules.html', '/seasons/2026/week-12.html', '/seasons/2025/week-17.html', '/rivalries/1-vs-2.html', '/trades.html', '/trades/1385044664188407808.html', '/drafts/2025.html', '/franchises/index.html', '/seasons/index.html'];
(async () => {
  const b = await launch(); const agg = {}; let n = 0;
  for (const w of [1440, 390]) {
    const p = await page(b, w, 900, w < 600);
    for (const u of pages) {
      await p.goto(origin + u, { waitUntil: 'networkidle0' });
      await p.evaluate(axeSrc);
      const r = await p.evaluate(() => axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'] } }).then(x => ({ v: x.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, help: v.help, sample: v.nodes.slice(0, 2).map(n => n.target.join(' ') + ' :: ' + (n.failureSummary || '').split('\n').slice(1, 2).join(' ')) })), passes: x.passes.length })));
      n++;
      for (const v of r.v) { const k = v.id; (agg[k] = agg[k] || { impact: v.impact, help: v.help, pages: [], nodes: 0, sample: v.sample }); agg[k].pages.push(`${w}${u}`); agg[k].nodes += v.n; }
      console.log(`${w} ${u}: violations=${r.v.length} (${r.v.map(v => v.id + 'x' + v.n).join(', ')}) rulesPassed=${r.passes}`);
    }
    await p.close();
  }
  console.log('\nAGGREGATE', n, 'page runs');
  for (const [k, v] of Object.entries(agg)) console.log(`- ${k} [${v.impact}] ${v.help}: ${v.nodes} nodes on ${v.pages.length} runs; e.g. ${v.sample[0]}`);
  if (!Object.keys(agg).length) console.log('No violations.');
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = Object.keys(agg).length ? 1 : 0;
  await b.close();
})();
