// Captures de la direction 7. Lancer : node capture.js (depuis n'importe où)
const { chromium } = require('playwright');
const path = require('path');
const url = (q) => 'file://' + path.join(__dirname, 'index.html') + '?' + q;
const out = (f) => path.join(__dirname, 'shots', f);

(async () => {
  require('fs').mkdirSync(path.join(__dirname, 'shots'), { recursive: true });
  const browser = await chromium.launch();
  const shots = [
    ['m-accueil-clair.png', 'ecran=accueil&theme=clair', 'm', true],
    ['m-accueil-clair-ecran.png', 'ecran=accueil&theme=clair', 'm', false],
    ['m-accueil-sombre.png', 'ecran=accueil&theme=sombre', 'm', true],
    ['m-tache-clair.png', 'ecran=tache&theme=clair', 'm', true],
    ['m-machines-clair.png', 'ecran=machines&theme=clair', 'm', true],
    ['m-creer-clair.png', 'ecran=creer&theme=clair', 'm', false],
    ['d-accueil-clair.png', 'ecran=pc&theme=clair', 'd', false],
    ['d-accueil-sombre.png', 'ecran=pc&theme=sombre', 'd', false],
  ];
  for (const [f, q, kind, full] of shots) {
    const ctx = await browser.newContext(kind === 'm'
      ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
      : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    await page.goto(url(q));
    await page.waitForTimeout(150);
    const chk = await page.evaluate(() => {
      const sw = document.documentElement.scrollWidth, iw = innerWidth;
      const small = [...document.querySelectorAll('button, a, input, [role=switch]')]
        .filter((e) => e.offsetParent !== null)
        .map((e) => { const r = e.getBoundingClientRect(); return { t: (e.getAttribute('aria-label') || e.textContent).trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height) }; })
        .filter((r) => r.w < 44 || r.h < 44);
      const over = [...document.querySelectorAll('*')].filter((e) => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 0.5 && getComputedStyle(e).position !== 'fixed'; }).map((e) => e.className && String(e.className).slice(0, 40)).slice(0, 8);
      return { sw, iw, small, over };
    });
    console.log(f, JSON.stringify(chk));
    if (full) { const h = await page.evaluate(() => document.documentElement.scrollHeight); await page.setViewportSize({ width: 390, height: h }); await page.waitForTimeout(100); }
    await page.screenshot({ path: out(f), fullPage: full });
    await ctx.close();
  }
  await browser.close();
})();
