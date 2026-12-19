// node capture.js : captures Playwright de la direction 4
const { chromium } = require('playwright');
const path = require('path');
const base = 'file://' + path.join(__dirname, 'index.html');
const shots = [
  ['m-accueil-clair', 'accueil', 'clair', 'm', true],
  ['m-accueil-sombre', 'accueil', 'sombre', 'm', true],
  ['m-accueil-clair-ecran', 'accueil', 'clair', 'm', false],
  ['m-accueil-ok-clair', 'accueil&etat=ok', 'clair', 'm', false],
  ['m-tache-clair', 'tache', 'clair', 'm', true],
  ['m-machines-clair', 'machines', 'clair', 'm', true],
  ['m-creer-clair', 'creer', 'clair', 'm', false],
  ['d-accueil-clair', 'pc', 'clair', 'd', false],
  ['d-accueil-sombre', 'pc', 'sombre', 'd', false],
];
(async () => {
  const b = await chromium.launch();
  for (const [nom, ecran, theme, f, plein] of shots) {
    const ctx = await b.newContext(f === 'm'
      ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
      : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    const pg = await ctx.newPage();
    await pg.emulateMedia({ reducedMotion: 'reduce' });
    await pg.goto(`${base}?ecran=${ecran}&theme=${theme}`);
    await pg.waitForTimeout(150);
    const m = await pg.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth,
      petits: [...document.querySelectorAll('button, a')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.height < 44 || r.width < 44) && !e.closest('.rail .n2'); }).map(e => (e.textContent.trim() || e.getAttribute('aria-label')).slice(0, 30) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height)) }));
    console.log(nom, 'scrollWidth', m.sw, '/', m.iw, m.petits.length ? 'cibles<44: ' + m.petits.join(' | ') : '');
    if (plein) await pg.addStyleTag({ content: 'body{position:relative}.onglets{position:absolute}.pied{position:static}' });
    await pg.screenshot({ path: path.join(__dirname, 'shots', nom + '.png'), fullPage: plein });
    await ctx.close();
  }
  await b.close();
})();
