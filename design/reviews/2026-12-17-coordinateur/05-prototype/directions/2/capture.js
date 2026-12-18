// Captures de la direction 2 : node capture.js (depuis n'importe où)
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const DIR = __dirname, OUT = path.join(DIR, 'shots'), URL = 'file://' + path.join(DIR, 'index.html');
const JOBS = [
  ['m-accueil-clair', 'accueil', 'clair', 'm', true], ['m-accueil-sombre', 'accueil', 'sombre', 'm', true],
  ['m-accueil-clair-ecran', 'accueil', 'clair', 'm', false], ['m-accueil-sombre-ecran', 'accueil', 'sombre', 'm', false],
  ['m-tache-clair', 'tache', 'clair', 'm', true], ['m-tache-sombre', 'tache', 'sombre', 'm', true],
  ['m-machines-clair', 'machines', 'clair', 'm', true], ['m-machines-sombre', 'machines', 'sombre', 'm', true],
  ['m-creer-clair', 'creer', 'clair', 'm', false], ['m-creer-sombre', 'creer', 'sombre', 'm', false],
  ['d-accueil-clair', 'pc', 'clair', 'd', true], ['d-accueil-sombre', 'pc', 'sombre', 'd', true],
];
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(); const rep = [];
  for (const [name, ecran, theme, kind, full] of JOBS) {
    const m = kind === 'm';
    const ctx = await b.newContext({ viewport: m ? { width: 390, height: 844 } : { width: 1280, height: 800 }, deviceScaleFactor: m ? 2 : 1, isMobile: m, hasTouch: m });
    const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
    await p.goto(`${URL}?ecran=${ecran}&theme=${theme}`); if (full && m) await p.evaluate(() => document.body.classList.add('full')); await p.waitForTimeout(200);
    const chk = await p.evaluate(() => {
      const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
      const small = [...document.querySelectorAll('button, a')].filter(vis).filter(e => e.getBoundingClientRect().height < 43.5 && !e.closest('.desk')).map(e => (e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().height));
      const over = [...document.querySelectorAll('body *')].filter(vis).filter(e => e.getBoundingClientRect().right > innerWidth + 0.5).map(e => e.className.baseVal ?? e.className).slice(0, 8);
      return { sw: document.documentElement.scrollWidth, iw: innerWidth, small: [...new Set(small)], over };
    });
    rep.push({ name, ...chk, errs });
    await p.screenshot({ path: path.join(OUT, name + '.png'), fullPage: full });
    await ctx.close();
  }
  console.log(JSON.stringify(rep)); await b.close();
})();
