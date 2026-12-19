// Captures du lot 4 : node shoot.js <dossier> [filtre]  (serveur http://127.0.0.1:8804)
const { chromium } = require('playwright'); const fs = require('fs');
const OUT = process.argv[2], ONLY = process.argv[3] || '';
const U = 'http://127.0.0.1:8804', TOK = 'admin-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const VIEWS = [['evals', '#/comparateur?t=evals'], ['duels', '#/comparateur?t=paired'], ['classement', '#/comparateur?t=league'], ['courbes', '#/comparateur?t=curves'], ['carnet', '#/comparateur?t=notes'], ['qualite', '#/comparateur?t=pareto'], ['partieseval', '#/comparateur?t=games'], ['parties', '#/arene'], ['modeles', '#/modeles'], ['donnees', '#/donnees']];
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(); const errors = [], overflow = [];
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm', colorScheme: theme });
    const p = await ctx.newPage(); p.on('pageerror', e => errors.push(`${tag}/${theme} ${e.message}`)); p.on('console', m => { if (m.type() === 'error') errors.push(`${tag}/${theme} console: ${m.text().slice(0, 200)}`) });
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, theme);
    await p.goto(U); await p.waitForSelector('#tok'); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1000);
    for (const [name, hash] of VIEWS) {
      if (ONLY && !name.includes(ONLY)) continue;
      await p.evaluate(x => { location.hash = x }, hash); await sleep(1600);
      const m = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth })); if (m.sw > m.iw + 1) overflow.push(`${tag}/${theme} ${name}: ${m.sw}>${m.iw}`);
      await p.screenshot({ path: `${OUT}/${tag}-${theme}-${name}.png`, fullPage: true });
    }
    await ctx.close();
  }
  console.log(JSON.stringify({ errors, overflow }, null, 1)); await b.close();
})();
