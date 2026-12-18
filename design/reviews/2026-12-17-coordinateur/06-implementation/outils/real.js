// Captures de contrôle de l'app réelle : node real.js <dossier> <pages,> [theme]
const { chromium } = require('playwright'); const fs = require('fs');
const OUT = process.argv[2], PAGES = process.argv[3].split(','), THEME = process.argv[4] || 'dark';
(async () => { fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(); const errs = [];
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm' }); const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(tag + ' ' + e.message)); p.on('console', m => m.type() === 'error' && errs.push(tag + ' ' + m.text().slice(0, 160)));
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, THEME);
    await p.goto('http://127.0.0.1:8791'); await p.waitForSelector('#tok'); await p.screenshot({ path: `${OUT}/${tag}-${THEME}-login.png` });
    await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
    for (const pg of PAGES) { await p.evaluate(x => { location.hash = '#/' + x }, pg); await p.waitForTimeout(1300);
      const m = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth })); if (m.sw > m.iw + 1) errs.push(`${tag} ${pg} déborde ${m.sw}`);
      await p.screenshot({ path: `${OUT}/${tag}-${THEME}-${pg}.png` }); }
    await ctx.close(); }
  console.log(errs.length ? errs : 'aucune erreur'); await b.close(); })();
