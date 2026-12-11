const { launch, page } = require('./lib');
let alignFail = 0; // rc3: exit-code honesty
const B = (process.env.B || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const pages = ['/index.html', '/seasons/2023.html', '/seasons/2024.html', '/seasons/2025.html', '/seasons/2023/week-5.html', '/seasons/2024/week-9.html', '/seasons/2025/week-12.html', '/seasons/2026/week-12.html', '/rivalries/1-vs-8.html', '/rivalries/2-vs-9.html'];
(async () => {
  const b = await launch();
  for (const w of [1440, 768, 390]) {
    let cards = 0, mis = 0, clipped = 0, vsBetween = 0, longest = '';
    let heights = [];
    for (const u of pages) {
      const p = await page(b, w, 900, w < 600);
      await p.goto(B + u, { waitUntil: 'networkidle0' });
      const r = await p.evaluate(() => {
        const out = [];
        document.querySelectorAll('.mcard').forEach((c) => {
          const sa = c.querySelector('.mc-score.side-a'), sb = c.querySelector('.mc-score.side-b'), vs = c.querySelector('.mc-mid');
          const na = c.querySelector('.mc-team.side-a .mc-name'), nb = c.querySelector('.mc-team.side-b .mc-name');
          const ra = sa.getBoundingClientRect(), rb = sb.getBoundingClientRect(), rv = vs.getBoundingClientRect();
          // vertical alignment of the two scores: same vertical centre (desktop) or consistent right edge (mobile rows)
          const ca = (ra.top + ra.bottom) / 2, cb = (rb.top + rb.bottom) / 2;
          const between = (rv.left >= ra.right - 1 && rv.right <= rb.left + 1) || (rv.top >= ra.bottom - 1 && rv.bottom <= rb.top + 1);
          const clip = [na, nb].some((n) => n.scrollWidth > n.clientWidth + 1 || getComputedStyle(n).textOverflow === 'ellipsis');
          // rc2: layout is chosen by the CARD width (container query), not the viewport: detect it from the grid areas.
          const link = c.querySelector('.mcard-link') || c;
          const twoRow = getComputedStyle(link).gridTemplateAreas.includes('"ta sa"');
          // decimal point positions (rc2 score markup: integer span, '.', fraction span)
          const decX = (el) => { const num = el.querySelector('.sc-num') || el; const tn = [...num.childNodes].find(n => n.nodeType === 3 && n.textContent.includes('.')); if (!tn) return null; const i = tn.textContent.indexOf('.'); const rg = document.createRange(); rg.setStart(tn, i); rg.setEnd(tn, i + 1); const x = rg.getBoundingClientRect(); return (x.left + x.right) / 2; };
          out.push({ twoRow, decA: decX(sa), decB: decX(sb), cardLeft: Math.round(c.getBoundingClientRect().left), dy: Math.abs(ca - cb), rightA: ra.right, rightB: rb.right, between, clip, la: na.textContent.trim(), lb: nb.textContent.trim(), h: c.getBoundingClientRect().height });
        });
        return out;
      });
      // group by layout + column of cards: decimals of the left scores must share an x, same for the right scores
      const cols = [];
      for (const c of r) {
        let g = cols.find(g => g.twoRow === c.twoRow && Math.abs(g.left - c.cardLeft) <= 3);
        if (!g) { g = { twoRow: c.twoRow, left: c.cardLeft, items: [] }; cols.push(g); }
        g.items.push(c);
      }
      for (const g of cols) {
        const sp = (k) => { const v = g.items.map(x => x[k]).filter(x => x !== null); return v.length ? Math.max(...v) - Math.min(...v) : 0; };
        if (sp('decA') > 1.5 || sp('decB') > 1.5) mis += g.items.length;
      }
      for (const c of r) {
        cards++;
        if (c.clip) clipped++;
        if (c.between) vsBetween++;
        heights.push(c.h);
        if ((c.la + c.lb).length > longest.length) longest = c.la + ' vs ' + c.lb;
      }
      await p.close();
    }
    console.log(`${w}px: ${cards} matchup cards; decimal misalignment across cards in a column: ${mis}; names clipped/ellipsised: ${clipped}; VS shield between the scores: ${vsBetween}/${cards}; card height min/max ${Math.round(Math.min(...heights))}/${Math.round(Math.max(...heights))}px; longest pair: "${longest}"`);
    if (mis || clipped || vsBetween !== cards || !cards) alignFail++;
  }
  await b.close();
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = alignFail ? 1 : 0;
})();
