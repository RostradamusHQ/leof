// rc2 targeted regression checks (visual corrections, section 3 + player imagery).
// Usage: node rc2_targeted.js [baseUrl]   default http://localhost:8765/
// Env: LEOF_QA_OUT (results dir, default scripts/qa/results)
const fs = require('fs');
const path = require('path');
const lib = require('./lib');
const BASE = (process.argv[2] || 'http://localhost:8765/').replace(/\/?$/, '/');
const SITE = process.env.LEOF_SITE || path.resolve(__dirname, '..', '..', '_site');
const OUT = process.env.LEOF_QA_OUT || path.join(__dirname, 'results');

function allHtml(dir, acc = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) allHtml(p, acc); else if (e.name.endsWith('.html')) acc.push(p);
  }
  return acc;
}

(async () => {
  const results = [];
  const ok = (name, pass, detail) => { results.push({ name, pass, detail }); };
  const browser = await lib.launch();

  // 1. Motto centring vs crest centre, 360..1600
  {
    const widths = [360, 390, 414, 480, 600, 768, 820, 1024, 1280, 1366, 1440, 1536, 1600];
    const rows = [];
    for (const w of widths) {
      const p = await lib.page(browser, w, 900, w < 600);
      await p.goto(BASE, { waitUntil: 'networkidle0' });
      const r = await p.evaluate(() => {
        const crest = document.querySelector('.hero-crest');
        const motto = document.querySelector('.hero .motto');
        const c = crest.getBoundingClientRect();
        // glyph box of the motto text via Range (ignores padding/letter-spacing trailing space)
        const rg = document.createRange(); rg.selectNodeContents(motto);
        const m = rg.getBoundingClientRect();
        const h1 = document.querySelector('.hero h1, .hero .hero-title');
        const k = document.querySelector('.hero-kicker');
        const mid = (x) => (x.left + x.right) / 2;
        return {
          crest: mid(c), motto: mid(m), mottoText: motto.textContent.trim(),
          h1: h1 ? mid(h1.getBoundingClientRect()) : null,
          kicker: k ? mid(k.getBoundingClientRect()) : null,
          align: getComputedStyle(motto).textAlign,
        };
      });
      const off = r.motto - r.crest;
      rows.push(`${w}: motto-crest ${off.toFixed(1)}px${r.h1 !== null ? `, motto-h1 ${(r.motto - r.h1).toFixed(1)}` : ''}${r.kicker !== null ? `, motto-kicker ${(r.motto - r.kicker).toFixed(1)}` : ''} (${r.align})`);
      await p.close();
    }
    const offs = rows.map(s => Math.abs(parseFloat(s.split('motto-crest ')[1])));
    ok('Motto centred on crest 360-1600 (|offset| <= 2px)', Math.max(...offs) <= 2, rows.join('\n    '));
  }

  // 2. Matchup scoreboards: colours, underline, decimal alignment, VS centring, winner marker
  {
    const pages = ['seasons/index.html', 'seasons/2025.html', 'seasons/2026.html', 'seasons/2025/week-13/index.html', 'rivalries/3-vs-8.html', 'index.html'];
    const widths = [360, 390, 768, 1024, 1440];
    let cards = 0, winBad = [], loseBad = [], decoBad = [], vsBad = [], chipMissing = [], decBad = [];
    const golds = new Set(), loses = new Set();
    for (const rel of pages) {
      if (!fs.existsSync(path.join(SITE, rel))) continue;
      for (const w of widths) {
        const p = await lib.page(browser, w, 1000, w < 600);
        await p.goto(BASE + rel, { waitUntil: 'networkidle0' });
        const r = await p.evaluate(() => {
          const lum = (rgb) => { const [r, g, b] = rgb.match(/[\d.]+/g).slice(0, 3).map(Number).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
          const bgOf = (el) => { let e = el; while (e) { const c = getComputedStyle(e).backgroundColor; if (c && !/rgba\(0, 0, 0, 0\)|transparent/.test(c)) return c; e = e.parentElement; } return 'rgb(255,255,255)'; };
          const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
          const gold = getComputedStyle(document.documentElement).getPropertyValue('--gold-hi').trim();
          const goldRgb = (() => { const d = document.createElement('span'); d.style.color = gold; document.body.appendChild(d); const c = getComputedStyle(d).color; d.remove(); return c; })();
          const out = [];
          for (const card of document.querySelectorAll('.mcard')) {
            const a = card.querySelector('.mc-score.side-a'), b = card.querySelector('.mc-score.side-b');
            const mid = card.querySelector('.mc-mid');
            if (!a || !b) continue;
            const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
            const rv = mid ? (mid.querySelector('.vs-shield') || mid).getBoundingClientRect() : null;
            const info = (el) => {
              const cs = getComputedStyle(el);
              const decos = [cs.textDecorationLine];
              for (const ch of el.querySelectorAll('*')) decos.push(getComputedStyle(ch).textDecorationLine);
              if (cs.textDecorationLine === 'none') { /* check pseudo via computed? */ }
              const after = getComputedStyle(el, '::after');
              const afterVisible = after.content && after.content !== 'none' && after.display !== 'none' && parseFloat(after.height) > 0;
              return { color: cs.color, weight: cs.fontWeight, deco: decos, afterVisible, text: el.childNodes[0] ? el.childNodes[0].textContent.trim() : el.textContent.trim(), chip: !!el.querySelector('.win-chip'), srWinner: /winner/.test([...el.querySelectorAll('.sr-only')].map(x => x.textContent).join(' ')) };
            };
            const ia = info(a), ib = info(b);
            // decimal position: right edge of the digits before '.' using a range on the first text node
            const decX = (el) => {
              const num = el.querySelector('.sc-num') || el;
              const tn = [...num.childNodes].find(n => n.nodeType === 3 && n.textContent.includes('.'));
              if (!tn) return null;
              const i = tn.textContent.indexOf('.');
              if (i < 0) return null;
              const rg = document.createRange(); rg.setStart(tn, i); rg.setEnd(tn, i + 1);
              return rg.getBoundingClientRect().left;
            };
            const horizontal = rv ? Math.abs((ra.top + ra.bottom) / 2 - (rb.top + rb.bottom) / 2) < 6 : false;
            let vsOffset = null;
            if (rv && horizontal) vsOffset = ((rv.left + rv.right) / 2) - ((ra.right + rb.left) / 2);
            const cardR = card.getBoundingClientRect();
            let vsCard = null;
            if (rv && horizontal) vsCard = ((rv.left + rv.right) / 2) - ((cardR.left + cardR.right) / 2);
            out.push({ ia, ib, goldRgb, contrastA: contrast(ia.color, bgOf(a)), contrastB: contrast(ib.color, bgOf(b)),
              winA: a.classList.contains('is-win'), winB: b.classList.contains('is-win'),
              horizontal, vsOffset, vsCard, decA: decX(a), decB: decX(b), cardLeft: cardR.left, textLen: [ia.text.length, ib.text.length] });
          }
          return out;
        });
        for (const c of r) {
          cards++;
          const tag = `${rel}@${w}`;
          for (const [side, inf, con] of [['A', c.ia, c.contrastA], ['B', c.ib, c.contrastB]]) {
            const isWin = side === 'A' ? c.winA : c.winB;
            const isLose = side === 'A' ? c.winB : c.winA;
            if (isWin) {
              golds.add(inf.color);
              if (inf.color !== c.goldRgb) winBad.push(`${tag} ${side} ${inf.color} != gold ${c.goldRgb}`);
              if (!inf.chip || !inf.srWinner) chipMissing.push(`${tag} ${side}`);
            }
            if (isLose) { loses.add(`${inf.color} (${con.toFixed(2)}:1)`); if (con < 4.5) loseBad.push(`${tag} ${side} ${con.toFixed(2)}`); }
            if (inf.deco.some(d => d && d !== 'none') || inf.afterVisible) decoBad.push(`${tag} ${side} deco=${inf.deco} after=${inf.afterVisible}`);
          }
          if (c.horizontal) {
            if (c.vsOffset !== null && Math.abs(c.vsOffset) > 2) vsBad.push(`${tag} vs-between-scores ${c.vsOffset.toFixed(1)}px`);
            if (c.decA !== null && c.decB !== null) {
              // horizontal: score A right-aligned against VS, score B left-aligned: decimal dots should be equidistant from VS
            }
          }
        }
        // decimal alignment across cards: group by layout; compare decimal x relative to card left
        await p.close();
      }
    }
    ok('Winning score entire text = gold (--gold-hi)', winBad.length === 0, `${cards} cards checked; winning colours: ${[...golds].join(', ')}${winBad.length ? '\n    ' + winBad.slice(0, 5).join('\n    ') : ''}`);
    ok('Losing score contrast >= 4.5:1', loseBad.length === 0, `losing colours: ${[...loses].join(', ')}`);
    ok('No underline / decoration on score digits (incl. ::after bar)', decoBad.length === 0, decoBad.slice(0, 5).join('\n    '));
    ok('VS shield centred between scores (horizontal layout, |offset| <= 2px)', vsBad.length === 0, vsBad.slice(0, 5).join('\n    '));
    ok('Winner marked without colour alone (W chip + sr-only "winner")', chipMissing.length === 0, chipMissing.slice(0, 5).join('\n    '));
  }

  // 3. Decimal alignment: within each column of cards (cards sharing the same left edge), the decimal point
  //    of the LEFT scores has the same x-position across all cards, and the same for the RIGHT scores,
  //    regardless of franchise-name length. (Mirrored layout around the VS is intended; not tested for symmetry.)
  {
    const rows = [];
    let bad = [];
    for (const rel of ['index.html', 'seasons/2025.html', 'seasons/2025/week-13/index.html', 'seasons/2026.html', 'rivalries/3-vs-8.html', 'rivalries.html']) {
      if (!fs.existsSync(path.join(SITE, rel))) continue;
      for (const w of [360, 390, 768, 1024, 1440]) {
        const p = await lib.page(browser, w, 1000, w < 600);
        await p.goto(BASE + rel, { waitUntil: 'networkidle0' });
        const r = await p.evaluate(() => {
          const res = [];
          for (const card of document.querySelectorAll('.mcard')) {
            const a = card.querySelector('.mc-score.side-a'), b = card.querySelector('.mc-score.side-b');
            if (!a || !b) continue;
            const decR = (el) => { const num = el.querySelector('.sc-num') || el; const tn = [...num.childNodes].find(n => n.nodeType === 3 && n.textContent.includes('.')); if (!tn) return null; const i = tn.textContent.indexOf('.'); const rg = document.createRange(); rg.setStart(tn, i); rg.setEnd(tn, i + 1); const x = rg.getBoundingClientRect(); return (x.left + x.right) / 2; };
            const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
            const horizontal = Math.abs((ra.top + ra.bottom) / 2 - (rb.top + rb.bottom) / 2) < 6;
            const da = decR(a), db = decR(b);
            if (da === null || db === null) continue;
            const names = [...card.querySelectorAll('.mc-name')].map(n => n.textContent.trim().length);
            const cr = card.getBoundingClientRect();
            res.push({ layout: horizontal ? 'h' : 'v', decA: da, decB: db, cardLeft: Math.round(cr.left), nameLen: names.join('/') });
          }
          return res;
        });
        // group by layout + card column (left edge, 3px tolerance)
        const cols = [];
        for (const x of r) {
          let c = cols.find(c => c.layout === x.layout && Math.abs(c.left - x.cardLeft) <= 3);
          if (!c) { c = { layout: x.layout, left: x.cardLeft, items: [] }; cols.push(c); }
          c.items.push(x);
        }
        for (const c of cols) {
          const spread = (k) => Math.max(...c.items.map(x => x[k])) - Math.min(...c.items.map(x => x[k]));
          const sa = spread('decA'), sb = spread('decB');
          const lens = [...new Set(c.items.map(x => x.nameLen))];
          rows.push(`${rel}@${w} ${c.layout} column@${c.left}: ${c.items.length} cards; left-score decimal spread ${sa.toFixed(1)}px; right-score decimal spread ${sb.toFixed(1)}px; name-length combos ${lens.length}`);
          if (sa > 1.5 || sb > 1.5) bad.push(`${rel}@${w} ${c.layout}`);
        }
        await p.close();
      }
    }
    ok('Decimal points line up vertically across cards on each side (per card column, spread <= 1.5px, independent of name length)', bad.length === 0, rows.join('\n    '));
  }

  // 4. Zero player <img> site-wide + no sleepercdn player URLs
  {
    let imgs = 0, cdn = 0, pages = 0;
    const badFiles = [];
    for (const f of allHtml(SITE)) {
      pages++;
      const t = fs.readFileSync(f, 'utf8');
      const m = t.match(/<img[^>]*(assets\/players\/|sleepercdn\.com\/content\/nfl\/players)/g);
      if (m) { imgs += m.length; badFiles.push(path.relative(SITE, f)); }
      const c = t.match(/sleepercdn\.com\/(content\/nfl\/players|avatars\/thumbs\/players)/g);
      if (c) cdn += c.length;
    }
    ok('Zero player <img> elements site-wide', imgs === 0, `${pages} HTML pages; player <img>: ${imgs}; sleepercdn player URLs: ${cdn}${badFiles.length ? '; ' + badFiles.slice(0, 3).join(', ') : ''}`);
  }

  await browser.close();
  fs.mkdirSync(OUT, { recursive: true });
  const lines = results.map(r => `${r.pass ? 'PASS' : 'FAIL'}  ${r.name}\n    ${r.detail}`);
  const summary = `${results.filter(r => r.pass).length}/${results.length} targeted checks passed`;
  const text = lines.join('\n') + '\n\n' + summary + '\n';
  fs.writeFileSync(path.join(OUT, 'rc2-targeted-result.txt'), text);
  console.log(text);
  process.exit(results.every(r => r.pass) ? 0 : 1);
})().catch(e => { console.error(e); process.exit(2); });
