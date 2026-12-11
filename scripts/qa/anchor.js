const { launch, page } = require('./lib');
const B = (process.env.B || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const cases = [
  ['/championships.html#season-2024', '#season-2024', 1440],
  ['/championships.html#season-2025', '#season-2025', 1440],
  ['/index.html#standings', '#standings', 1440],
  ['/index.html#watch', '#watch', 1440],
  ['/seasons/2025.html#weeks', '#weeks', 1440],
  ['/seasons/2025.html#bracket', '#bracket', 1440],
  ['/franchises/8.html#name-history', '#name-history', 1440],
  ['/index.html#standings', '#standings', 390],
  ['/championships.html#season-2023', '#season-2023', 390],
  ['/franchises/8.html#trades', '#trades', 768],
];
(async () => {
  const b = await launch(); let ok = 0;
  for (const [url, sel, w] of cases) {
    const p = await page(b, w, 900, w < 600);
    await p.goto(B + url, { waitUntil: 'networkidle0' });
    await new Promise(r => setTimeout(r, 300));
    const r = await p.evaluate((sel) => {
      const h = document.querySelector('.site-header').getBoundingClientRect();
      const el = document.querySelector(sel); const e = el.getBoundingClientRect();
      // heading inside target if target is a section
      const hd = el.matches('h1,h2,h3') ? el : el.querySelector('h1,h2,h3');
      const hr = (hd || el).getBoundingClientRect();
      const pos = getComputedStyle(document.querySelector('.site-header')).position;
      return { headerBottom: Math.round(h.bottom), headerPos: pos, targetTop: Math.round(e.top), headingTop: Math.round(hr.top), heading: (hd||el).textContent.trim().slice(0,40) };
    }, sel);
    const pass = r.headingTop >= r.headerBottom - 1;
    ok += pass;
    console.log(`${pass ? 'PASS' : 'FAIL'}  ${w}px ${url}  header(${r.headerPos}) bottom=${r.headerBottom}  heading "${r.heading}" top=${r.headingTop}`);
    await p.close();
  }
  console.log(`SUMMARY: ${ok}/${cases.length} anchor jumps leave the heading below the sticky header`);
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = ok === cases.length ? 0 : 1;
  await b.close();
})();
