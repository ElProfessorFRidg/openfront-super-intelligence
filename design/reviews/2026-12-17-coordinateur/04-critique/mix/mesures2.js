// Mesures complémentaires : libellé du dock « Machines » (actif ou non), recouvrement du 3e élément par le dock, police réelle.
const { chromium } = require('playwright'); const path = require('path');
const base = 'file://' + path.resolve(__dirname, '../../05-prototype/directions/5/index.html');
(async () => {
  const b = await chromium.launch();
  for (const t of ['sombre', 'clair']) {
    const c = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }); const p = await c.newPage();
    await p.goto(base + '?theme=' + t); await p.addStyleTag({ content: ':root{--font:"Liberation Sans",Arial,sans-serif}' }); await p.waitForTimeout(300);
    const r = await p.evaluate(() => {
      const tabs = [...document.querySelectorAll('.tab')].map((x) => x.querySelector('.tab-l').textContent + ' color=' + getComputedStyle(x).color + ' opacity=' + getComputedStyle(x).opacity);
      const d = document.querySelector('.dock').getBoundingClientRect(); const s = document.querySelector('.slide').getBoundingClientRect(); const v3 = document.querySelector('#todo-version .c-title').getBoundingClientRect();
      return { tabs, dockTop: Math.round(d.top), slide: [Math.round(s.top), Math.round(s.bottom)], titreVersion: [Math.round(v3.top), Math.round(v3.bottom)], bg: getComputedStyle(document.querySelector('.dock')).backgroundColor };
    });
    console.log(t, JSON.stringify(r));
    await p.tap('.tab[data-t="machines"]'); await p.waitForTimeout(400);
    const m = await p.evaluate(() => { const x = document.querySelector('.tab.is-on'); const l = x.querySelector('.tab-l'); const bx = x.getBoundingClientRect(), bl = l.getBoundingClientRect(); return 'Machines actif : pilule ' + Math.round(bx.left) + '–' + Math.round(bx.right) + ', texte ' + Math.round(bl.left) + '–' + Math.round(bl.right); });
    console.log(t, m);
    await p.screenshot({ path: path.join(__dirname, `m-16-dock-machines-${t}.png`), clip: { x: 0, y: 740, width: 390, height: 104 } });
    await c.close();
  }
  await b.close();
})();
