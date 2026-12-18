// Captures de l'interface (baseline et QA) : node capture.js <url> <dossier> [pages séparées par des virgules]
const { chromium } = require('playwright'); const fs = require('fs');
const U = process.argv[2] || 'http://127.0.0.1:8791', OUT = process.argv[3] || '00-baseline/shots', ONLY = (process.argv[4] || '').split(',').filter(Boolean);
const TOK = process.env.OFSI_TOKEN || 'admin-token-0123456789abcdef';
const PAGES = ['plus', 'atelier', 'preferences', 'accueil', 'entrainements', 'taches', 'experiences', 'comparateur', 'arene', 'modeles', 'donnees', 'machines', 'journaux', 'versions', 'pilotage', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'diagnostics', 'admin'];
const VPS = [[390, 844, 'm'], [768, 1024, 't'], [1280, 800, 'd']];
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(); const report = { errors: [], overflow: [], pages: {} };
  for (const [w, h, tag] of VPS) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: tag === 'm', hasTouch: tag === 'm', colorScheme: theme });
    const p = await ctx.newPage(); p.on('pageerror', e => report.errors.push(`${tag}/${theme} ${e.message}`));
    p.on('console', m => { if (m.type() === 'error') report.errors.push(`${tag}/${theme} console: ${m.text().slice(0, 200)}`) });
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, theme);
    await p.goto(U); await p.waitForSelector('#tok');
    if (theme === 'dark' && !ONLY.length) await p.screenshot({ path: `${OUT}/${tag}-${theme}-00-login.png` });
    await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
    let i = 0;
    for (const pg of PAGES) {
      i++; if (ONLY.length && !ONLY.includes(pg)) continue;
      await p.evaluate(x => { location.hash = '#/' + x }, pg); await sleep(1500);
      const m = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth, sh: document.documentElement.scrollHeight, ih: innerHeight, title: document.getElementById('ttl')?.textContent, btn: document.querySelectorAll('#view button, #view a.btn').length, txt: document.getElementById('view')?.innerText.length }));
      if (m.sw > m.iw + 1) report.overflow.push(`${tag}/${theme} ${pg}: ${m.sw} > ${m.iw}`);
      report.pages[`${tag}-${theme}-${pg}`] = m;
      const n = String(i).padStart(2, '0');
      await p.screenshot({ path: `${OUT}/${tag}-${theme}-${n}-${pg}.png`, fullPage: true });
      if (theme === 'dark') await p.screenshot({ path: `${OUT}/${tag}-${theme}-${n}-${pg}-fold.png` });
    }
    await ctx.close();
  }
  fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(report, null, 1)); console.log(JSON.stringify({ errors: report.errors.length, overflow: report.overflow }, null, 1)); await b.close();
})();
