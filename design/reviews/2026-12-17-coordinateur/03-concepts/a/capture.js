// Captures du concept A. Usage : node build.js && node capture.js
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const DIR = __dirname;
const SHOTS = path.join(DIR, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  const files = fs.readdirSync(DIR).filter(f => /^[md]-E\d+b?\.html$/.test(f)).sort();
  const report = [];
  for (const f of files) {
    const mobile = f.startsWith('m-');
    const ctx = await browser.newContext(mobile
      ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
      : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const errs = [];
    page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await page.goto('file://' + path.join(DIR, f));
    const m = await page.evaluate((mobile) => {
      const sw = document.documentElement.scrollWidth, iw = innerWidth;
      const small = [];
      if (mobile) {
        document.querySelectorAll('button, .tabs a, .lnk, .menu a, .mach .info, .res, .line, .add, .radio, .danger-zone a, .item .hd').forEach(el => {
          const r = el.getBoundingClientRect();
          if (r.width && r.height < 43.5) small.push(`${el.tagName}.${el.className} "${el.textContent.trim().slice(0, 30)}" ${Math.round(r.width)}×${Math.round(r.height)}`);
        });
      }
      return { sw, iw, h: document.documentElement.scrollHeight, small };
    }, mobile);
    const out = path.join(SHOTS, f.replace('.html', '.png'));
    // barre d'onglets collante : on agrandit la fenêtre à la hauteur de la page pour qu'elle reste en bas
    if (m.h > (mobile ? 844 : 800)) await page.setViewportSize({ width: mobile ? 390 : 1280, height: m.h });
    await page.screenshot({ path: out, fullPage: true });
    report.push(`${f}: scrollWidth ${m.sw} / innerWidth ${m.iw} · hauteur ${m.h}${m.small.length ? ' · cibles < 44 px : ' + m.small.join(' | ') : ''}${errs.length ? ' · erreurs : ' + errs.join(' ') : ''}`);
    await ctx.close();
  }
  await browser.close();
  console.log(report.join('\n'));
})();
