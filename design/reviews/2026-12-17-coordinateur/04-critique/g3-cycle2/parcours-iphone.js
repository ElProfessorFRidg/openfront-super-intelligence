// Parcours réels à 390 × 844 (isMobile, hasTouch). Chaque appui passe par tap() et est compté.
const { chromium, open, MEASURE, logger, OUT, path } = require('./lib');
const log = logger('parcours-iphone.log');
const errs = [];
(async () => {
  const b = await chromium.launch();
  let p, n;
  const T = async (sel, label) => { await p.locator(sel).first().tap(); n++; await p.waitForTimeout(480); log(`   tap ${n}: ${label || sel}`); };
  const shot = (f) => p.screenshot({ path: path.join(OUT, f) });
  const txt = (sel) => p.locator(sel).first().innerText().catch(() => '(absent)');
  const st = () => p.evaluate(() => ({ verdict: (document.querySelector('.verdict') || {}).textContent, badge: (document.querySelector('.dock .badge') || {}).textContent || 'aucun', toast: document.getElementById('toast-m').textContent, layer: NC.S.layer && NC.S.layer.k }));
  const start = async (o = {}) => { if (p) await p.context().close(); p = await open(b, { errs, ...o }); n = 0; };

  // ---------- T1 ----------
  log('== T1 Voir si tout tourne (0 tap)');
  await start({ qs: 'theme=sombre' });
  log(await p.evaluate(() => {
    const v = document.querySelector('.verdict').getBoundingClientRect(); const b1 = document.querySelector('.todo .pill.ac').getBoundingClientRect();
    const dock = document.querySelector('.dock').getBoundingClientRect();
    return { verdict: document.querySelector('.verdict').textContent, verdictBottom: Math.round(v.bottom), premierBoutonBas: Math.round(b1.bottom), premierTitre: document.querySelector('.todo .c-title').textContent, dockTop: Math.round(dock.top), scrollY };
  }));
  await shot('m-t1-accueil-sombre.png');

  // ---------- T2 cause ----------
  log('== T2 Lire la cause');
  log('   cause sur l\'accueil (0 tap) :', await txt('#todo-eval .cause'));
  await T('#todo-eval .c-title', 'titre Éval it5 carte Monde');
  log('   feuille :', await p.evaluate(() => { const c = document.querySelector('#layer .cause-fail'); const r = c.getBoundingClientRect(); return { cause: c.textContent, top: Math.round(r.top), bottom: Math.round(r.bottom), vh: innerHeight, scrollW: c.scrollWidth, clientW: c.clientWidth }; }));
  await shot('m-t2-feuille-echec.png');
  log('   mesures feuille :', await p.evaluate(MEASURE));

  // ---------- T2 relancer ----------
  log('== T2 Relancer depuis la feuille');
  await T('#layer .d-foot [data-a="retry"]', 'Relancer (pied de feuille)');
  log('   après :', await st(), 'état feuille :', await txt('#layer .fail-w'));
  await shot('m-t2-apres-relance.png');
  log('   tâches T2 relancer =', n, 'tap(s) (budget 2)');
  await start({ qs: 'theme=sombre' });
  await T('#todo-eval [data-a="retry"]', 'Relancer sur l\'accueil');
  log('   depuis l\'accueil :', await st(), '=>', n, 'tap');

  // ---------- T2 relancer ailleurs ----------
  log('== T2 Relancer ailleurs');
  await start({ qs: 'theme=sombre' });
  await T('#todo-eval .c-title', 'ouvrir la tâche');
  await T('#layer [data-k="ailleurs"]', 'Relancer ailleurs');
  log('   options :', await p.evaluate(() => [...document.querySelectorAll('#layer [role=radio]')].map((r) => `${r.innerText.replace(/\n/g, ' / ')} | coché=${r.getAttribute('aria-checked')} | désactivé=${r.getAttribute('aria-disabled') || 'non'}`)));
  await shot('m-t2-ailleurs.png');
  // essai de toucher une option désactivée
  await p.locator('#layer [role=radio][aria-disabled="true"]').first().tap({ force: true }); await p.waitForTimeout(200);
  log('   après tap sur une option désactivée, coché :', await p.evaluate(() => [...document.querySelectorAll('#layer [role=radio]')].find((r) => r.getAttribute('aria-checked') === 'true').innerText.split('\n')[0]));
  await T('#layer [data-a="where"][data-t="MSI"]', 'choisir MSI (test)');
  log('   MSI choisissable ? coché =', await p.evaluate(() => [...document.querySelectorAll('#layer [role=radio]')].find((r) => r.getAttribute('aria-checked') === 'true').innerText.split('\n')[0]));
  await T('#layer [data-a="where"][data-t="first"]', 'revenir à Première disponible');
  await T('#layer [data-a="retry-where"]', 'Relancer sur …');
  log('   après :', await st());
  log('   Relancer ailleurs = 3 taps en gardant le choix proposé (sans les 2 taps de test) (budget 4)');

  // ---------- T3 entraînement ----------
  log('== T3 Voir l\'entraînement');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => document.querySelector('.hero-home').scrollIntoView({ block: 'center' }));
  await p.waitForTimeout(200);
  await T('.hero-home .ring', 'toucher le bloc En cours (anneau)');
  log('   couche :', (await st()).layer, await p.evaluate(() => {
    const e = document.querySelector('#layer .h-end'), sh = document.querySelector('#layer .sheet'), h = document.querySelector('#layer .hero');
    const r = e.getBoundingClientRect(), hr = h.getBoundingClientRect(), cv = document.querySelector('#layer .curve').getBoundingClientRect();
    return { fin: e.textContent, finRight: Math.round(r.right), heroRight: Math.round(hr.right), courbeBas: Math.round(cv.bottom), vh: innerHeight, anneau: document.querySelector('#layer .ring-n').textContent };
  }));
  await shot('m-t3-entrainement.png');
  for (const t of ['metriques', 'journal', 'config']) { await T(`#layer [data-a="dtab"][data-t="${t}"]`, 'onglet ' + t); await shot(`m-t3-onglet-${t}.png`); }
  log('   mesures feuille :', await p.evaluate(MEASURE));
  log('== T3 Suspendre depuis l\'accueil');
  await start({ qs: 'theme=sombre' });
  await T('.hero-home [data-a="ppo-toggle"]', 'Suspendre');
  log('   couche :', (await st()).layer, await txt('#layer .conseq'));
  await T('#layer [data-a="do-suspend"]', 'confirmer');
  log('   après :', await st(), 'tuile MSI :', await txt('.tile:nth-child(3)'));

  // ---------- T3 résultat d'éval ----------
  log('== T3 Résultat d\'une éval terminée');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="resultats"]', 'onglet Résultats');
  await shot('m-t3-resultats.png');
  await T('.card.ev[data-id="r:prof"]', 'carte Éval professeur');
  log('   feuille :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ').slice(0, 300)));
  await shot('m-t3-resultat-eval.png');
  log('   =>', n, 'taps (budget 2)');

  // ---------- T4 ----------
  log('== T4 Pause d\'une machine libre (cloud-ovh-1)');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => document.querySelector('.tiles').scrollIntoView({ block: 'center' }));
  await T('.sw[data-id="cloud"]', 'interrupteur cloud-ovh-1');
  log('   après :', await st(), 'état :', await txt('.sw[data-id="cloud"]'), await p.evaluate(() => NC.S.m.cloud));
  await shot('m-t4-pause-libre.png');
  log('== T4 Pause de MSI (occupée)');
  n = 0;
  await T('.sw[data-id="msi"]', 'interrupteur MSI');
  log('   confirmation :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));
  await shot('m-t4-confirm-msi.png');
  await T('#layer [data-a="do-pause-msi"]', 'Mettre en pause');
  log('   après :', await st(), 'MSI =', await p.evaluate(() => NC.S.m.msi), 'PPO =', await p.evaluate(() => NC.S.ppo), '=>', n, 'taps (budget 3)');
  log('== T4 Reprendre Portable Aubin');
  n = 0; await T('.sw[data-id="portable"]', 'interrupteur Portable'); log('   ', await st(), await p.evaluate(() => NC.S.m.portable));
  log('== T4 depuis la fiche machine (Machines › MSI)');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="machines"]', 'Machines'); await T('.t-name[data-id="m:msi"]', 'MSI');
  log('   fiche : action primaire visible ?', await p.evaluate(() => ({ pied: (document.querySelector('#layer .d-foot') || {}).innerText || 'aucun pied', interrupteur: !!document.querySelector('#layer .sw') })));
  await shot('m-t4-fiche-msi.png');
  log('   mesures fiche :', await p.evaluate(MEASURE));

  // ---------- T5 ----------
  log('== T5 Ajouter un ordinateur');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="machines"]', 'Machines');
  await T('.card.add', 'Ajouter un ordinateur');
  log('   étape 1 :', await p.evaluate(() => { const i = document.getElementById('add-name'); return { valeur: i.value, placeholder: i.placeholder, fontSize: getComputedStyle(i).fontSize, focus: document.activeElement === i }; }));
  await shot('m-t5-etape1.png');
  await T('#layer [data-a="add-next"]', 'Créer le code');
  log('   étape 2 :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));
  await shot('m-t5-etape2.png');
  log('   boutons étape 2 :', await p.evaluate(() => [...document.querySelectorAll('#layer button')].map((x) => x.innerText.trim() || x.getAttribute('aria-label'))));
  await T('#layer [data-a="add-copy"]', 'Copier'); log('   toast :', (await st()).toast);
  await T('#layer [data-a="add-done"]', 'Terminé'); log('   toast :', (await st()).toast, 'machines :', await p.evaluate(() => NC.machines().length));
  log('   =>', n, 'taps dont Copier et Terminé (budget 3 + 1 geste d\'envoi)');

  // ---------- T6 ----------
  log('== T6 Approuver la version (glissière)');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' }));
  await p.waitForTimeout(200);
  const k = await p.locator('.slide-k').boundingBox(); const s = await p.locator('.slide').boundingBox();
  // vrai geste tactile via CDP
  const cdp = await p.context().newCDPSession(p);
  const tp = (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
  const y = k.y + k.height / 2; let x = k.x + k.width / 2;
  await tp('touchStart', x, y); for (let i = 1; i <= 20; i++) { await tp('touchMove', x + i * (s.width - k.width) / 20, y + (i % 3 === 0 ? 1 : 0)); await p.waitForTimeout(12); } await tp('touchEnd'); n++;
  await p.waitForTimeout(600);
  log('   geste glisser (1) → couche :', (await st()).layer);
  if ((await st()).layer !== 'approve') { log('   le geste tactile CDP n\'ouvre pas la confirmation : essai à la souris (pointer)'); }
  log('   confirmation :', await p.evaluate(() => (document.querySelector('#layer .sheet') || {}).innerText));
  await shot('m-t6-confirmation.png');
  if ((await st()).layer === 'approve') { await T('#layer [data-a="do-approve"]', 'Approuver ea67dc90'); log('   après :', await st(), '=>', n, 'gestes (budget 3)'); }
  log('== T6 bis : toucher le pouce sans glisser');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' }));
  await T('.slide-k', 'toucher le pouce'); log('   couche :', (await st()).layer);
  log('== T6 ter : défilement vertical qui part du pouce');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' }));
  const k2 = await p.locator('.slide-k').boundingBox(); const y0 = await p.evaluate(() => scrollY);
  const cdp2 = await p.context().newCDPSession(p);
  await cdp2.send('Input.synthesizeScrollGesture', { x: Math.round(k2.x + 24), y: Math.round(k2.y + 24), yDistance: -250, gestureSourceType: 'touch', speed: 800 });
  await p.waitForTimeout(500);
  log('   scrollY avant/après :', y0, await p.evaluate(() => scrollY), 'couche :', (await st()).layer);

  // ---------- Approuver puis révoquer via Plus ----------
  log('== Révoquer la version approuvée (Plus › Versions)');
  await start({ qs: 'theme=sombre' });
  await p.evaluate(() => NC.openLayer({ k: 'approve' })); await p.waitForTimeout(400);
  await p.locator('#layer [data-a="do-approve"]').tap(); await p.waitForTimeout(400); n = 0;
  await T('.dock [data-v="plus"]', 'Plus'); await T('[data-v="versions"]', 'Versions du code');
  await shot('m-versions-apres-approbation.png');
  await T('[data-k="revoke-v"][data-id="ea67dc90"]', 'Révoquer ea67dc90');
  log('   confirmation :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));
  await shot('m-revoquer-version.png');
  await T('#layer [data-a="do-revoke-v"]', 'confirmer'); log('   après :', await st(), 'liste :', await p.evaluate(() => document.querySelector('.stack').innerText.replace(/\n+/g, ' | ')), '=>', n, 'taps');

  // ---------- Créer une tâche ----------
  log('== Créer une tâche');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="taches"]', 'Tâches'); await T('[data-k="newtask"]', 'Créer une tâche');
  log('   formulaire :', await p.evaluate(() => [...document.querySelectorAll('#layer .fld')].map((f) => { const i = f.querySelector('input,select'); return `${f.querySelector('span').textContent}=${i.value || '(vide, grisé «' + i.placeholder + '»)'} ${getComputedStyle(i).fontSize}`; })));
  await shot('m-creer-tache.png');
  await T('#layer [data-a="nt-create"]', 'Créer');
  log('   après :', await st(), 'premier de la liste :', await txt('.list .row .mr-t b'));
  log('   =>', n, 'taps (budget 2 + 0 saisie)');

  // ---------- Priorité ----------
  log('== Changer une priorité');
  await start({ qs: 'theme=sombre', hash: 'taches' });
  await T('.row [data-id="lot1"].mr-t', 'Éval it5 lot 1');
  await shot('m-tache-en-file.png');
  await T('#layer [data-k="prio"]', 'Changer la priorité');
  await T('#layer [data-t="Haute"]', 'Haute'); await T('#layer [data-a="prio-set"]', 'Appliquer');
  log('   après :', await st(), await p.evaluate(() => NC.S.prio.lot1), '=>', n, 'taps depuis Tâches');

  // ---------- Journal d'une machine ----------
  log('== Lire le journal d\'une machine');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="machines"]', 'Machines'); await T('.t-name[data-id="m:cloud"]', 'cloud-ovh-1'); await T('#layer [data-t="journal"]', 'Journal');
  log('   journal :', await txt('#layer .log'), '=>', n, 'taps');
  await shot('m-journal-machine.png');

  // ---------- Pilotage auto ----------
  log('== Pilotage en automatique');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="plus"]', 'Plus'); await T('[data-v="pilotage"]', 'Pilotage'); await T('[data-a="pilot"][data-t="auto"]', 'Automatique');
  log('   confirmation :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));
  await T('#layer [data-a="do-pilot-auto"]', 'Passer en automatique'); log('   après :', await st(), await p.evaluate(() => NC.S.pilot), '=>', n, 'taps');
  await shot('m-pilotage-auto.png');

  // ---------- Recherche d'une action ----------
  log('== Chercher une action');
  await start({ qs: 'theme=sombre', hash: 'machines' });
  await T('.m-top .search', 'Rechercher');
  log('   focus dans le champ :', await p.evaluate(() => document.activeElement.id), 'taille police champ :', await p.evaluate(() => getComputedStyle(document.getElementById('sr-in')).fontSize));
  await p.keyboard.type('pause');
  log('   résultats « pause » :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent)));
  await p.locator('#sr-in').fill('jeton'); await p.waitForTimeout(150);
  log('   résultats « jeton » :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent)));
  await p.locator('#sr-in').fill('thème'); await p.waitForTimeout(150);
  log('   résultats « thème » :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent)));
  await p.locator('#sr-in').fill('relancer'); await p.waitForTimeout(150);
  log('   résultats « relancer » :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent)));
  await shot('m-recherche.png');
  await T('.sr-list .cr-row', 'premier résultat'); log('   après :', await st());

  // ---------- Déconnexion / lecture seule ----------
  log('== Se déconnecter puis se reconnecter en lecture seule');
  await start({ qs: 'theme=sombre' });
  await T('.m-top .avatar', 'avatar');
  log('   feuille compte :', await p.evaluate(() => [...document.querySelectorAll('#layer button')].map((x) => `${(x.innerText || x.getAttribute('aria-label')).trim()}${x.getAttribute('aria-disabled') === 'true' ? ' [aria-disabled]' : ''}`)));
  await T('#layer .cr-row.logout', 'Se déconnecter (feuille Compte)');
  log('   couche :', (await st()).layer, await p.evaluate(() => (document.querySelector('#layer .sheet') || {}).innerText));
  await T('#layer [data-a="do-logout"]', 'confirmer');
  log('   connecté :', await p.evaluate(() => NC.S.logged), 'hash', await p.evaluate(() => location.hash), '=>', n, 'taps depuis l\'accueil');
  await shot('m-compte.png');
  await start({ qs: 'theme=sombre' });
  await T('.dock [data-v="plus"]', 'Plus'); await T('.cr-row.logout', 'Se déconnecter'); await T('#layer [data-a="do-logout"]', 'confirmer');
  log('   écran :', await p.evaluate(() => document.querySelector('#app').innerText.replace(/\n+/g, ' | ')), 'hash', await p.evaluate(() => location.hash));
  await shot('m-connexion.png');
  await T('#login-f button[type=submit]', 'Se connecter sans jeton');
  log('   erreur :', await txt('.f-err'), 'focus :', await p.evaluate(() => document.activeElement.id), 'police champ :', await p.evaluate(() => getComputedStyle(document.getElementById('tok')).fontSize));
  await shot('m-connexion-erreur.png');
  await p.locator('#tok').tap(); await p.keyboard.type('lecture'); n++;
  await T('#login-f button[type=submit]', 'Se connecter');
  log('   après :', await p.evaluate(() => ({ mode: NC.S.mode, tag: (document.querySelector('.ro-tag') || {}).textContent, ecritsDesactives: [...document.querySelectorAll('[data-w]')].filter((b) => b.disabled || b.getAttribute('aria-disabled') === 'true').length, ecrits: document.querySelectorAll('[data-w]').length })));
  await shot('m-lecture-accueil.png');
  await p.locator('.todo [data-a="retry"]').tap({ force: true }).catch(() => {}); await p.waitForTimeout(200);
  log('   tap Relancer en lecture seule → todos :', await p.evaluate(() => NC.todos()));
  await p.locator('.dock .fab').tap({ force: true }).catch(() => {}); await p.waitForTimeout(300);
  log('   tap + en lecture seule → couche :', (await st()).layer);
  await p.evaluate(() => { location.hash = 'machines'; }); await p.waitForTimeout(400);
  log('   Machines en lecture seule : Ajouter désactivé ?', await p.evaluate(() => document.querySelector('.card.add').disabled), 'interrupteurs désactivés :', await p.evaluate(() => [...document.querySelectorAll('.sw')].every((s) => s.disabled)));
  await shot('m-lecture-machines.png');
  await p.evaluate(() => { location.hash = 'accueil'; }); await p.waitForTimeout(300);
  await p.locator('.m-top .avatar').tap(); await p.waitForTimeout(400);
  log('   compte en lecture seule :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ')));

  // ---------- Accueil : thème clair ----------
  await start({ qs: 'theme=clair' }); await shot('m-accueil-clair.png');
  await p.evaluate(() => document.querySelector('.hero-home').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300); await shot('m-accueil-clair-encours.png');

  log('== Erreurs console :', errs.length ? errs : 'aucune');
  await b.close();
})().catch((e) => { log('ERREUR SCRIPT', e.stack); process.exit(1); });
