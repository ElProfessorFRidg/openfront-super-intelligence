const { chromium } = require('playwright');
const W = /\b(tache|taches|telemetrie|perimee|echec|definitif|reference|appariees?|mesurees?|parallele|repare|verifie|respectee|deterministe|debit|supplementaires|declaree?|entree|genere|cree|selectionnee?|donnees|prive|configure|rapportee?|comptees|etape|resultat|precedent|systeme|deja|criteres?|privee|reserves?|negatif|independantes?|egalite|strategie|decision|decisions|evaluation|generalisation|controle|ecart|eleve|reseau)\b/gi;
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
  for (const r of ['comparateur?t=pareto', 'donnees', 'versions', 'pilotage', 'calcul', 'suivi', 'studio', 'strategie']) { await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1300);
    const t = await p.evaluate(() => document.getElementById('view').innerText); for (const l of t.split('\n')) if (W.test(l)) { W.lastIndex = 0; console.log(r.padEnd(22), l.slice(0, 140)) } W.lastIndex = 0 }
  await b.close() })();
