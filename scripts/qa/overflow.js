const { launch, page } = require('./lib');
const pages = require('./pages.json');
const origin = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
(async () => {
  const b = await launch(); let bad = 0, n = 0; const rows = [];
  for (const w of [390, 768, 1024, 1440]) {
    const p = await page(b, w, 900, w < 600);
    for (const u of pages) {
      await p.goto(origin + u, { waitUntil: 'networkidle0' }); n++;
      const m = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, bw: document.body.scrollWidth, iw: window.innerWidth,
        offenders: [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > window.innerWidth + 1 && !e.closest('.table-wrap, .bracket-scroll, .search-dropdown'); }).slice(0, 3).map(e => e.tagName + '.' + e.className) }));
      const ok = m.sw <= m.iw && m.bw <= m.iw; if (!ok) bad++;
      rows.push(`${w}\t${u}\tscrollWidth=${m.sw} bodyScroll=${m.bw} viewport=${m.iw}\t${ok ? 'OK' : 'OVERFLOW ' + m.offenders.join(',')}`);
    }
    await p.close();
  }
  console.log(rows.join('\n')); console.log(`CHECKED ${n} page/width combos; overflow failures: ${bad}`);
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = bad ? 1 : 0;
  await b.close();
})();
