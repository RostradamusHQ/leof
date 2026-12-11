const { launch, page } = require('./lib');
const origin = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
(async () => {
  const b = await launch(); let problems = 0, trees = 0, names = 0; const out = [];
  for (const w of [390, 768, 1440]) {
    const p = await page(b, w, 900, w < 600);
    const urls = ['/championships.html', ...[2023, 2024, 2025, 2026].map(y => `/seasons/${y}.html`)];
    for (const u of urls) {
      await p.goto(origin + u, { waitUntil: 'networkidle0' });
      const res = await p.evaluate(() => {
        const r = [];
        document.querySelectorAll('.bracket-tree').forEach((t, ti) => {
          const kids = [...t.children].filter(c => !c.classList.contains('conn') && !c.classList.contains('bh'));
          const rects = kids.map(k => ({ c: k.className, r: k.getBoundingClientRect() }));
          let overlaps = 0;
          for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
            const a = rects[i].r, b = rects[j].r;
            if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) overlaps++;
          }
          const labels = [...t.querySelectorAll('.side .team, .champion-node .nm')];
          const trunc = labels.filter(e => e.scrollWidth > e.clientWidth + 1 || getComputedStyle(e).textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth);
          const cardsOutside = [...t.querySelectorAll('.game-card')].filter(c => { const tr = t.getBoundingClientRect(), cr = c.getBoundingClientRect(); return cr.right > tr.right + 1 || cr.left < tr.left - 1; }).length;
          r.push({ ti, kids: kids.length, overlaps, labels: labels.length, truncated: trunc.map(e => e.textContent.trim()), cardsOutside, treeW: Math.round(t.getBoundingClientRect().width) });
        });
        return r;
      });
      for (const t of res) { trees++; names += t.labels; const bad = t.overlaps || t.truncated.length || t.cardsOutside; if (bad) problems++;
        out.push(`${w}\t${u}\ttree#${t.ti}\tcards=${t.kids}\tlabels=${t.labels}\toverlaps=${t.overlaps}\ttruncated=${JSON.stringify(t.truncated)}\toutside=${t.cardsOutside}\twidth=${t.treeW}\t${bad ? 'PROBLEM' : 'OK'}`); }
    }
    await p.close();
  }
  console.log(out.join('\n')); console.log(`CHECKED ${trees} bracket trees, ${names} name labels; problems: ${problems}`);
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = problems ? 1 : 0;
  await b.close();
})();
