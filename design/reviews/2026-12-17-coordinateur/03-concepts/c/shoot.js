// Captures Playwright du concept C + contrôles (débordement horizontal, cibles tactiles).
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const dir = __dirname;
fs.mkdirSync(path.join(dir, 'shots'), { recursive: true });
const M = ['E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7', 'E6b'];
const D = ['E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E6b'];
(async () => {
  const b = await chromium.launch();
  const report = [];
  for (const [pref, list, vp, dsf] of [['m', M, { width: 390, height: 844 }, 2], ['d', D, { width: 1280, height: 800 }, 1]]) {
    const ctx = await b.newContext({ viewport: vp, deviceScaleFactor: dsf, hasTouch: pref === 'm' });
    const page = await ctx.newPage();
    const errs = [];
    page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
    for (const n of list) {
      await page.goto('file://' + path.join(dir, n + '.html'));
      await page.addStyleTag({ content: '.dock{position:static !important}' }); // capture pleine page : la barre du bas se place en fin de page
      await page.screenshot({ path: path.join(dir, 'shots', `${pref}-${n}.png`), fullPage: true });
      const r = await page.evaluate(() => {
        const small = [];
        document.querySelectorAll('button,a,summary').forEach((e) => {
          const r = e.getBoundingClientRect();
          if (r.width === 0 || r.height === 0) return;
          if (getComputedStyle(e).display === 'none') return;
          if (r.height < 43.5 || r.width < 43.5) small.push((e.textContent || '').trim().slice(0, 24) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
        });
        const first = document.querySelector('.row, .verdict');
        const verdictBottom = document.querySelector('.verdict') ? document.querySelector('.verdict').getBoundingClientRect().bottom : null;
        return { sw: document.documentElement.scrollWidth, iw: innerWidth, h: document.documentElement.scrollHeight, small, verdictBottom };
      });
      report.push({ pref, n, ...r, errs: errs.slice() });
    }
    await ctx.close();
  }
  await b.close();
  for (const r of report) console.log(r.pref, r.n, 'sw', r.sw, 'iw', r.iw, 'h', r.h, 'vb', r.verdictBottom && Math.round(r.verdictBottom), r.sw > r.iw ? 'DEBORDE' : '', r.pref === 'm' && r.small.length ? 'PETITES: ' + r.small.join(' | ') : '', r.errs.length ? 'ERR ' + r.errs : '');
})();
