const { chromium } = require('playwright');
const routes = ['accueil', 'entrainements', 'taches', 'experiences', 'comparateur?t=evals', 'comparateur?t=paired', 'comparateur?t=league', 'comparateur?t=curves', 'comparateur?t=notes', 'comparateur?t=pareto', 'comparateur?t=games', 'arene', 'modeles', 'donnees', 'machines', 'journaux', 'versions', 'pilotage', 'diagnostics', 'admin', 'admin?s=storage', 'plus', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie'];
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
  for (const r of routes) { await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1200);
    const L = await p.evaluate(() => [...document.querySelectorAll('#view p, #view .sub, #view .k, #view small, #view .hint, #view li, #view .empty div')].map(e => e.innerText.trim()).filter(t => t.length > 70 && /[ ]/.test(t)));
    for (const l of [...new Set(L)]) console.log(r.padEnd(20), l.replace(/\n/g, ' ').slice(0, 170)) }
  await b.close() })();
