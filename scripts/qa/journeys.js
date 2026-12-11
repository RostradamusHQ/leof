// Realistic visitor journeys, executed with real clicks in headless Chrome. Prints a log.
const { launch, page } = require('./lib');
const B = (process.env.B || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const resolve = (href) => href.startsWith('http') ? href : (href.startsWith('/') ? new URL(B).origin + href : B + '/' + href);
const log = [];
const say = (s) => { console.log(s); log.push(s); };
async function clickLink(p, sel, label, state) {
  const href = await p.$eval(sel, (a) => a.getAttribute('href'));
  await Promise.all([p.waitForNavigation({ waitUntil: 'load' }), p.click(sel)]);
  state.clicks++;
  say(`  click ${state.clicks}: ${label} -> ${new URL(p.url()).pathname}${new URL(p.url()).search}`);
}
(async () => {
  const b = await launch();
  let ok = 0, total = 0;
  const check = (c, msg) => { total++; if (c) ok++; say(`  ${c ? 'PASS' : 'FAIL'}: ${msg}`); };

  // J1
  say('J1 manager: this week -> box score -> player -> that player\'s trade -> other franchise');
  { const p = await page(b, 1440); const st = { clicks: 0 };
    await p.goto(B + '/index.html', { waitUntil: 'load' });
    const n = await p.$$eval('#week .mcard-link', (a) => a.length); check(n === 6, `homepage week scoreboard has ${n} cards (6 expected)`);
    let found = false;
    for (let i = 0; i < n && !found; i++) {
      await p.goto(B + '/index.html', { waitUntil: 'load' }); st.clicks = 0;
      const sel = `#week .mcard:nth-child(${i + 1}) a.mcard-link`;
      await clickLink(p, sel, 'scoreboard card (whole card)', st);
      const players = await p.$$eval('.lineup-table a[href*="players/"]', (as) => as.map((a) => a.getAttribute('href')));
      for (const href of [...new Set(players)]) {
        const has = await (async () => { const q = await b.newPage(); await q.goto(resolve(href)); const t = await q.$('a[href*="trades/"]'); const r = t ? await q.$eval('a[href*="trades/"]', (a) => a.getAttribute('href')) : null; await q.close(); return r; })();
        if (has) {
          await clickLink(p, `a[href="${href}"]`, 'player in lineup', st);
          await clickLink(p, `a[href*="trades/"]`, 'player timeline: Trade record', st);
          const other = await p.$$eval('.t-side .t-team a', (as) => as.map((a) => a.getAttribute('href')));
          await clickLink(p, `.t-side .t-team a`, 'franchise in trade card', st);
          found = true; break;
        }
      }
    }
    check(found, `reached a franchise page via a player's trade in ${st.clicks} clicks from the homepage (page: ${new URL(p.url()).pathname})`);
    check(st.clicks <= 5, `<= 5 clicks (${st.clicks})`);
    await p.close(); }

  // J2
  say('J2 fan: 2025 champion path -> bracket -> final -> top player');
  { const p = await page(b, 1440); const st = { clicks: 0 };
    await p.goto(B + '/index.html', { waitUntil: 'load' });
    await clickLink(p, '#champion a[href*="championships.html#season-2025"]', 'champion section: 2025 bracket', st);
    const final = await p.$eval('#season-2025 a[href*="week-17"]', (a) => a.getAttribute('href')).catch(() => null);
    say(`  bracket anchor in view: ${await p.evaluate(() => location.hash)}; final link: ${final}`);
    await clickLink(p, '#season-2025 a[href*="week-17"]', 'bracket: championship game', st);
    const top = await p.$eval('.top-starter a', (a) => a.textContent.trim());
    await clickLink(p, '.top-starter a', `Top starter callout (${top})`, st);
    check(/players\//.test(p.url()) && st.clicks === 3, `player page '${top}' reached in ${st.clicks} clicks`);
    await p.close(); }

  // J3
  say('J3 rivalry: rivalries -> pair -> past meetings -> specific game');
  { const p = await page(b, 1440); const st = { clicks: 0 };
    await p.goto(B + '/index.html', { waitUntil: 'load' });
    await clickLink(p, '#legacies a[href*="rivalries.html"]', 'homepage: Rivalries link', st);
    await clickLink(p, 'table.data a[href*="rivalries/"]', 'a pair (meetings)', st);
    const head = await p.$eval('.rv-record', (e) => e.textContent.trim());
    say(`  rivalry header record: ${head}`);
    await clickLink(p, '.scoreboard .mcard-link', 'a past meeting card', st);
    check(/week-\d+\/roster/.test(p.url()) && st.clicks === 3, `specific game reached in ${st.clicks} clicks`);
    await p.close(); }

  // J4
  say('J4 draft research: drafts -> 2025 board filtered -> pick -> player -> franchise; Back restores state');
  { const p = await page(b, 1440, 900); const st = { clicks: 0 };
    await p.goto(B + '/index.html', { waitUntil: 'load' });
    await clickLink(p, '#legacies a[href*="drafts/index.html"]', 'homepage: Drafts link', st);
    await clickLink(p, '.index-cards a[href*="drafts/2025.html"]', '2025 draft card', st);
    await p.select('form.filters select[name=pos]', 'RB');
    await p.select('form.filters select[name=round]', '1');
    const c1 = await p.$eval('.filter-count', (e) => e.textContent);
    say(`  filters set: pos=RB, round=1 -> "${c1}", url ${new URL(p.url()).search}`);
    await p.click('#draft-board thead th:nth-child(3) .sort-btn');
    const sortUrl = new URL(p.url()).search;
    await p.evaluate(() => window.scrollTo(0, 260)); await new Promise((r) => setTimeout(r, 400));
    const y0 = await p.evaluate(() => Math.round(window.scrollY));
    const aria = await p.$eval('#draft-board thead th:nth-child(3)', (e) => e.getAttribute('aria-sort'));
    say(`  sorted by Franchise (aria-sort=${aria}), url ${sortUrl}, scrollY=${y0}`);
    const pl = await p.$eval('#draft-board tbody tr:not([data-filter-hidden]) a[href*="players/"]', (a) => a.getAttribute('href'));
    await clickLink(p, `a[href="${pl}"]`, 'a pick\'s player', st);
    const fr = await p.$eval('.hero-meta a[href*="franchises/"]', (a) => a.textContent.trim()).catch(() => null);
    say(`  player current franchise link: ${fr}`);
    if (fr) await clickLink(p, '.hero-meta a[href*="franchises/"]', 'current franchise', st);
    await p.goBack({ waitUntil: 'load' }); await p.goBack({ waitUntil: 'load' }); await new Promise((r) => setTimeout(r, 600));
    const back = await p.evaluate(() => ({ url: location.search, pos: document.querySelector('select[name=pos]').value, rnd: document.querySelector('select[name=round]').value, count: document.querySelector('.filter-count').textContent, y: Math.round(scrollY), aria: document.querySelector('#draft-board thead th:nth-child(3)').getAttribute('aria-sort') }));
    say(`  after Back x2: ${JSON.stringify(back)}`);
    check(back.pos === 'RB' && back.rnd === '1' && back.count === c1 && back.aria === aria, 'Back restores filters, count and sort');
    check(Math.abs(back.y - y0) <= 6, `Back restores scroll position (${y0} -> ${back.y})`);
    await p.close(); }

  // J4b trades filter + scroll
  say('J4b trades: filter season/franchise, open trade, Back');
  { const p = await page(b, 1440, 900);
    await p.goto(B + '/trades.html?season=2025', { waitUntil: 'load' });
    const c1 = await p.$eval('.filter-count', (e) => e.textContent); const sel = await p.evaluate(() => [document.querySelector('select[name=season]').value, document.querySelector('select[name=franchise]').value]);
    say(`  deep-link ?season=2025 -> selects ${sel.join(',')} -> "${c1}"`);
    await p.evaluate(() => window.scrollTo(0, 500)); await new Promise((r) => setTimeout(r, 400));
    await Promise.all([p.waitForNavigation(), p.evaluate(() => { const a = [...document.querySelectorAll('.tcard:not([data-filter-hidden]) .t-head a')].find((x) => { const r = x.getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight; }); a.click(); })]);
    await p.goBack({ waitUntil: 'load' }); await new Promise((r) => setTimeout(r, 600));
    const back = await p.evaluate(() => ({ s: document.querySelector('select[name=season]').value, f: document.querySelector('select[name=franchise]').value, c: document.querySelector('.filter-count').textContent, y: Math.round(scrollY) }));
    say(`  after Back: ${JSON.stringify(back)}`);
    check(back.s === '2025' && back.f === '' && back.c === c1, 'Back restores trade filters');
    check(Math.abs(back.y - 500) <= 6, `Back restores scroll (500 -> ${back.y})`);
    await p.close(); }

  // J5 mobile
  say('J5 mobile (390px): standings PF/PA, then search a player');
  { const p = await page(b, 390, 844, true); const st = { clicks: 0 };
    await p.goto(B + '/index.html', { waitUntil: 'load' });
    await p.click('.quick-links a[href="#standings"]'); st.clicks++; await new Promise((r) => setTimeout(r, 500));
    say(`  tap ${st.clicks}: quick link 'Standings' -> hash ${await p.evaluate(() => location.hash)}`);
    const reach = await p.evaluate(() => { const w = document.querySelector('#standings .table-wrap'); w.scrollLeft = w.scrollWidth; const th = [...document.querySelectorAll('#standings thead th')]; const pa = th.find((t) => /PA/.test(t.textContent)); const r = pa.getBoundingClientRect(); const wr = w.getBoundingClientRect(); return { scrollable: w.scrollWidth > w.clientWidth, paVisible: r.left >= wr.left - 1 && r.right <= wr.right + 1, pageOverflow: document.documentElement.scrollWidth > innerWidth }; });
    check(reach.paVisible && !reach.pageOverflow, `PA column reachable by sideways scroll inside the table (${JSON.stringify(reach)})`);
    await p.evaluate(() => window.scrollTo(0, 0));
    await p.type('#site-search', 'Bonitto'); await new Promise((r) => setTimeout(r, 500));
    const opts = await p.$$eval('#search-results [role=option]', (o) => o.length);
    await Promise.all([p.waitForNavigation(), p.click('#search-results [role=option] a')]); st.clicks += 2;
    say(`  tap/type: search 'Bonitto' (${opts} options) -> ${new URL(p.url()).pathname}`);
    check(/players\/8280/.test(p.url()), `reached Nik Bonitto profile; header (sticky) visible: ${await p.evaluate(() => getComputedStyle(document.querySelector('.site-header')).position)}`);
    await p.close(); }

  say(`\nJOURNEY CHECKS: ${ok}/${total} passed`);
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = ok === total ? 0 : 1;
  await b.close();
  { const _fs = require('fs'), _path = require('path'); const _out = process.env.LEOF_QA_OUT || _path.join(__dirname, 'results'); _fs.mkdirSync(_out, { recursive: true }); _fs.writeFileSync(_path.join(_out, 'journeys-result.txt'), log.join('\n') + '\n'); }
})();
