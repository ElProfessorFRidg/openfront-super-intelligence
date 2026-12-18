// node capture.js : captures de la direction 6 dans shots/
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const D = __dirname, OUT = path.join(D, 'shots'); fs.mkdirSync(OUT, { recursive: true });
const U = (e, t) => 'file://' + path.join(D, 'index.html') + `?ecran=${e}&theme=${t}`;
const JOBS = [
  ['m-accueil-clair', 'accueil', 'clair', 'm', true], ['m-accueil-sombre', 'accueil', 'sombre', 'm', true],
  ['m-accueil-clair-ecran', 'accueil', 'clair', 'm', false], ['m-tache-clair', 'tache', 'clair', 'm', true],
  ['m-machines-clair', 'machines', 'clair', 'm', true], ['m-creer-clair', 'creer', 'clair', 'm', false],
  ['d-accueil-clair', 'pc', 'clair', 'd', false], ['d-accueil-sombre', 'pc', 'sombre', 'd', false],
];
(async () => {
  const b = await chromium.launch(); const rep = [];
  for (const [n, e, t, f, full] of JOBS) {
    const m = f === 'm';
    const ctx = await b.newContext({ viewport: m ? { width: 390, height: 844 } : { width: 1280, height: 800 }, deviceScaleFactor: m ? 2 : 1, isMobile: m, hasTouch: m });
    const p = await ctx.newPage(); const errs = []; p.on('pageerror', x => errs.push(x.message));
    await p.goto(U(e, t)); if (full) await p.evaluate(() => document.documentElement.classList.add('pleine-page')); await p.waitForTimeout(200);
    const info = await p.evaluate(() => {
      const small = [...document.querySelectorAll('button, a, [role=switch]:not(span)')].filter(el => { const r = el.getBoundingClientRect(); return r.width && (r.height < 44 || r.width < 44); }).map(el => (el.className + ':' + el.textContent.trim().slice(0, 20) + ' ' + Math.round(el.getBoundingClientRect().width) + 'x' + Math.round(el.getBoundingClientRect().height)));
      return { sw: document.documentElement.scrollWidth, iw: innerWidth, sh: document.documentElement.scrollHeight, small: [...new Set(small)].slice(0, 12) };
    });
    rep.push({ n, ...info, errs });
    await p.screenshot({ path: path.join(OUT, n + '.png'), fullPage: full }); await ctx.close();
  }
  console.log(JSON.stringify(rep, null, 1)); await b.close();
})();
