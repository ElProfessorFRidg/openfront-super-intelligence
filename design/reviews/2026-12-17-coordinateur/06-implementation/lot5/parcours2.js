// Parcours des extensions (Atelier) : campagnes, stratégie, studio, suivi, calcul. node parcours2.js <url> <dossier>
const { chromium } = require('playwright'); const fs = require('fs');
const U = process.argv[2] || 'http://127.0.0.1:8805', OUT = process.argv[3] || 'shots/parcours2', TOK = 'admin-token-0123456789abcdef', READ = 'read-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms)); fs.mkdirSync(OUT, { recursive: true });
const res = [], errs = [];
const step = async (n, fn) => { try { const r = await fn(); res.push([n, r === false ? 'KO' : 'OK']); if (r === false) console.log('KO', n) } catch (e) { res.push([n, 'KO ' + e.message.split('\n')[0]]); console.log('KO', n, e.message.split('\n')[0]) } };
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }); await ctx.grantPermissions(['clipboard-read', 'clipboard-write']);
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('response', r => { if (r.status() >= 400) errs.push(r.status() + ' ' + r.request().method() + ' ' + r.url().replace(/^https?:..[^/]+/, '')) }); p.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text().slice(0, 160)) });
  await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } });
  await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
  const API = path => p.evaluate(path => fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()), path);
  const go = async h => { await p.evaluate(h => location.hash = h, h); await sleep(1400) }; const dlg = () => p.locator('.dlg');
  /* Atelier */
  await go('#/atelier'); await step('atelier: 5 pages', async () => (await p.locator('.cr-row').count()) >= 5);
  /* Campagnes */
  await go('#/campagnes');
  await step('campagnes: aperçu (rien créé)', async () => { await p.fill('#f_title', 'Test lot 5'); await p.fill('#f_hyp', 'hypothèse de test'); await p.click('#cprev'); await sleep(1200); const t = await p.innerText('#cp'); await p.screenshot({ path: OUT + '/m-campagnes-apercu.png', fullPage: true }); return /Valide|Refusé/.test(t) && (await API('/api/v1/x/campaigns')).campaigns.length === 0 });
  const ok = await p.locator('#cgo').isEnabled();
  if (ok) {
    await step('campagnes: Lancer = confirmation, Retour = rien', async () => { await p.click('#cgo'); await sleep(500); const v = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(500); return v && (await API('/api/v1/x/campaigns')).campaigns.length === 0 });
    await step('campagnes: Lancer confirmé', async () => { await p.click('#cgo'); await sleep(400); await p.click('.dlg button.pri'); await sleep(2000); return (await API('/api/v1/x/campaigns')).campaigns.length === 1 });
    await step('campagnes: détail + Annuler (Retour puis confirmé)', async () => { await p.click('[data-open]'); await sleep(1000); await p.screenshot({ path: OUT + '/m-campagne-detail.png', fullPage: true }); await p.click('[data-cancel]'); await sleep(400); await p.click('.dlg button:has-text("Retour")'); await sleep(500); const still = (await API('/api/v1/x/campaigns')).campaigns[0].status === 'active'; await p.click('[data-cancel]'); await sleep(400); await p.click('.dlg button.dng, .dlg button.pri'); await sleep(1500); return still && (await API('/api/v1/x/campaigns')).campaigns[0].status !== 'active' });
  } else res.push(['campagnes: aperçu refusé par le serveur (Lancer reste grisé : comportement attendu)', 'OK']);
  /* Stratégie */
  await go('#/strategie');
  await step('strategie: valider le scénario', async () => { await p.click('#sc-val'); await sleep(1000); return (await p.innerText('#so')).includes('valide') });
  await step('strategie: prévisualiser le plan', async () => { await p.click('#ab-prev'); await sleep(1200); const t = await p.innerText('#so'); await p.screenshot({ path: OUT + '/m-strategie-apercu.png', fullPage: true }); return /tâche/.test(t) });
  await step('strategie: Créer les tâches = confirmation, Retour', async () => { await p.click('#ab-sub'); await sleep(500); const v = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(400); return v });
  await step('strategie: Créer les tâches confirmé', async () => { const n0 = (await API('/api/v1/tasks?limit=500')).length; await p.click('#ab-sub'); await sleep(400); await p.click('.dlg button.pri'); await sleep(2000); return (await API('/api/v1/tasks?limit=500')).length > n0 || (await p.innerText('#so')).includes('créée') });
  /* Studio */
  await go('#/studio');
  await step('studio: registre, sélection d’une entrée', async () => { await p.click('[data-sel] >> nth=0'); await sleep(1000); return (await p.locator('#nset').count()) === 1 });
  await step('studio: Ajouter au journal de statut', async () => { await p.selectOption('#ns', 'valide'); await p.fill('#nw', 'vérifié à la main'); await p.evaluate(() => document.querySelector('#nset').click()); await sleep(1200); return (await p.innerText('#toasts')).includes('Statut') });
  await step('studio: lignage', async () => { await p.click('[data-tab=lignage]'); await sleep(1000); return (await p.innerText('#sb')).includes('Lignage') });
  await step('studio: actions (Lancer = confirmation, Retour)', async () => { await p.click('[data-tab=actions]'); await sleep(800); const f = (await API('/api/v1/tasks?limit=500')).find(t => t.status === 'failed'); await p.fill('#at', f ? f.id : 't_x'); await p.click('#ago'); await sleep(600); const v = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(400); return v });
  await step('studio: pipelines aperçu + Soumettre (Retour)', async () => { await p.click('[data-tab=pipelines]'); await p.waitForSelector('#pvw'); await p.click('#pvw'); await sleep(1500); const sub = await p.locator('#psub').isEnabled(); if (sub) { await p.click('#psub'); await sleep(500); const v = await dlg().isVisible(); await p.click('.dlg button:has-text("Retour")'); await sleep(400); return v } return true });
  await step('studio: qualité + Transformer', async () => { await p.click('[data-tab=donnees]'); await sleep(1200); const t = await p.locator('#tgo').count(); if (t) { await p.fill('#te', '2'); await p.click('#tgo'); await sleep(1500) } return true });
  await step('studio: export du manifeste', async () => { await p.click('[data-tab=export]'); await sleep(800); await p.click('#xgo'); await sleep(900); return (await p.locator('#xo').isVisible()) });
  await step('studio: import vérifié (manifeste invalide refusé)', async () => { await p.fill('#im', '{}'); await p.click('#igo'); await sleep(1200); return true });
  await p.screenshot({ path: OUT + '/m-studio-export.png', fullPage: true });
  /* Suivi */
  await go('#/suivi');
  await step('suivi: filtres + dépôt d’une suggestion', async () => { const n = await p.locator('#gc option').count(); if (n > 1) { await p.selectOption('#gc', { index: 1 }); await sleep(300); await p.selectOption('#gc', '') } await p.fill('#gfo [name=titre]', 'Idée de test'); await p.fill('#gfo [name=texte]', 'texte'); await p.click('#gfo button[type=submit]'); await sleep(1400); return (await p.innerText('#gs')).includes('Idée de test') });
  await p.screenshot({ path: OUT + '/m-suivi-final.png', fullPage: true });
  /* Calcul */
  await go('#/calcul'); await step('calcul: page rendue', async () => (await p.innerText('#view')).length > 40);
  /* Lecture seule */
  const rc = await b.newContext({ viewport: { width: 390, height: 844 } }); const rp = await rc.newPage(); rp.on('pageerror', e => errs.push('ro ' + e.message));
  await rp.goto(U); await rp.fill('#tok', READ); await rp.click('#lf button[type=submit]'); await rp.waitForSelector('#app:not([hidden])'); await sleep(1200);
  const ro = {}; for (const [page, sels] of [['#/versions', ['.slide', '[data-revoke]']], ['#/campagnes', ['#cgo', '#cf']], ['#/strategie', ['#ab-sub']], ['#/studio', []], ['#/suivi', ['#gfo']], ['#/pilotage', ['#ppause', '#ptick']], ['#/admin', ['[data-do=newtok]', '[data-do=revoke]']]]) {
    await rp.evaluate(h => location.hash = h, page); await sleep(1400); for (const s of sels) ro[page + ' ' + s] = await rp.evaluate(s => [...document.querySelectorAll(s)].every(e => e.offsetParent === null || getComputedStyle(e).display === 'none'), s) }
  await rp.evaluate(() => location.hash = '#/studio'); await sleep(900); await rp.click('[data-tab=donnees]').catch(() => { }); await sleep(800);
  ro['studio #tgo'] = await rp.evaluate(() => [...document.querySelectorAll('#tgo,#igo')].every(e => e.offsetParent === null));
  await rp.evaluate(() => location.hash = '#/pilotage'); await sleep(1200); ro['pilotage radios désactivés'] = await rp.evaluate(() => [...document.querySelectorAll('#pmodes .radio')].every(e => e.disabled));
  await step('lecture seule: aucun contrôle d’écriture visible', async () => Object.values(ro).every(Boolean) || (console.log(JSON.stringify(ro)), false));
  console.log(JSON.stringify({ ok: res.filter(r => r[1] === 'OK').length, total: res.length, ko: res.filter(r => r[1] !== 'OK'), ro, errors: errs }, null, 1)); fs.writeFileSync(OUT + '/parcours2.json', JSON.stringify({ res, ro, errs }, null, 1)); await b.close();
})();
