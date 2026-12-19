// Balayage du texte AFFICHÉ (toutes les pages, 1280 px) : node sweep-live.js <url> ; compte par motif
const { chromium } = require('playwright');
const URL0 = process.argv[2] || 'http://127.0.0.1:8791';
const W = /\b(tache|taches|telemetrie|perimee|echec|definitif|reference|appariees?|mesurees?|parallele|repare|verifie|respectee|deterministe|debit|supplementaires|declaree?|entree|genere|cree|selectionnee?|donnees|prive|configure|rapportee?|comptees|etape|resultat|precedent|systeme|deja|criteres?|privee|reserves?|negatif|independantes?|egalite|strategie|decision|decisions|evaluation|generalisation|controle|ecart|eleve|reussie?s?|echouee?s?|creee?s?|dernier(?:e|es)|modele|modeles|memoire|duree|periode|equilibre|evenements?|parametres?|metriques?|detail|details|ameliorer?|probleme|problemes|execution|reseau|numero|integrite|bientot|apres|premiere|deroule|selectionner|resume|resumes|termine|terminee|annule|annulee|reinitialise|desactive|activee?|desactivee)\b/gi;
const routes = ['accueil', 'entrainements', 'taches', 'experiences', 'comparateur?t=evals', 'comparateur?t=paired', 'comparateur?t=league', 'comparateur?t=curves', 'comparateur?t=notes', 'comparateur?t=pareto', 'comparateur?t=games', 'arene', 'modeles', 'donnees', 'machines', 'journaux', 'versions', 'pilotage', 'diagnostics', 'admin', 'admin?s=storage', 'plus', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie'];
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await p.addInitScript(() => localStorage.setItem('ofsi-theme', '"dark"'));
  await p.goto(URL0); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
  const tot = { accents: 0, nd: 0, s: 0, dash: 0, canari: 0, ids: 0 }, det = {};
  for (const r of routes) { await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1300);
    const t = await p.evaluate(() => document.getElementById('view').innerText + '\n' + document.getElementById('nav').innerText);
    const m = { accents: t.match(W) || [], nd: t.match(/\bn\/d\b/g) || [], s: t.match(/[a-zéèêàâîôûœç]\(s\)/g) || [], dash: t.match(/—/g) || [], canari: t.match(/canari/gi) || [], ids: t.match(/\b(t|w|exp)_[0-9a-f]{5,}\b/g) || [] };
    for (const k in m) { tot[k] += m[k].length; if (m[k].length) (det[k] = det[k] || []).push(r + ':' + [...new Set(m[k])].slice(0, 5).join('/')) } }
  console.log(JSON.stringify(tot)); for (const k in det) console.log(' ', k, det[k].join(' | ')); await b.close() })();
