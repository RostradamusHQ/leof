const { launch, page } = require('./lib');
const origin = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
const log = []; const ok = (name, cond, detail = '') => log.push(`${cond ? 'PASS' : 'FAIL'}  ${name}${detail ? '  — ' + detail : ''}`);
(async () => {
  const b = await launch();
  // Desktop
  let p = await page(b, 1440);
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  await p.keyboard.press('Tab');
  let a = await p.evaluate(() => ({ t: document.activeElement.textContent.trim(), cls: document.activeElement.className, vis: getComputedStyle(document.activeElement).left }));
  ok('first Tab stops on skip link', a.cls.includes('skip-link'), JSON.stringify(a));
  await p.keyboard.press('Enter');
  a = await p.evaluate(() => ({ h: location.hash, f: document.activeElement.id }));
  ok('skip link jumps to #main and moves focus', a.h === '#main' && a.f === 'main', JSON.stringify(a));
  // focus visible on nav links
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  for (let i = 0; i < 3; i++) await p.keyboard.press('Tab');
  a = await p.evaluate(() => { const s = getComputedStyle(document.activeElement); return { tag: document.activeElement.textContent.trim(), outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor }; });
  ok('focus ring visible on focused nav link', /solid 3px/.test(a.outline), JSON.stringify(a));
  // search combobox
  await p.focus('#site-search');
  await p.keyboard.type('burrow', { delay: 20 });
  await p.waitForSelector('#search-results:not([hidden]) li[role=option]');
  a = await p.evaluate(() => ({ n: document.querySelectorAll('#search-results li[role=option]').length, first: document.querySelector('#search-results li[role=option]').textContent.trim(), exp: document.getElementById('site-search').getAttribute('aria-expanded') }));
  ok('typing "burrow" opens listbox with results', a.n > 0 && a.exp === 'true', JSON.stringify(a));
  await p.keyboard.press('ArrowDown');
  a = await p.evaluate(() => ({ ad: document.getElementById('site-search').getAttribute('aria-activedescendant'), sel: document.querySelector('#search-results [aria-selected=true]')?.textContent.trim() }));
  ok('ArrowDown sets aria-activedescendant / aria-selected', !!a.ad && !!a.sel, JSON.stringify(a));
  await Promise.all([p.waitForNavigation({ waitUntil: 'networkidle0' }), p.keyboard.press('Enter')]);
  ok('Enter on active result navigates', /players\/6770\.html$|\.html$/.test(p.url()), p.url());
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  await p.focus('#site-search'); await p.keyboard.type('forgot', { delay: 20 });
  await p.waitForSelector('#search-results:not([hidden])');
  await p.keyboard.press('Escape');
  a = await p.evaluate(() => document.getElementById('search-results').hidden);
  ok('Escape closes results', a === true);
  // queries
  for (const [q, expect] of [['Bonitto', 'players/8280.html'], ['Forgot About Trey', 'franchises/8.html'], ['2025 champion', 'championships.html#season-2025'], ['O-Bijan', 'franchises/8.html'], ['closest game', 'seasons/2025/week-1/roster-1-vs-roster-2.html']]) {
    await p.goto(origin + '/search.html?q=' + encodeURIComponent(q), { waitUntil: 'networkidle0' });
    const hrefs = await p.evaluate(() => [...document.querySelectorAll('#search-page-results a')].map(a => a.getAttribute('href')));
    ok(`search page "${q}" finds ${expect}`, hrefs.some(h => h.endsWith(expect)), `${hrefs.length} results; top: ${hrefs.slice(0, 2)}`);
  }
  // details keyboard
  await p.goto(origin + '/seasons/2025.html', { waitUntil: 'networkidle0' });
  await p.focus('details.road > summary');
  let open0 = await p.evaluate(() => document.querySelector('details.road').open);
  await p.keyboard.press('Enter');
  let open1 = await p.evaluate(() => document.querySelector('details.road').open);
  await p.keyboard.press('Space');
  let open2 = await p.evaluate(() => document.querySelector('details.road').open);
  ok('Road to the Championship <details> toggles with Enter and Space', !open0 && open1 && !open2, `closed→${open1 ? 'open' : 'closed'}→${open2 ? 'open' : 'closed'}`);
  await p.close();
  // Mobile
  p = await page(b, 390, 800, true);
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  let st = await p.evaluate(() => ({ btn: getComputedStyle(document.querySelector('.nav-toggle')).display, nav: getComputedStyle(document.getElementById('site-nav')).display, exp: document.querySelector('.nav-toggle').getAttribute('aria-expanded'), ctl: document.querySelector('.nav-toggle').getAttribute('aria-controls') }));
  ok('mobile: hamburger visible, menu collapsed, aria-controls=site-nav', st.btn !== 'none' && st.nav === 'none' && st.exp === 'false' && st.ctl === 'site-nav', JSON.stringify(st));
  await p.focus('.nav-toggle'); await p.keyboard.press('Enter');
  st = await p.evaluate(() => ({ nav: getComputedStyle(document.getElementById('site-nav')).display, exp: document.querySelector('.nav-toggle').getAttribute('aria-expanded') }));
  ok('mobile: Enter opens menu and sets aria-expanded=true', st.nav === 'flex' && st.exp === 'true', JSON.stringify(st));
  await p.keyboard.press('Tab');
  a = await p.evaluate(() => document.activeElement.textContent.trim());
  ok('mobile: Tab moves into first menu link', a === 'Home', a);
  await p.keyboard.press('Escape');
  st = await p.evaluate(() => ({ nav: getComputedStyle(document.getElementById('site-nav')).display, exp: document.querySelector('.nav-toggle').getAttribute('aria-expanded'), f: document.activeElement.className }));
  ok('mobile: Escape closes menu and returns focus to button', st.nav === 'none' && st.exp === 'false' && st.f.includes('nav-toggle'), JSON.stringify(st));
  await p.close();
  // Dropdown groups, sortable tables, filters, breadcrumbs, prev/next (desktop)
  p = await page(b, 1440, 900);
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  await p.focus('.nav-btn[aria-controls=menu-history]');
  await p.keyboard.press('Enter');
  st = await p.evaluate(() => ({ exp: document.querySelector('.nav-btn[aria-controls=menu-history]').getAttribute('aria-expanded'), vis: getComputedStyle(document.getElementById('menu-history')).display }));
  ok('dropdown: Enter on group button opens menu (aria-expanded=true)', st.exp === 'true' && st.vis === 'block', JSON.stringify(st));
  await p.keyboard.press('ArrowDown'); await p.keyboard.press('ArrowDown');
  a = await p.evaluate(() => document.activeElement.textContent.trim());
  ok('dropdown: ArrowDown moves through menu links', a.length > 0 && a !== 'History', a);
  await p.keyboard.press('Escape');
  st = await p.evaluate(() => ({ exp: document.querySelector('.nav-btn[aria-controls=menu-history]').getAttribute('aria-expanded'), f: document.activeElement.getAttribute('aria-controls') }));
  ok('dropdown: Escape closes and refocuses the group button', st.exp === 'false' && st.f === 'menu-history', JSON.stringify(st));
  await p.keyboard.press('Enter'); await p.click('main'); 
  st = await p.evaluate(() => document.querySelector('.nav-btn[aria-controls=menu-history]').getAttribute('aria-expanded'));
  ok('dropdown: clicking outside closes it', st === 'false', st);
  await p.keyboard.press('Tab');
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  await p.focus('.nav-btn[aria-controls=menu-history]'); await p.keyboard.press('Enter');
  for (let i = 0; i < 6; i++) await p.keyboard.press('Tab'); await new Promise(r => setTimeout(r, 150));
  st = await p.evaluate(() => document.querySelector('.nav-btn[aria-controls=menu-history]').getAttribute('aria-expanded'));
  ok('dropdown: tabbing out of the group closes it', st === 'false', st);
  await p.goto(origin + '/seasons/2025.html', { waitUntil: 'networkidle0' });
  st = await p.evaluate(() => ({ crumbs: [...document.querySelectorAll('.crumbs li')].map(l => l.textContent.trim()), cur: document.querySelector('.crumbs [aria-current=page]') && document.querySelector('.crumbs [aria-current=page]').textContent, pn: document.querySelectorAll('.prevnext a').length }));
  ok('breadcrumbs + prev/next on a season page', st.crumbs.length === 3 && st.cur === '2025 season' && st.pn === 2, JSON.stringify(st));
  await p.focus('table.sortable thead th:nth-child(6) .sort-btn');
  await p.keyboard.press('Enter');
  st = await p.evaluate(() => ({ as: document.querySelector('table.sortable thead th:nth-child(6)').getAttribute('aria-sort'), first: document.querySelector('table.sortable tbody tr td:nth-child(6)').textContent, f: document.activeElement.className }));
  ok('sortable: Enter on PF header sorts (aria-sort set, button keeps focus)', !!st.as && st.f === 'sort-btn', JSON.stringify(st));
  await p.keyboard.press('Space');
  st = await p.evaluate(() => ({ as: document.querySelector('table.sortable thead th:nth-child(6)').getAttribute('aria-sort'), vals: [...document.querySelectorAll('table.sortable tbody tr td:nth-child(6)')].map(t => parseFloat(t.textContent)) }));
  const sortedOK = st.vals.every((v, i, arr) => i === 0 || (st.as === 'ascending' ? arr[i - 1] <= v : arr[i - 1] >= v));
  ok('sortable: Space toggles direction; PF values actually ordered', sortedOK, JSON.stringify({ as: st.as, first3: st.vals.slice(0, 3), last: st.vals[st.vals.length - 1] }));
  await p.goto(origin + '/trades.html', { waitUntil: 'networkidle0' });
  await p.focus('form.filters select[name=season]'); await p.select('form.filters select[name=season]', '2024');
  // rc3: totals come from the page (trade cards) and the published dataset, not a hardcoded number.
  st = await p.evaluate(async () => {
    const all = document.querySelectorAll('article.tcard').length;
    const want = document.querySelectorAll('article.tcard[data-season="2024"]').length;
    let dataTotal = null;
    try { const base = document.querySelector('link[rel=stylesheet]').getAttribute('href').split('assets/')[0]; const d = await (await fetch(base + 'data/public/trades/all.json')).json(); dataTotal = Array.isArray(d) ? d.length : (d.trades || []).length; } catch (e) {}
    return { c: document.querySelector('.filter-count').textContent, u: location.search, live: document.querySelector('.filter-count').getAttribute('aria-live'), all, want, dataTotal };
  });
  ok('filter: season select filters trades, updates URL, announces count', st.c.trim() === `Showing ${st.want} of ${st.all}` && st.all === st.dataTotal && st.want > 0 && st.u.includes('season=2024') && st.live === 'polite', JSON.stringify(st));
  await p.goto(origin + '/seasons/2025/week-12/roster-1-vs-roster-2.html', { waitUntil: 'networkidle0' }).catch(() => {});
  await p.goto(origin + '/seasons/2025/week-12.html', { waitUntil: 'networkidle0' });
  await p.focus('.mcard-link');
  st = await p.evaluate(() => ({ o: getComputedStyle(document.activeElement).outlineStyle + ' ' + getComputedStyle(document.activeElement).outlineWidth, tag: document.activeElement.tagName, nested: document.querySelectorAll('a a').length, links: document.querySelectorAll('.mcard a').length, cards: document.querySelectorAll('.mcard').length }));
  ok('matchup card: whole card is one <a> with visible focus ring, no nested links', st.tag === 'A' && st.o.startsWith('solid') && st.nested === 0 && st.links === st.cards, JSON.stringify(st));
  await p.close();
  // No JS
  p = await page(b, 390, 800, true); await p.setJavaScriptEnabled(false);
  await p.goto(origin + '/', { waitUntil: 'networkidle0' });
  st = await p.evaluate(() => ({ btn: getComputedStyle(document.querySelector('.nav-toggle')).display, nav: getComputedStyle(document.getElementById('site-nav')).display, links: [...document.querySelectorAll('#site-nav a')].filter(a => a.offsetParent).length }));
  ok('JS disabled: no hamburger, full link list visible (16 links: Home + 15 grouped)', st.btn === 'none' && st.nav !== 'none' && st.links === 16, JSON.stringify(st));
  await p.close();
  console.log(log.join('\n')); console.log(`SUMMARY: ${log.filter(l => l.startsWith('PASS')).length} pass, ${log.filter(l => l.startsWith('FAIL')).length} fail`);
  // rc3: exit non-zero on any failure so run_all reports FAIL.
  process.exitCode = log.some(l => l.startsWith('FAIL')) ? 1 : 0;
  await b.close();
})();
