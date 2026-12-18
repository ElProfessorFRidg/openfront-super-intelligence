// Captures de la direction 8 : node capture.js  (depuis ce dossier)
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const base = 'file://' + path.join(__dirname, 'index.html');
const OUT = path.join(__dirname, 'shots'); fs.mkdirSync(OUT, { recursive: true });
const M = [['m-accueil-clair', 'ecran=accueil&theme=clair', true], ['m-accueil-sombre', 'ecran=accueil&theme=sombre', true], ['m-tache-clair', 'ecran=tache&theme=clair', true], ['m-machines-clair', 'ecran=machines&theme=clair', true], ['m-creer-clair', 'ecran=creer&theme=clair', false], ['m-accueil-clair-ecran', 'ecran=accueil&theme=clair', false], ['m-tache-sombre', 'ecran=tache&theme=sombre', true], ['m-machines-sombre', 'ecran=machines&theme=sombre', true]];
const D = [['d-accueil-clair', 'ecran=accueil&appareil=pc&theme=clair'], ['d-accueil-sombre', 'ecran=accueil&appareil=pc&theme=sombre']];
(async () => {
  const b = await chromium.launch(); const rep = [];
  const check = async (p, n) => rep.push([n, await p.evaluate(() => {
    const small = [...document.querySelectorAll('button')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.height < 44 || r.width < 44) }).map(e => (e.className + ':' + e.textContent.trim().slice(0, 20) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height)));
    return { sw: document.documentElement.scrollWidth, iw: innerWidth, small };
  })]);
  let ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  for (const [n, q, full] of M) { const p = await ctx.newPage(); await p.goto(base + '?' + q + (full ? '&plein=1' : '')); await p.waitForTimeout(150); await check(p, n); await p.screenshot({ path: `${OUT}/${n}.png`, fullPage: full }); await p.close(); }
  ctx = await b.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  for (const [n, q] of D) { const p = await ctx.newPage(); await p.goto(base + '?' + q); await p.waitForTimeout(150); await check(p, n); await p.screenshot({ path: `${OUT}/${n}.png` }); await p.close(); }
  for (const [n, r] of rep) console.log(n, r.sw > r.iw ? 'DÉBORDE ' + r.sw : 'ok', r.small.length ? 'petites cibles: ' + r.small.join(' | ') : '');
  await b.close();
})();
