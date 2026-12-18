// node capture.js : produit les captures dans shots/
const { chromium } = require('playwright');
const path = require('path');
const base = 'file://' + path.join(__dirname, 'index.html');
const out = n => path.join(__dirname, 'shots', n);
(async () => {
  const b = await chromium.launch();
  const m = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  const d = await b.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  const jobs = [
    [m, 'accueil', 'clair', 'm-accueil-clair.png', true],
    [m, 'accueil', 'sombre', 'm-accueil-sombre.png', true],
    [m, 'accueil', 'clair', 'm-accueil-clair-ecran.png', false],
    [m, 'tache', 'clair', 'm-tache-clair.png', true],
    [m, 'machines', 'clair', 'm-machines-clair.png', true],
    [m, 'creer', 'clair', 'm-creer-clair.png', false],
    [d, 'pc', 'clair', 'd-accueil-clair.png', false],
    [d, 'pc', 'sombre', 'd-accueil-sombre.png', false],
  ];
  for (const [ctx, e, t, f, full] of jobs) {
    const p = await ctx.newPage();
    await p.goto(`${base}?ecran=${e}&theme=${t}${full ? '&plein=1' : ''}`);
    await p.waitForTimeout(150);
    const w = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    const small = await p.evaluate(() => [...document.querySelectorAll('button,a,[role=button],input')]
      .filter(el => el.offsetParent).map(el => { const r = el.getBoundingClientRect(); return [r.width, r.height, (el.getAttribute('aria-label') || el.textContent).trim().slice(0, 24)]; })
      .filter(([w, h]) => w > 0 && (h < 44 || w < 44)).map(x => `${x[2]} ${Math.round(x[0])}x${Math.round(x[1])}`));
    console.log(f, 'scrollWidth', w.join('/'), small.length ? 'petites cibles: ' + small.join(' | ') : '');
    await p.screenshot({ path: out(f), fullPage: full });
    await p.close();
  }
  await b.close();
})();
