// Captures de la direction 3. Usage : node capture.js
const { chromium } = require('playwright');
const path = require('path');
const url = (q) => 'file://' + path.join(__dirname, 'index.html') + '?' + q;
const shots = [
  ['m-accueil-clair', 'ecran=accueil&theme=clair', 'm', true],
  ['m-accueil-clair-ecran', 'ecran=accueil&theme=clair', 'm', false],
  ['m-accueil-sombre', 'ecran=accueil&theme=sombre', 'm', true],
  ['m-tache-clair', 'ecran=tache&theme=clair', 'm', true],
  ['m-machines-clair', 'ecran=machines&theme=clair', 'm', true],
  ['m-creer-clair', 'ecran=creer&theme=clair', 'm', false],
  ['d-accueil-clair', 'ecran=accueil-pc&theme=clair', 'd', false],
  ['d-accueil-sombre', 'ecran=accueil-pc&theme=sombre', 'd', false],
];
(async () => {
  const browser = await chromium.launch();
  for (const [name, q, dev, full] of shots) {
    const ctx = await browser.newContext(dev === 'm'
      ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }
      : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', e => errs.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await page.goto(url(q));
    await page.waitForTimeout(250);
    const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth, h: document.documentElement.scrollHeight }));
    if (full) { await page.setViewportSize({ width: dev === 'm' ? 390 : 1280, height: m.h }); await page.waitForTimeout(150); }
    await page.screenshot({ path: path.join(__dirname, 'shots', name + '.png'), fullPage: full });
    console.log(name, JSON.stringify(m), m.sw > m.iw ? 'DEBORDE' : 'ok', errs.join(' | '));
    await ctx.close();
  }
  await browser.close();
})();
