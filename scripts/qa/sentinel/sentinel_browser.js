const { chromium } = require('playwright-core');
const fs = require('fs'); const path = require('path');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const B = process.argv[2]; const OUT = process.argv[3]; fs.mkdirSync(OUT, { recursive: true });
const pages = ['index.html','seasons/2026.html','seasons/2026/week-13.html','seasons/2026/week-13/roster-1-vs-roster-11.html','franchises/7.html','franchises/10.html','players/9221.html','rivalries.html','rivalries/1-vs-8.html','championships.html','records.html','drafts/2025.html','trades.html','search.html?q=Gibbs','players.html'];
(async () => {
  const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const res = { axe: {}, overflow: {}, console: {}, keyboard: {}, search: {} };
  for (const [tag, vp, mobile] of [['desktop', { width: 1440, height: 900 }, false], ['mobile', { width: 390, height: 844 }, true]]) {
    const ctx = await br.newContext({ viewport: vp, isMobile: mobile, hasTouch: mobile, deviceScaleFactor: 1 });
    const pg = await ctx.newPage();
    pg.on('console', m => { if (m.type() === 'error') (res.console[pg.url()] ||= []).push(m.text().slice(0, 150)); });
    pg.on('pageerror', e => (res.console[pg.url()] ||= []).push('pageerror ' + e.message.slice(0, 150)));
    for (const p of pages) {
      const r = await pg.goto(B + p, { waitUntil: 'networkidle' });
      const name = p.replace(/[\/?=]/g, '_');
      await pg.screenshot({ path: path.join(OUT, tag + '-' + name + '.png'), fullPage: false });
      const ov = await pg.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      res.overflow[tag + ' ' + p] = { status: r.status(), horizontalOverflowPx: ov };
      if (tag === 'desktop' || p === 'index.html') {
        await pg.addScriptTag({ content: AXE });
        const ax = await pg.evaluate(async () => { const r = await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] }); return r.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, ex: v.nodes[0] && v.nodes[0].target.join(' ') })); });
        res.axe[tag + ' ' + p] = ax;
      }
    }
    // keyboard: first 12 tab stops on the homepage
    await pg.goto(B + 'index.html', { waitUntil: 'networkidle' });
    const stops = [];
    for (let i = 0; i < 12; i++) { await pg.keyboard.press('Tab'); stops.push(await pg.evaluate(() => { const a = document.activeElement; const cs = getComputedStyle(a); const r = a.getBoundingClientRect(); return (a.tagName + ' ' + (a.getAttribute('aria-label') || a.textContent || '').trim().slice(0, 40)).replace(/\s+/g, ' ') + ' | outline=' + cs.outlineStyle + '/' + cs.outlineWidth + ' boxShadow=' + (cs.boxShadow !== 'none') + ' visible=' + (r.width > 0 && r.bottom > 0); })); }
    res.keyboard[tag] = stops;
    if (mobile) {
      const t = await pg.$('.nav-toggle');
      if (t) { await t.focus(); await pg.keyboard.press('Enter'); await pg.waitForTimeout(300); const exp = await t.getAttribute('aria-expanded'); await pg.screenshot({ path: path.join(OUT, 'mobile-menu-open.png') }); await pg.keyboard.press('Escape'); const exp2 = await t.getAttribute('aria-expanded'); const foc = await pg.evaluate(() => document.activeElement.className); res.keyboard['mobile menu'] = { openedWithEnter: exp, afterEscape: exp2, focusAfterEscape: foc }; }
      else res.keyboard['mobile menu'] = 'no .nav-toggle found';
    } else {
      const inp = await pg.$('input[type=search], input[role=combobox]');
      if (inp) { await inp.focus(); await pg.keyboard.type('Gibbs', { delay: 40 }); await pg.waitForTimeout(800); const opts = await pg.$$eval('[role=option]', os => os.slice(0, 5).map(o => o.textContent.trim().replace(/\s+/g, ' ').slice(0, 60))); await pg.keyboard.press('ArrowDown'); await pg.keyboard.press('Enter'); await pg.waitForTimeout(800); res.search = { options: opts, landedOn: pg.url() }; await pg.screenshot({ path: path.join(OUT, 'desktop-search-result.png') }); }
      else res.search = 'no search input on homepage';
    }
    await ctx.close();
  }
  // no-JS check
  const c2 = await br.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } }); const p2 = await c2.newPage(); await p2.goto(B + 'index.html');
  res.noJsNavLinks = await p2.$$eval('nav a', a => a.filter(x => x.offsetParent !== null).length); await p2.screenshot({ path: path.join(OUT, 'mobile-nojs-home.png') });
  await br.close();
  fs.writeFileSync(path.join(OUT, 'browser-results.json'), JSON.stringify(res, null, 1));
  const axSum = {}; for (const [k, v] of Object.entries(res.axe)) for (const x of v) { axSum[x.id + ' (' + x.impact + ')'] = (axSum[x.id + ' (' + x.impact + ')'] || 0) + x.n; }
  console.log(JSON.stringify({ axSum, overflow: Object.entries(res.overflow).filter(([k, v]) => v.horizontalOverflowPx > 0 || v.status !== 200), console: res.console, keyboard: res.keyboard, search: res.search, noJsNavLinks: res.noJsNavLinks }, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
