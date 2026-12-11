// Rasterise assets/franchises/<id>/emblem.svg to logo.png (512) and logo-128.png, and emblem-small.svg to logo-small.png (64 px, shown at <=32 px).
// Usage: node scripts/emblems/rasterize.js 2 3 5 6 8   (needs scripts/qa/node_modules: puppeteer-core)
const fs = require('fs'), path = require('path');
const puppeteer = require(path.join(__dirname, '..', 'qa', 'node_modules', 'puppeteer-core'));
const ROOT = path.resolve(__dirname, '..', '..');
(async () => {
  const ids = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  for (const id of ids) {
    for (const [src, size, name] of [['emblem.svg', 512, 'logo.png'], ['emblem.svg', 128, 'logo-128.png'], ['emblem-small.svg', 64, 'logo-small.png']]) {
      const svg = fs.readFileSync(path.join(ROOT, 'assets', 'franchises', id, src), 'utf8');
      await page.setViewport({ width: size, height: size, deviceScaleFactor: 1 });
      await page.setContent('<html><body style="margin:0;background:transparent">' + svg.replace('width="512" height="512"', 'width="' + size + '" height="' + size + '"') + '</body></html>');
      await page.screenshot({ path: path.join(ROOT, 'assets', 'franchises', id, name), omitBackground: true, clip: { x: 0, y: 0, width: size, height: size } });
    }
    console.log('rasterised', id);
  }
  await browser.close();
})();
