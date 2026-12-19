// Mesures du lot 0 : débordement horizontal à 360/390/430 sur toutes les pages, cibles tactiles >= 44 px (coque, feuilles). node verify.js [url]
const { chromium } = require('playwright'); const U = process.argv[2] || 'http://127.0.0.1:8791', TOK = 'admin-token-0123456789abcdef'; const sleep = ms => new Promise(r => setTimeout(r, ms));
const ROUTES = ['accueil', 'entrainements', 'taches', 'experiences', 'comparateur?t=evals', 'comparateur?t=paired', 'arene', 'modeles', 'donnees', 'machines', 'journaux', 'versions', 'pilotage', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'diagnostics', 'admin', 'plus', 'atelier', 'preferences'];
(async () => {
  const b = await chromium.launch(); const out = { overflow: [], small: [], errors: [] };
  for (const w of [360, 390, 430]) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: 844 }, isMobile: true, hasTouch: true, colorScheme: theme }); const p = await ctx.newPage();
    p.on('pageerror', e => out.errors.push(`${w}/${theme} ${e.message}`)); p.on('console', m => { if (m.type() === 'error') out.errors.push(`${w}/${theme} ${m.text().slice(0, 150)}`) });
    await p.addInitScript(([t, th]) => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', th) }, [TOK, theme]);
    await p.goto(U); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
    for (const r of ROUTES) {
      await p.evaluate(x => location.hash = '#/' + x, r); await sleep(1100);
      const m = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]); if (m[0] > m[1]) out.overflow.push(`${w}/${theme} ${r}: ${m[0]} > ${m[1]}`);
      if (theme === 'dark' && w === 390 && ['accueil', 'taches', 'plus'].includes(r)) {
        const s = await p.evaluate(() => [...document.querySelectorAll('#tabbar a,#tabbar button,#pal,#acct,#fresh,#subnav a,#subnav button,#back')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [e.id || e.className || e.tagName, e.textContent.trim().slice(0, 14), Math.round(r.width), Math.round(r.height)] }).filter(x => x[2] < 44 || x[3] < 44));
        s.forEach(x => out.small.push(`${r} ${x.join(' | ')}`));
      }
    }
    if (theme === 'dark' && w === 390) {
      await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(900); await p.click('tr.rw >> nth=0'); await p.waitForSelector('.drawer'); await sleep(500);
      let s = await p.evaluate(() => [...document.querySelectorAll('.drawer button,.drawer .tabs button')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim().slice(0, 14) || e.getAttribute('aria-label'), Math.round(r.width), Math.round(r.height)] }).filter(x => x[1] < 44 || x[2] < 44)); s.forEach(x => out.small.push('tiroir ' + x.join(' | ')));
      await p.keyboard.press('Escape'); await sleep(300); await p.click('#fab'); await sleep(500);
      s = await p.evaluate(() => [...document.querySelectorAll('.dlg button')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim().slice(0, 14) || e.getAttribute('aria-label'), Math.round(r.width), Math.round(r.height)] }).filter(x => x[1] < 44 || x[2] < 44)); s.forEach(x => out.small.push('feuille Créer ' + x.join(' | ')));
    }
    await ctx.close();
  }
  console.log(JSON.stringify(out, null, 1)); await b.close();
})();
