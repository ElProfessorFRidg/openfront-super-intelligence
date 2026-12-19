// node shot.js <largeur> <hauteur> <thème> <dossier> <étiquette> <hash> [action-js]
const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms));
const U = process.env.OFSI_URL || 'http://127.0.0.1:8802/', T = 'admin-token-0123456789abcdef';
(async () => {
  const [w, h, theme, dir, name, hash, act] = [+process.argv[2], +process.argv[3], process.argv[4], process.argv[5], process.argv[6], process.argv[7], process.argv[8]];
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: w < 700, hasTouch: w < 700, colorScheme: theme === 'light' ? 'light' : 'dark' });
  await ctx.addInitScript(([t, th]) => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', JSON.stringify(th)) }, [T, theme]);
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push('CONSOLE ' + m.text()) });
  await p.goto(U + hash); await p.waitForSelector('#app:not([hidden])'); await sleep(1600);
  if (act) { await p.evaluate(act); await sleep(1000) }
  const m = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));
  await p.screenshot({ path: `${dir}/${name}-${w}-${theme}.png`, fullPage: !act });
  console.log(name, w, theme, JSON.stringify(m), JSON.stringify(errs)); await b.close();
})();
