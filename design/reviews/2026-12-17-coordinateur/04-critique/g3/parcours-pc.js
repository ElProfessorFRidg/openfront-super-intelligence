// Parcours PC 1280 × 800 : souris (clics comptés), puis clavier seul (touches comptées).
const { chromium, open, MEASURE, logger, OUT, path } = require('./lib');
const log = logger('parcours-pc.log');
const errs = [];
(async () => {
  const b = await chromium.launch();
  let p, n;
  const C = async (sel, label) => { await p.locator(sel).first().click(); n++; await p.waitForTimeout(450); log(`   clic ${n}: ${label || sel}`); };
  const shot = (f) => p.screenshot({ path: path.join(OUT, f) });
  const st = () => p.evaluate(() => ({ verdict: (document.querySelector('.verdict') || {}).textContent, toast: document.getElementById('toast-m').textContent, layer: NC.S.layer && NC.S.layer.k, sel: NC.S.sel, view: NC.S.view, det: (document.querySelector('.det .d-title') || {}).textContent }));
  const start = async (o = {}) => { if (p) await p.context().close(); p = await open(b, { w: 1280, h: 800, mobile: false, errs, ...o }); n = 0; };

  log('== T1');
  await start({ qs: 'theme=sombre' });
  log(await p.evaluate(() => ({ verdict: document.querySelector('.verdict').textContent, bas: Math.round(document.querySelector('.verdict').getBoundingClientRect().bottom), premierBouton: Math.round(document.querySelector('.todo .pill.ac').getBoundingClientRect().bottom), colonnes: [...document.querySelectorAll('.desk > *')].map((e) => Math.round(e.getBoundingClientRect().width)), detail: document.querySelector('.det .d-title').textContent })));
  log('   mesures :', await p.evaluate(MEASURE));
  await shot('d-t1-accueil-sombre.png');
  log('== T2 cause + relancer');
  await C('#todo-eval .c-title', 'titre de l\'échec'); log('   ', await st());
  await shot('d-t2-echec.png');
  await C('.det .d-foot [data-a="retry"]', 'Relancer (volet)'); log('   ', await st(), 'volet :', await p.evaluate(() => document.querySelector('.det .fail-w').textContent));
  await start({ qs: 'theme=sombre' }); await C('#todo-eval [data-a="retry"]', 'Relancer dans la carte'); log('   ', await st());
  log('== T2 relancer ailleurs');
  await start({ qs: 'theme=sombre' });
  await C('#todo-eval [data-a="more"]', 'Autres actions'); await C('#layer [data-k="ailleurs"]', 'Relancer ailleurs'); await C('#layer [data-a="retry-where"]', 'Relancer sur la première disponible'); log('   ', await st());
  log('== T3 entraînement');
  await start({ qs: 'theme=sombre' });
  await C('.drun', 'ligne En cours'); log('   ', await st(), await p.evaluate(() => { const e = document.querySelector('.det .h-end'), h = document.querySelector('.det .hero'); return { fin: e.textContent, finR: Math.round(e.getBoundingClientRect().right), heroR: Math.round(h.getBoundingClientRect().right), courbeBas: Math.round(document.querySelector('.det .curve').getBoundingClientRect().bottom) }; }));
  await shot('d-t3-entrainement.png');
  log('== T3 résultat éval');
  await start({ qs: 'theme=sombre' }); await C('.rail [data-v="resultats"]', 'Résultats'); log('   ', await st()); await C('.card.ev[data-id="r:eleve"]', 'Éval élève it4'); log('   ', await st());
  await shot('d-t3-resultats.png');
  log('== T4 pause machine libre puis occupée');
  await start({ qs: 'theme=sombre' }); await C('.sw[data-id="cloud"]', 'interrupteur cloud'); log('   ', await st());
  n = 0; await C('.sw[data-id="msi"]', 'interrupteur MSI'); await C('#layer [data-a="do-pause-msi"]', 'confirmer'); log('   ', await st());
  log('== T5 ajouter un ordinateur');
  await start({ qs: 'theme=sombre' }); await C('.rail [data-v="machines"]', 'Machines'); await C('.card.add', 'Ajouter'); await C('#layer [data-a="add-next"]', 'Créer le code'); log('   ', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));
  await shot('d-t5-code.png');
  log('== T6 approuver');
  await start({ qs: 'theme=sombre' }); await C('.slide-k', 'pouce (clic)'); await C('#layer [data-a="do-approve"]', 'Approuver'); log('   ', await st());
  log('== Révoquer');
  n = 0; await C('.rail [data-v="versions"]', 'Versions'); await C('[data-k="revoke-v"][data-id="ea67dc90"]', 'Révoquer'); await C('#layer [data-a="do-revoke-v"]', 'confirmer'); log('   ', await st());
  log('== Raccourcis');
  await start({ qs: 'theme=sombre' });
  await p.keyboard.press('g'); await p.keyboard.press('m'); await p.waitForTimeout(300); log('   g puis m → vue', (await st()).view);
  await p.keyboard.press('Control+k'); await p.waitForTimeout(300); log('   Ctrl K → couche', (await st()).layer);
  await p.keyboard.press('/'); await p.waitForTimeout(400); log('   / → couche', (await st()).layer, 'focus', await p.evaluate(() => document.activeElement.id));
  await p.keyboard.type('approuver'); await p.keyboard.press('Enter'); await p.waitForTimeout(500); log('   « approuver » + Entrée → couche', (await st()).layer);
  await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  await p.keyboard.press('?'); await p.waitForTimeout(300); log('   ? → couche', (await st()).layer);

  // ---------- Clavier seul ----------
  log('== Clavier seul : ordre de tabulation depuis le chargement');
  await start({ qs: 'theme=sombre' });
  const stops = [];
  for (let i = 0; i < 45; i++) {
    await p.keyboard.press('Tab');
    stops.push(await p.evaluate(() => { const e = document.activeElement; const cs = getComputedStyle(e); const vis = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0 || cs.boxShadow !== 'none'; return `${(e.getAttribute('aria-label') || e.innerText || e.tagName).trim().replace(/\s+/g, ' ').slice(0, 30)}${vis ? '' : ' [SANS CONTOUR]'}`; }));
  }
  log('   ', stops.map((s, i) => `${i + 1}:${s}`).join(' · '));
  log('== Clavier : relancer l\'échec');
  await start({ qs: 'theme=sombre' }); let k = 0;
  for (; k < 40; k++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => document.activeElement.matches('#todo-eval [data-a="retry"]'))) break; }
  await shot('d-clavier-focus-relancer.png');
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  log('   Tab ×', k + 1, '+ Entrée →', await st(), 'focus après :', await p.evaluate(() => document.activeElement.tagName + ' ' + (document.activeElement.innerText || document.activeElement.getAttribute('aria-label') || '').slice(0, 30)));
  log('== Clavier : approuver via la glissière');
  for (k = 0; k < 40; k++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => document.activeElement.classList.contains('slide-k'))) break; }
  await p.keyboard.press('Enter'); await p.waitForTimeout(500);
  log('   Tab ×', k + 1, '+ Entrée → couche', (await st()).layer, 'focus', await p.evaluate(() => document.activeElement.innerText || document.activeElement.className));
  const trap = []; for (let i = 0; i < 6; i++) { await p.keyboard.press('Tab'); trap.push(await p.evaluate(() => (document.activeElement.innerText || document.activeElement.getAttribute('aria-label') || document.activeElement.tagName).trim().slice(0, 25) + (document.activeElement.closest('#layer') ? '' : ' [HORS FEUILLE]'))); }
  log('   Tab dans la feuille :', trap.join(' · '));
  await shot('d-clavier-confirmation.png');
  await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  log('   Échap → couche', (await st()).layer, 'focus rendu à', await p.evaluate(() => document.activeElement.className || document.activeElement.tagName));
  log('== Clavier : ouvrir la ligne En cours puis onglet Journal');
  await start({ qs: 'theme=sombre' });
  for (k = 0; k < 40; k++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => document.activeElement.classList.contains('drun'))) break; }
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  log('   Tab ×', k + 1, '+ Entrée → détail', (await st()).det, 'focus', await p.evaluate(() => document.activeElement.innerText.slice(0, 30)));
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(300);
  log('   Flèche droite sur les onglets →', await p.evaluate(() => (document.querySelector('.det .seg [aria-selected="true"]') || {}).textContent));
  log('== Clavier : se déconnecter / reconnexion');
  await start({ qs: 'theme=sombre' });
  for (k = 0; k < 40; k++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => document.activeElement.getAttribute('aria-label') === 'Se déconnecter')) break; }
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  for (let i = 0; i < 3; i++) { if (await p.evaluate(() => document.activeElement.dataset.a === 'do-logout')) break; await p.keyboard.press('Tab'); }
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  log('   Tab ×', k + 1, '→ connexion ? hash', await p.evaluate(() => location.hash), 'focus', await p.evaluate(() => document.activeElement.tagName));
  await p.keyboard.press('Tab'); await p.keyboard.type('lecture'); await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  log('   reconnecté :', await p.evaluate(() => ({ mode: NC.S.mode, focus: document.activeElement.tagName + ' ' + document.activeElement.textContent.slice(0, 20), corps: document.body.className })));
  await shot('d-lecture-seule.png');
  log('   mesures lecture seule PC :', await p.evaluate(MEASURE));

  log('== Erreurs console :', errs.length ? errs : 'aucune');
  await b.close();
})().catch((e) => { log('ERREUR SCRIPT', e.stack); process.exit(1); });
