// Mesure du rognage de l'heure de fin dans la feuille Entraînement sur iPhone (360 et 390 px).
const { chromium } = require('playwright'); const path = require('path');
const base = 'file://' + path.resolve(__dirname, '../../05-prototype/directions/5/index.html');
(async () => {
  const b = await chromium.launch();
  for (const w of [360, 390, 430]) {
    const c = await b.newContext({ viewport: { width: w, height: 800 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true }); const p = await c.newPage();
    await p.goto(base + '?theme=sombre'); await p.addStyleTag({ content: ':root{--font:"Liberation Sans",Arial,sans-serif}' }); await p.waitForTimeout(300);
    await p.evaluate(() => window.__nc.openDetail('ppo')); await p.waitForTimeout(700);
    const r = await p.evaluate(() => { const s = document.querySelector('.sheet').getBoundingClientRect(); const h = document.querySelector('.sheet .hero').getBoundingClientRect(); const f = document.querySelector('.sheet .h-nums b.big').getBoundingClientRect(); return { sheetRight: Math.round(s.right), heroRight: Math.round(h.right), finLeft: Math.round(f.left), finRight: Math.round(f.right), finW: Math.round(f.width) }; });
    console.log(w + ' px', JSON.stringify(r), r.finRight > r.heroRight ? 'HEURE DE FIN DÉBORDE DE ' + (r.finRight - r.heroRight) + ' px' : 'ok');
    if (w === 360) await p.screenshot({ path: path.join(__dirname, 'm-17-entrainement-360.png') });
    await c.close();
  }
  await b.close();
})();
