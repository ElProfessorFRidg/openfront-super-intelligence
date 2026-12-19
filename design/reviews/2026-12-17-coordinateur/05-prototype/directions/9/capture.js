// Captures de la direction 9 : node capture.js  (depuis ce dossier)
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const base = 'file://' + path.join(__dirname, 'index.html');
const OUT = path.join(__dirname, 'shots'); fs.mkdirSync(OUT, { recursive: true });
const M = [390, 844, 2], D = [1280, 800, 1];
const jobs = [
  ['m-accueil-clair', 'ecran=accueil&theme=clair', M, true],
  ['m-accueil-clair-ecran', 'ecran=accueil&theme=clair', M, false],
  ['m-accueil-sombre', 'ecran=accueil&theme=sombre', M, true],
  ['m-tache-clair', 'ecran=tache&theme=clair', M, false],
  ['m-machines-clair', 'ecran=machines&theme=clair', M, true],
  ['m-creer-clair', 'ecran=creer&theme=clair', M, false],
  ['m-accueil-calme-clair', 'ecran=accueil&theme=clair&etat=calme', M, false],
  ['m-accueil-defile-clair', 'ecran=accueil&theme=clair&scroll=560', M, false],
  ['d-accueil-clair', 'ecran=pc&theme=clair', D, false],
  ['d-accueil-sombre', 'ecran=pc&theme=sombre', D, false],
];
(async () => {
  const b = await chromium.launch(); const report = {};
  for (const [name, qs, [w, h, dpr], full] of jobs) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: dpr, isMobile: w < 500, hasTouch: w < 500 });
    const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
    await p.goto(base + '?' + qs); if (full) await p.evaluate(() => document.documentElement.classList.add('cap-full')); await p.waitForTimeout(300);
    const sc = /scroll=(\d+)/.exec(qs); if (sc) { await p.evaluate(y => scrollTo(0, y), +sc[1]); await p.waitForTimeout(400); }
    const m = await p.evaluate(() => {
      const small = [...document.querySelectorAll('button, a, [role=switch]')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.height < 44 || r.width < 44) && !e.closest('.switch-hit') && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).opacity !== '0'; }).map(e => (e.className + ' ' + e.textContent.trim()).slice(0, 50) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height));
      const blur = [...document.querySelectorAll('*')].filter(e => { const f = getComputedStyle(e).backdropFilter; return f && f !== 'none'; }).map(e => e.className);
      return { sw: document.documentElement.scrollWidth, iw: innerWidth, sh: document.documentElement.scrollHeight, small, blur };
    });
    m.errs = errs; report[name] = m;
    await p.screenshot({ path: path.join(OUT, name + '.png'), fullPage: full });
    await ctx.close();
  }
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 1)); console.log(JSON.stringify(report, null, 1)); await b.close();
})();
