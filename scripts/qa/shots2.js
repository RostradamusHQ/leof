const { launch, page } = require('./lib');
const B = (process.env.B || 'http://127.0.0.1:8765').replace(/\/+$/, '');  // tolerate a trailing slash in the base URL
(async () => {
  const b = await launch();
  const jobs = JSON.parse(process.argv[2]);
  for (const j of jobs) {
    const p = await page(b, j.w, j.h || 900, j.w < 600);
    await p.goto(B + j.url, { waitUntil: 'networkidle0' });
    if (j.pre) { for (const a of j.pre) { if (a.click) await p.click(a.click); if (a.wait) await new Promise(r => setTimeout(r, a.wait)); if (a.key) await p.keyboard.press(a.key); if (a.eval) await p.evaluate(a.eval); } }
    if (j.static) await p.addStyleTag({ content: '.site-header{position:static!important}' });
    if (j.sel) { const el = await p.$(j.sel); await el.screenshot({ path: j.out }); }
    else await p.screenshot({ path: j.out, fullPage: !!j.full });
    await p.close();
  }
  await b.close();
})();
