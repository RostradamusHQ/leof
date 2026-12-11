// Matchup-card layout audit, viewport 360..1600 step 40.
// Per card: layout (horizontal / two-row), card width, team-column widths, score alignment, VS shield between scores,
// mid-word line breaks in team/manager names, clipping/ellipsis, page overflow.
const { launch, page } = require('./lib');
const pages = ['/index.html', '/seasons/2023.html', '/seasons/2024.html', '/seasons/2025.html', '/seasons/2026.html',
  '/seasons/2023/week-5.html', '/seasons/2024/week-9.html', '/seasons/2025/week-12.html', '/seasons/2026/week-12.html',
  '/rivalries/1-vs-8.html', '/rivalries/2-vs-9.html', '/rivalries/1-vs-11.html', '/franchises/1.html', '/franchises/8.html'];
const B = (process.env.B || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const audit = () => {
  const out = [];
  // mid-word break: a text node's characters split across client rects inside a word
  const midword = (el) => {
    const bad = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      const s = n.nodeValue; const lines = new Map();
      for (let i = 0; i < s.length; i++) {
        const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1);
        const rect = r.getClientRects()[0]; if (!rect) continue;
        const key = Math.round(rect.top);
        if (!lines.has(key)) lines.set(key, { start: i, end: i });
        lines.get(key).end = i;
      }
      const ks = [...lines.keys()].sort((a, b) => a - b);
      for (let k = 1; k < ks.length; k++) {
        const prevEnd = lines.get(ks[k - 1]).end; const curStart = lines.get(ks[k]).start;
        // break is mid-word if char before break and first char of next line are both non-space
        const before = s[prevEnd], after = s[curStart];
        if (before && after && !/\s/.test(before) && !/\s/.test(after) && !(curStart === prevEnd + 1 && /\s/.test(s[curStart])) ) {
          // if the break is right after whitespace it's fine
          const between = s.slice(prevEnd + 1, curStart);
          if (!/\s/.test(before) && !/\s/.test(between)) bad.push(s.trim());
        }
      }
    }
    return bad;
  };
  for (const c of document.querySelectorAll('.mcard-link')) {
    const cr = c.getBoundingClientRect();
    if (cr.width === 0) continue;
    const areas = getComputedStyle(c).gridTemplateAreas;
    const layout = areas.includes('"ta sa"') ? 'two-row' : 'horizontal';
    const teams = [...c.querySelectorAll('.mc-team')];
    const tw = teams.map(t => t.getBoundingClientRect().width);
    const scores = [...c.querySelectorAll('.mc-score')];
    const mid = c.querySelector('.mc-mid');
    let vsBetween = null, scoreAlign = null, scoreGap = null;
    if (scores.length === 2 && mid) {
      const a = scores[0].getBoundingClientRect(), b = scores[1].getBoundingClientRect(), m = mid.getBoundingClientRect();
      if (layout === 'horizontal') {
        vsBetween = m.left >= a.right - 0.5 && m.right <= b.left + 0.5;
        scoreAlign = Math.abs((a.top + a.bottom) / 2 - (b.top + b.bottom) / 2) <= 1.5;
        // centred: midpoint of [scoreA.left, scoreB.right] vs card centre
        const pairMid = (a.left + b.right) / 2, cardMid = (cr.left + cr.right) / 2;
        scoreGap = Math.abs(pairMid - cardMid);
      } else {
        vsBetween = m.top >= a.bottom - 0.5 && m.bottom <= b.top + 0.5;
        scoreAlign = Math.abs(a.right - b.right) <= 1.5;   // right edges of the two scores line up
      }
    }
    let broken = [];
    for (const nm of c.querySelectorAll('.mc-name, .mc-mgr')) broken.push(...midword(nm));
    let clipped = 0;
    for (const nm of c.querySelectorAll('.mc-name')) {
      const st = getComputedStyle(nm);
      if (nm.scrollWidth > nm.clientWidth + 1 && st.overflow !== 'visible') clipped++;
      if (st.textOverflow === 'ellipsis' && nm.scrollWidth > nm.clientWidth + 1) clipped++;
      if (nm.getBoundingClientRect().right > cr.right + 1 || nm.getBoundingClientRect().left < cr.left - 1) clipped++;
    }
    out.push({ layout, cw: Math.round(cr.width), tmin: Math.round(Math.min(...tw)), vsBetween, scoreAlign,
      centreOffset: scoreGap === null ? null : Math.round(scoreGap * 10) / 10, broken, clipped,
      names: teams.map(t => (t.querySelector('.mc-name') || {}).textContent || '').join(' vs ') });
  }
  return { cards: out, overflow: document.documentElement.scrollWidth > window.innerWidth + 1 };
};
(async () => {
  // rc3: one Chrome process, a fresh isolated browser context per page load, and 4 widths measured
  // concurrently. The old version launched Chrome for every load and took 480-590 s, at the edge of
  // the 600 s per-step limit. Results are printed in width order, so the log format is unchanged.
  const b = await launch();
  const widths = []; for (let w = 360; w <= 1600; w += 40) widths.push(w);
  const fmt = v => v === Infinity ? '-' : v;
  const done = {};
  let ccFail = 0;
  const one = async (w) => {
    const agg = { w, cards: 0, horiz: 0, two: 0, horizTeamMin: Infinity, twoTeamMin: Infinity, vsFail: 0, alignFail: 0, broken: [], clipped: 0, overflow: 0, centreMax: 0 };
    for (const u of pages) {
      const ctx = await b.createBrowserContext();
      const p = await page(ctx, w, 1000);
      p.setDefaultNavigationTimeout(60000);
      await p.goto(B + u, { waitUntil: 'networkidle0' });
      const r = await p.evaluate(audit);
      await ctx.close();
      if (r.overflow) agg.overflow++;
      for (const c of r.cards) {
        agg.cards++;
        if (c.layout === 'horizontal') { agg.horiz++; agg.horizTeamMin = Math.min(agg.horizTeamMin, c.tmin); }
        else { agg.two++; agg.twoTeamMin = Math.min(agg.twoTeamMin, c.tmin); }
        if (c.vsBetween === false) agg.vsFail++;
        if (c.scoreAlign === false) agg.alignFail++;
        if (c.broken.length) agg.broken.push(u + ': ' + c.broken.join(' | '));
        agg.clipped += c.clipped;
        if (c.centreOffset !== null) agg.centreMax = Math.max(agg.centreMax, c.centreOffset);
      }
    }
    done[w] = agg;
  };
  const queue = widths.slice();
  await Promise.all([0, 1, 2, 3].map(async () => { while (queue.length) await one(queue.shift()); }));
  for (const w of widths) {
    const agg = done[w];
    console.log(String(w).padStart(4) + 'px  cards ' + agg.cards + '  horizontal ' + agg.horiz + ' (min team col ' + fmt(agg.horizTeamMin) + 'px)  two-row ' + agg.two + ' (min team col ' + fmt(agg.twoTeamMin) + 'px)  VS-between fails ' + agg.vsFail + '  score-align fails ' + agg.alignFail + '  centre offset max ' + agg.centreMax + 'px  mid-word breaks ' + agg.broken.length + '  clipped ' + agg.clipped + '  page overflow ' + agg.overflow);
    agg.broken.slice(0, 3).forEach(x => console.log('      ' + x));
    if (!agg.cards || agg.vsFail || agg.alignFail || agg.broken.length || agg.clipped || agg.overflow || agg.centreMax > 1) ccFail++;
  }
  await b.close();
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = ccFail ? 1 : 0;
})();
