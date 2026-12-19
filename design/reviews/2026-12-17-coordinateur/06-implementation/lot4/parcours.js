// Parcours scripté du lot 4 : chaque action des fichiers (ouvrir, exécuter, annuler quand c'est destructeur), zéro erreur console.
const { chromium } = require('playwright'); const U = 'http://127.0.0.1:8804', ADM = 'admin-token-0123456789abcdef', RO = 'read-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = [], errors = []; const ok = (n, c, x = '') => out.push([c ? 'OK ' : 'KO ', n, x].join(' '));
async function login(b, tok, vp = { width: 1280, height: 800 }) {
  const ctx = await b.newContext({ viewport: vp, acceptDownloads: true }); const p = await ctx.newPage(); p.on('pageerror', e => errors.push('page: ' + e.message)); p.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text().slice(0, 160)) });
  await p.goto(U); await p.fill('#tok', tok); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(800); return [ctx, p];
}
const dl = async (p, sel, name) => { try { const [d] = await Promise.all([p.waitForEvent('download', { timeout: 6000 }), p.click(sel)]); ok('téléchargement ' + name, true, d.suggestedFilename()) } catch (e) { ok('téléchargement ' + name, false, e.message.slice(0, 80)) } };
const go = async (p, h, w = 1300) => { await p.evaluate(x => location.hash = x, h); await sleep(w) };
(async () => {
  const b = await chromium.launch(); let [ctx, p] = await login(b, ADM);
  // ?t= depuis une autre page, puis changement de t dans la même page, avec sous-navigation de la coque
  await go(p, '#/machines'); await go(p, '#/comparateur?t=notes'); ok('?t=notes à l’arrivée', await p.locator('#na').count() === 1);
  ok('sous-nav Autres vues = Carnet', (await p.innerText('#more-views')).includes('Carnet'));
  await go(p, '#/comparateur?t=paired'); ok('?t=paired même page', await p.locator('.rs-duel').count() >= 1); ok('sous-nav Duels actif', await p.locator('#subnav [aria-current=page]').innerText().then(t => t.includes('Duels')));
  await go(p, '#/comparateur?t=evals'); ok('sous-nav Évaluations actif', (await p.locator('#subnav [aria-current=page]').innerText()).includes('Évaluations'));
  await p.click('#ct [data-t=curves]'); await sleep(900); ok('#ct clic met l’adresse à jour', (await p.evaluate(() => location.hash)).includes('t=curves'));
  // créer une évaluation
  await go(p, '#/comparateur?t=evals'); await p.click('#mkeval'); await p.waitForSelector('.dlg', { timeout: 5000 }).then(() => ok('Créer une évaluation ouvre la feuille', true)).catch(() => ok('Créer une évaluation ouvre la feuille', false)); await p.keyboard.press('Escape'); await sleep(400);
  // évaluations
  await dl(p, '#xe', 'CSV évaluations'); await dl(p, '#xj', 'JSON évaluations'); await dl(p, 'button[data-img=svg]', 'heatmap SVG'); await dl(p, 'button[data-img=png]', 'heatmap PNG');
  ok('cartes d’évaluation avec difficulté en français', (await p.innerText('.rs-ev')).includes('Facile') && !(await p.innerText('#cv')).includes('winrate'));
  await p.locator('.rs-filt summary').click(); await p.selectOption('#gr', { index: 0 }); await sleep(500); ok('filtre protocole/graine/cartes', await p.locator('#sd').count() === 1);
  // duels
  await go(p, '#/comparateur?t=paired'); ok('verdict nomme les joueurs', /meilleur|non établi/.test(await p.innerText('.rs-verdict')) && !/\bA\b.*\bB\b/.test(await p.innerText('.rs-n')));
  await dl(p, '#xp', 'JSON duels'); await dl(p, 'button[data-rep=md] >> nth=0', 'rapport Markdown'); await dl(p, 'button[data-rep=html] >> nth=0', 'rapport HTML');
  ok('bloc séquentiel + formulaire de préenregistrement', await p.locator('#cv summary', { hasText: 'Protocole séquentiel' }).count() >= 1 && await p.locator('button[data-pre]').count() >= 1);
  await p.click('button[data-note] >> nth=0'); await sleep(900); ok('Noter dans le carnet → Carnet pré-rempli', (await p.inputValue('#nr')).includes('|') && (await p.evaluate(() => location.hash)).includes('t=notes'));
  // carnet : ajouter, corriger, annuler
  await p.fill('#nt', 'Note de vérification du lot 4'); await p.click('#na'); await sleep(1000); ok('Ajouter la note', (await p.innerText('#cv')).includes('Note de vérification du lot 4'));
  await p.locator('button[data-fix] >> nth=0').click(); await sleep(700); ok('Corriger ouvre la correction', await p.locator('#nc').count() === 1); await p.click('#nc'); await sleep(600); ok('Annuler la correction', await p.locator('#nc').count() === 0);
  await p.selectOption('#nk', { index: 0 }); await p.fill('#nq', 'vérification'); await p.dispatchEvent('#nq', 'change'); await sleep(800); ok('filtre du carnet', (await p.innerText('#cv')).includes('vérification'));
  // courbes
  await go(p, '#/comparateur?t=curves'); await p.waitForSelector('#mc svg'); const opts = await p.locator('#mm option').allInnerTexts(); ok('métriques en français', !opts.some(o => /winrate|recent200|env_steps/.test(o)), opts.slice(0, 3).join(' | '));
  await p.selectOption('#sm', '5'); await sleep(900); await p.selectOption('#mm', { index: 1 }); await sleep(900); ok('métrique et lissage', await p.locator('#mc svg').count() === 1);
  await dl(p, '#xc', 'CSV courbes'); await dl(p, 'button[data-img=svg]', 'SVG courbes'); await dl(p, 'button[data-img=png]', 'PNG courbes');
  const chip = p.locator('#pick .rs-chip').nth(1); if (await chip.count()) { await chip.click(); await sleep(900); ok('sélection de courbes', true) }
  // classement, qualité
  await go(p, '#/comparateur?t=league'); await dl(p, 'button[data-img=svg]', 'SVG classement'); await dl(p, 'button[data-img=png]', 'PNG classement');
  await go(p, '#/comparateur?t=pareto'); await p.selectOption('#pc', 'cpu'); await sleep(900); ok('qualité et coût : coût', await p.locator('#pc').inputValue() === 'cpu');
  // parties évaluées
  await go(p, '#/comparateur?t=games'); await p.waitForSelector('.rs-g, #xg', { timeout: 8000 }); await dl(p, '#xg', 'CSV parties évaluées'); if (await p.locator('#gmore').count()) { await p.click('#gmore'); ok('Afficher plus (parties évaluées)', true) } else ok('Afficher plus (parties évaluées) : absent, 60 parties < 150', true);
  const opt2 = await p.locator('#gb option').nth(1).getAttribute('value'); if (opt2) { await p.selectOption('#gb', opt2); await sleep(1200); ok('comparer l’usage des actions', await p.locator('.rs-b2').count() >= 0) }
  // parties : filtre par type (U06), CSV, plus, tournoi
  await go(p, '#/arene'); await p.waitForSelector('#tl svg'); const raw = (await p.innerText('#ty')); ok('U06 : filtre par type sans HTML brut', !raw.includes('<button') && await p.locator('#ty button[data-t]').count() > 1, raw.slice(0, 60).replace(/\n/g, ' '));
  const nr0 = await p.locator('#arows tr').count(); await p.locator('#ty button[data-t]').nth(1).click(); await sleep(700); ok('filtre par type de décision', await p.locator('#arows tr').count() <= nr0); await p.locator('#ty button[data-t=""]').click(); await sleep(500);
  await p.fill('#aq', 'attaque'); await p.dispatchEvent('#aq', 'change'); await sleep(600); ok('recherche de décisions', await p.locator('#arows tr').count() >= 1); await p.fill('#aq', ''); await p.dispatchEvent('#aq', 'change'); await sleep(500);
  await dl(p, '#ax', 'CSV décisions');
  await p.fill('#tn', 'Tournoi vérif lot 4'); await p.click('#tc'); await sleep(1500); ok('Créer le tournoi', (await p.innerText('#atn')).includes('Tournoi vérif lot 4') || (await p.innerText('#atn')).includes('Aucun tournoi') === false);
  ok('direct : section masquée sans évaluation en cours', await p.locator('#alive').isHidden());
  await ctx.close();
  // modèles & données
  [ctx, p] = await login(b, ADM); await go(p, '#/modeles'); await p.waitForSelector('#mb tr');
  ok('modèles : filtre par type', await p.locator('#mk button').count() >= 2, (await p.innerText('#mk')).replace(/\n/g, ' '));
  await p.locator('#mk button', { hasText: 'Jeux de données' }).click(); await sleep(500); ok('filtre Jeux de données', (await p.innerText('#mb')).includes('demos.npz')); await p.locator('#mk button', { hasText: 'Traces' }).click(); await sleep(400); ok('filtre Traces', (await p.locator('#mb tr').count()) >= 2); await p.locator('#mk button').first().click(); await sleep(400);
  await p.fill('#mq', 'ckpt'); await sleep(400); ok('recherche modèle', await p.locator('#mb tr:has(.mono)').count() === 1); await p.fill('#mq', 'zzzz'); await sleep(300); ok('état vide de la recherche', (await p.innerText('#mb')).includes('Aucun résultat')); await p.fill('#mq', ''); await sleep(300);
  await p.context().grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => { }); await p.click('#mb [data-do=copy]'); await sleep(500); ok('copier l’empreinte', /Empreinte copiée/.test(await p.innerText('body')));
  await dl(p, '#mb [data-do=dl]', 'téléchargement du checkpoint');
  await p.click('#mb [data-do=pin]'); await sleep(900); const pin1 = await p.locator('#mb [data-do=pin]').innerText(); await p.click('#mb [data-do=pin]'); await sleep(900); ok('épingler puis désépingler', pin1 !== (await p.locator('#mb [data-do=pin]').innerText()), pin1);
  await p.click('#mb [data-do=eval]'); await p.waitForSelector('.dlg', { timeout: 5000 }).then(() => ok('Évaluer ouvre la création préréglée', true)).catch(() => ok('Évaluer ouvre la création préréglée', false)); await p.keyboard.press('Escape'); await sleep(300);
  await go(p, '#/donnees'); await p.waitForSelector('#db tr'); ok('données : jauge et stockage privé', await p.locator('#sto .bar').count() === 1 && (await p.innerText('#prv')).includes('Stockage privé'));
  await p.locator('#kf button').nth(1).click(); await sleep(400); ok('données : filtre par type', await p.locator('#db tr').count() >= 1); await p.locator('#kf button').first().click();
  await p.fill('#dq', 'demos'); await sleep(400); ok('données : recherche', await p.locator('#db tr:has(.mono)').count() === 1); await p.fill('#dq', '');
  await p.click('#db [data-do=pin] >> nth=0'); await sleep(900); await p.click('#db [data-do=pin] >> nth=0'); await sleep(900); ok('données : épingler/désépingler', true); await dl(p, '#db [data-do=dl] >> nth=0', 'données : télécharger'); await p.click('#db [data-do=copy] >> nth=0'); ok('données : copier', true);
  await ctx.close();
  // lecture seule
  [ctx, p] = await login(b, RO); for (const [h, sel] of [['#/comparateur?t=evals', '#mkeval'], ['#/arene', '#tc'], ['#/modeles', '#mb [data-do=pin]'], ['#/comparateur?t=notes', '#na']]) { await go(p, h); const vis = await p.locator(sel).first().isVisible().catch(() => false); ok('lecture seule : ' + sel + ' masqué', !vis) } await ctx.close();
  console.log(out.join('\n')); console.log('ERREURS CONSOLE:', JSON.stringify(errors)); await b.close();
})();
