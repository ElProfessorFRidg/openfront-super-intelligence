// Parcours des corrections du cycle 2, iPhone 390 × 844 tactile (et PC pour quelques points). Taps comptés.
const { chromium, open, MEASURE, logger, OUT, path } = require('./lib');
const log = logger('cycle2.log');
const errs = [];
(async () => {
  const b = await chromium.launch();
  let p, n;
  const loc = (s) => (s.startsWith('txt=') ? p.locator(s.includes('@') ? s.split('@')[1] : 'body', { hasText: '' }).getByText(s.slice(4).split('@')[0], { exact: true }) : p.locator(s)).first();
  const T = async (s, label) => { await loc(s).tap(); n++; await p.waitForTimeout(450); log(`   tap ${n}: ${label || s}`); };
  const shot = (f) => p.screenshot({ path: path.join(OUT, f) });
  const sheet = () => p.evaluate(() => { const s = document.querySelector('#layer .sheet'); return s ? s.innerText.replace(/\n+/g, ' | ').slice(0, 500) : '(aucune feuille)'; });
  const st = () => p.evaluate(() => ({ verdict: (document.querySelector('.verdict') || {}).textContent, toast: document.getElementById('toast-m').textContent, defaire: !document.getElementById('toast-u').hidden ? document.getElementById('toast-u').textContent : '', layer: NC.S.layer && NC.S.layer.k, todos: NC.todos() }));
  const start = async (o = {}) => { if (p) await p.context().close(); p = await open(b, { errs, ...o }); n = 0; };
  const step = async (name, f) => { log('== ' + name); try { await f(); } catch (e) { log('   ÉCHEC DU SCRIPT :', e.message.split('\n')[0]); } };

  await step('Moteur depuis la cause de l\'échec (accueil)', async () => {
    await start({ qs: 'theme=sombre' });
    log('   bouton sur la carte :', await p.evaluate(() => (document.querySelector('#todo-eval .fix') || {}).innerText));
    await shot('c2-accueil.png');
    await T('#todo-eval .fix', 'Réparer le moteur de cloud-ovh-1');
    log('   confirmation :', await sheet()); await shot('c2-moteur-confirmation.png');
    await T('#layer [data-a="do-engine"]', 'Réparer le moteur');
    log('   suivi :', await sheet()); await shot('c2-moteur-suivi.png');
    log('   état moteur :', await p.evaluate(() => [NC.S.engine.cloud, NC.S.install && NC.S.install.step]));
    await T('#layer [data-a="eng-cancel"]', 'Annuler la demande');
    log('   après annulation :', await st(), 'moteur', await p.evaluate(() => NC.S.engine.cloud), '=>', n, 'taps');
    await T('#todo-eval .fix', 'Réparer (2e fois)'); await T('#layer [data-a="do-engine"]', 'Réparer');
    await p.waitForTimeout(5200);
    log('   après ~5 s :', await sheet(), 'moteur', await p.evaluate(() => NC.S.engine.cloud), 'toast', (await st()).toast);
    await T('#layer [data-a="close"]', 'Fermer');
    log('   accueil après réparation :', await p.evaluate(() => ({ fix: (document.querySelector('#todo-eval .fix') || {}).innerText || 'absent', file: (document.querySelector('.qrow') || {}).innerText })));
    await shot('c2-accueil-apres-reparation.png');
  });

  await step('Moteur depuis la ligne « 3 en file »', async () => {
    await start({ qs: 'theme=sombre' });
    log('   ligne :', await p.evaluate(() => (document.querySelector('.qrow') || {}).innerText));
    const fix = p.locator('.qrow [data-k="engine"], .qrow button', { hasText: 'Réparer' }).first();
    await fix.tap(); n++; await p.waitForTimeout(450); log('   tap : Réparer (ligne en file) → couche', (await st()).layer);
  });

  await step('Fiche machine : menu « Autres actions » de cloud-ovh-1, MSI et PC salon', async () => {
    for (const id of ['cloud', 'msi', 'pcsalon', 'portable']) {
      await start({ qs: 'theme=sombre', hash: 'machines' });
      await T(`.t-name[data-id="m:${id}"], [data-a="open"][data-id="m:${id}"]`, 'fiche ' + id);
      log('   fiche :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ').slice(0, 600)));
      if (id === 'cloud' || id === 'pcsalon') await shot(`c2-fiche-${id}.png`);
      await T(`#layer [data-a="more"][data-id="m:${id}"]`, 'Autres actions');
      log('   menu :', await p.evaluate(() => [...document.querySelectorAll('#layer .cr-row')].map((r) => r.innerText.replace(/\n/g, ' / ') + (r.disabled || r.getAttribute('aria-disabled') === 'true' ? ' [désactivé]' : ''))));
      if (id === 'msi' || id === 'pcsalon') await shot(`c2-menu-${id}.png`);
      log('   mesures :', await p.evaluate(MEASURE));
    }
  });

  await step('Menu machine : chaque entrée (MSI)', async () => {
    const entries = [['Réparer le moteur', 'do-engine'], ['Créer une tâche pour cette machine', null], ['Mode et performances', 'perf-apply'], ['Console à distance', 'cs-run'], ['Redémarrer le worker', 'do-restart-m'], ['Renommer', 'do-rename'], ['Copier le lien', null]];
    for (const [lab, act] of entries) {
      await start({ qs: 'theme=sombre', hash: 'machines' });
      await T('[data-a="open"][data-id="m:msi"]', 'fiche MSI'); await T('#layer [data-a="more"][data-id="m:msi"]', 'Autres actions');
      await p.locator('#layer .cr-row', { hasText: lab }).first().tap(); n++; await p.waitForTimeout(500);
      const s = await sheet();
      log(`   « ${lab} » → couche ${(await st()).layer} : ${s.slice(0, 300)} ; toast « ${(await st()).toast} »`);
      if (lab === 'Créer une tâche pour cette machine') log('   machine présélectionnée :', await p.evaluate(() => [...document.querySelectorAll('#layer select')].map((x) => x.value)));
      if (lab === 'Console à distance') await shot('c2-console.png');
      if (lab === 'Mode et performances') await shot('c2-perf.png');
      if (act) {
        const btn = p.locator(`#layer [data-a="${act}"]`).first();
        if (await btn.count()) { await btn.tap(); n++; await p.waitForTimeout(500); log(`     valider (${act}) → ${JSON.stringify(await st())} ; feuille : ${(await sheet()).slice(0, 200)}`); }
        if (act === 'perf-apply') { await T('#layer [data-a="more"][data-id="m:msi"], [data-a="more"][data-id="m:msi"]', 'Autres actions').catch(() => {}); }
      }
    }
  });

  await step('Mode et performances : demande en attente puis Annuler la demande', async () => {
    await start({ qs: 'theme=sombre' });
    await p.evaluate(() => NC.openLayer({ k: 'perf', id: 'msi' })); await p.waitForTimeout(400);
    await T('#layer [data-a="perf-apply"]', 'Appliquer');
    await p.evaluate(() => NC.openLayer({ k: 'perf', id: 'msi' })); await p.waitForTimeout(400);
    log('   réouverture :', await sheet());
    if (await p.locator('#layer [data-a="perf-cancel"]').count()) { await T('#layer [data-a="perf-cancel"]', 'Annuler la demande'); log('   ', (await st()).toast); }
  });

  await step('Interrupteurs de la fiche : démarrage automatique, versions en essai', async () => {
    await start({ qs: 'theme=sombre', hash: 'machines' });
    await T('[data-a="open"][data-id="m:cloud"]', 'fiche cloud');
    log('   interrupteurs :', await p.evaluate(() => [...document.querySelectorAll('#layer [role=switch]')].map((s) => `${s.getAttribute('aria-label')}=${s.getAttribute('aria-checked')}${s.disabled ? ' [désactivé]' : ''}`)));
    await T('#layer [data-a="autostart"]', 'Démarrage automatique'); log('   →', (await st()).layer, await sheet());
    const ok = p.locator('#layer [data-a="do-autostart"]'); if (await ok.count()) { await T('#layer [data-a="do-autostart"]', 'confirmer'); log('   →', await st()); }
    await T('#layer [data-a="canary"]', 'Recevoir les versions en essai'); log('   →', (await st()).layer, await sheet());
    const ok2 = p.locator('#layer [data-a="do-canary"]'); if (await ok2.count()) { await T('#layer [data-a="do-canary"]', 'confirmer'); log('   →', await st()); }
  });

  await step('Mise à jour automatique (#auauto) et Mettre à jour', async () => {
    await start({ qs: 'theme=sombre', hash: 'machines' });
    log('   #auauto :', await p.evaluate(() => { const a = document.getElementById('auauto'); return a ? `${a.tagName} role=${a.getAttribute('role')} checked=${a.getAttribute('aria-checked') || a.checked}` : 'absent'; }));
    await T('#auauto', 'Mise à jour automatique'); log('   →', await st());
  });

  await step('Machines : filtres et favoris', async () => {
    await start({ qs: 'theme=sombre', hash: 'machines' });
    log('   filtres :', await p.evaluate(() => [...document.querySelectorAll('[data-a="mview"]')].map((x) => x.innerText.replace(/\n/g, ' '))));
    await T('[data-a="mfav"][data-id="cloud"]', 'étoile cloud-ovh-1'); log('   →', (await st()).toast);
    await T('[data-a="mview"][data-t="fav"]', 'filtre Favoris'); log('   tuiles :', await p.evaluate(() => [...document.querySelectorAll('.tile .t-name, .pc .t-name')].map((x) => x.textContent)));
    await T('[data-a="mview"][data-t="offline"]', 'filtre Hors ligne'); log('   tuiles :', await p.evaluate(() => [...document.querySelectorAll('.tile .t-name')].map((x) => x.textContent)));
    await shot('c2-machines-filtre.png');
    log('   l\'étoile garde-t-elle 44 px ?', await p.evaluate(() => { const s = document.querySelector('[data-a="mfav"]'); const r = s.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }));
  });

  await step('À traiter : Reporter 1 h, Tout classer', async () => {
    await start({ qs: 'theme=sombre' });
    await T('#todo-eval [data-a="more"]', 'Autres actions (échec)'); log('   menu :', await p.evaluate(() => [...document.querySelectorAll('#layer .cr-row')].map((r) => r.innerText)));
    await shot('c2-menu-echec.png');
    await p.locator('#layer .cr-row', { hasText: 'Reporter 1 h' }).tap(); n++; await p.waitForTimeout(450);
    log('   Reporter 1 h →', await st());
    const u = p.locator('#toast-u'); if (await u.isVisible()) { await u.tap(); await p.waitForTimeout(300); log('   Défaire →', await st()); }
    n = 0;
    await T('[data-a="more"][data-id="todo"]', 'menu du verdict'); await T('#layer [data-k="classall"]', 'Tout classer');
    log('   confirmation :', await sheet());
    await T('#layer [data-a="do-classall"]', 'confirmer'); log('   →', await st(), '=>', n, 'taps');
    await shot('c2-tout-classe.png');
  });

  await step('Lecture seule : Tout classer et Reporter', async () => {
    await start({ qs: 'theme=sombre&etat=lecture' });
    await T('[data-a="more"][data-id="todo"]', 'menu du verdict');
    log('   menu :', await p.evaluate(() => [...document.querySelectorAll('#layer .cr-row')].map((r) => r.innerText + (r.disabled ? ' [désactivé]' : ''))));
    await p.keyboard.press('Escape'); await p.waitForTimeout(300);
    await T('#todo-eval [data-a="more"]', 'Autres actions (échec)');
    log('   menu échec :', await p.evaluate(() => [...document.querySelectorAll('#layer .cr-row')].map((r) => r.innerText + (r.disabled ? ' [désactivé]' : ''))));
  });

  await step('Ajout d\'un ordinateur jusqu\'à « Envoyer au PC »', async () => {
    await start({ qs: 'theme=sombre' });
    await T('.dock .fab', '+'); await T('#layer [data-k="add"]', 'Ajouter un ordinateur'); await T('#layer [data-a="add-next"]', 'Créer le code');
    await shot('c2-ajout-etape2.png');
    await T('#layer [data-k="send"]', 'Envoyer au PC'); log('   feuille :', await sheet()); await shot('c2-envoyer.png');
    log('   navigator.share utilisé ? (recherche dans le code)', await p.evaluate(() => typeof navigator.share));
    await T('#layer [data-a="add-copy"]', 'Copier le code'); log('   →', (await st()).toast, '=>', n, 'taps');
  });

  await step('Fiche d\'expérience', async () => {
    await start({ qs: 'theme=sombre', hash: 'taches' });
    await T('[data-a="group"][data-t="exp"]', 'regroupement Par expérience'); await shot('c2-par-experience.png');
    await T('[data-a="open"][data-id="x:it5"]', 'Expérience it5');
    log('   fiche :', await p.evaluate(() => document.querySelector('#layer .sheet').innerText.replace(/\n+/g, ' | ').slice(0, 600)));
    await shot('c2-fiche-experience.png');
    await T('#layer [data-k="prio"][data-id="x:it5"]', 'Changer'); await T('#layer [data-t="Haute"]', 'Haute'); await T('#layer [data-a="prio-set"]', 'Appliquer'); log('   →', (await st()).toast);
    await T('[data-a="open"][data-id="x:it5"]', 'rouvrir');
    await T('#layer [data-a="exp-toggle"]', 'Mettre en pause'); log('   →', (await st()).layer, (await st()).toast, await sheet());
    const c = p.locator('#layer [data-k="cancel-exp"]'); if (await c.count()) { await T('#layer [data-k="cancel-exp"]', 'Annuler l\'expérience'); log('   confirmation :', await sheet()); }
    log('   depuis une tâche liée : lien expérience dans la fiche du lot 1 ?');
    await start({ qs: 'theme=sombre', hash: 'taches' });
    await T('[data-a="open"][data-id="lot1"]', 'lot 1'); log('   ', await p.evaluate(() => !!document.querySelector('#layer [data-id="x:it5"]')));
  });

  await step('Tâche : version du code, copier la configuration', async () => {
    await start({ qs: 'theme=sombre', hash: 'taches' });
    await T('[data-a="open"][data-id="lot1"]', 'lot 1'); await T('#layer [data-a="dtab"][data-t="config"]', 'Configuration');
    log('   configuration :', await sheet());
    if (await p.locator('#layer [data-k="codever"]').count()) { await T('#layer [data-k="codever"]', 'Changer (version)'); log('   feuille :', await sheet()); const d = p.locator('#layer [data-a="do-codever"]'); if (await d.count()) { await T('#layer [data-a="do-codever"]', 'valider'); log('   →', (await st()).toast); } }
    await start({ qs: 'theme=sombre', hash: 'taches' });
    await T('[data-a="group"][data-t="done"]', 'Terminées'); await T('[data-a="open"][data-id="prof"]', 'Éval professeur'); await T('#layer [data-a="dtab"][data-t="config"]', 'Configuration');
    log('   tâche réussie, configuration :', await sheet());
  });

  await step('Créer une tâche : préréglages, Créer en pause, Vérifier', async () => {
    await start({ qs: 'theme=sombre', hash: 'taches' });
    await T('#nt', 'Créer une tâche'); log('   formulaire :', await sheet()); await shot('c2-creer.png');
    log('   champs :', await p.evaluate(() => [...document.querySelectorAll('#layer .fld')].map((f) => { const i = f.querySelector('input,select'); return `${(f.querySelector('span') || {}).textContent}=${i ? (i.value || '«' + i.placeholder + '»') : '?'}`; })));
    const pr = p.locator('#layer [data-a="preset"]'); log('   préréglages :', await pr.allInnerTexts());
    if (await pr.count() > 1) { await pr.nth(1).tap(); n++; await p.waitForTimeout(300); log('   après préréglage 2 :', await p.evaluate(() => [...document.querySelectorAll('#layer .nt-f')].map((i) => i.value || '«' + i.placeholder + '»'))); }
    await T('#layer [data-a="nt-check"]', 'Vérifier les machines'); log('   →', await p.evaluate(() => (document.querySelector('#layer .chk, #layer .check-res, #layer [role=status]') || {}).innerText || ''), await sheet());
    await T('#layer [data-a="nt-paused"]', 'Créer en pause');
    await T('#layer [data-a="nt-create"]', 'Créer'); log('   →', await st(), 'premier :', await p.evaluate(() => (document.querySelector('.list .row') || {}).innerText));
    await shot('c2-apres-creation-pause.png');
  });

  await step('Jetons : afficher, révoquer (double confirmation), réautoriser', async () => {
    await start({ qs: 'theme=sombre', hash: 'acces' });
    log('   vue :', await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | ').slice(0, 600)));
    await shot('c2-acces.png');
    const sh = p.locator('[data-a="tok-show"]'); if (await sh.count()) { await sh.first().tap(); n++; await p.waitForTimeout(300); log('   Afficher →', await p.evaluate(() => document.querySelector('.m-main').innerText.match(/DEMO-[A-Z0-9-]+/g))); }
    const rv = p.locator('[data-k="revoke-token"]'); log('   boutons révoquer :', await rv.count());
    for (let i = 0; i < await rv.count() && i < 2; i++) { }
    await rv.last().tap(); n++; await p.waitForTimeout(450); log('   confirmation 1 :', await sheet());
    await p.locator('#layer [data-a="do-revoke-token"]').first().tap(); n++; await p.waitForTimeout(450); log('   confirmation 2 :', await sheet());
    const keep = p.locator('#layer button', { hasText: 'Révoquer aussi' }); if (await keep.count()) { await keep.tap(); await p.waitForTimeout(450); }
    log('   →', await st(), await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | ').slice(0, 500)));
    const ra = p.locator('[data-a="tok-reauth"]'); if (await ra.count()) { await ra.first().tap(); await p.waitForTimeout(400); log('   Réautoriser →', (await st()).toast, await sheet()); }
  });

  await step('Versions : Mettre en essai', async () => {
    await start({ qs: 'theme=sombre' });
    await T('#todo-version [data-a="more"]', 'Autres actions (version)'); await p.locator('#layer .cr-row', { hasText: 'Mettre en essai' }).tap(); n++; await p.waitForTimeout(400);
    log('   feuille :', await sheet()); await T('#layer [data-a="do-trial"]', 'valider'); log('   →', await st());
  });

  await step('Journaux : filtres, pause, export, plus ancien', async () => {
    await start({ qs: 'theme=sombre', hash: 'journaux' });
    log('   vue :', await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | ').slice(0, 700)));
    log('   boutons :', await p.evaluate(() => [...document.querySelectorAll('.m-main button, .m-main select')].map((x) => x.tagName === 'SELECT' ? 'select:' + x.value : (x.innerText || x.getAttribute('aria-label')).trim()).filter(Boolean)));
    await shot('c2-journaux.png');
    for (const a of ['log-live', 'log-export']) { const x = p.locator(`[data-a="${a}"]`); if (await x.count()) { await x.first().tap(); await p.waitForTimeout(300); log(`   ${a} →`, (await st()).toast); } else log('   absent :', a); }
    const older = p.locator('.m-main button', { hasText: 'Plus ancien' }); log('   Plus ancien :', await older.count() ? 'présent' : 'absent');
    if (await older.count()) { await older.first().tap(); await p.waitForTimeout(300); log('   →', (await st()).toast); }
  });

  await step('Résultats : Parties (tournoi, direct, inspecteur), exports, classement', async () => {
    await start({ qs: 'theme=sombre', hash: 'resultats' });
    await T('[data-a="rtab"][data-t="parties"]', 'Parties');
    log('   segments :', await p.evaluate(() => [...document.querySelectorAll('[data-a="ptab"]')].map((x) => x.innerText)));
    for (const t of await p.evaluate(() => [...document.querySelectorAll('[data-a="ptab"]')].map((x) => x.dataset.t))) {
      await T(`[data-a="ptab"][data-t="${t}"]`, 'Parties › ' + t); log('   ', (await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | '))).slice(0, 350)); await shot(`c2-parties-${t}.png`);
    }
    const tc = p.locator('[data-k="tournoi"]'); if (await tc.count()) { await tc.first().tap(); await p.waitForTimeout(400); log('   tournoi :', await sheet()); await p.locator('#layer [data-a="do-tournoi"]').tap(); await p.waitForTimeout(400); log('   →', (await st()).toast); }
    await T('[data-a="layer"][data-k="rviews"]', 'Autres vues'); log('   menu :', await p.evaluate(() => [...document.querySelectorAll('#layer .cr-row')].map((r) => r.innerText)));
    await p.locator('#layer .cr-row', { hasText: 'Classement' }).tap(); await p.waitForTimeout(400); log('   classement :', (await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | '))).slice(0, 400));
    await shot('c2-classement.png');
  });

  await step('Atelier : boutons et feuilles', async () => {
    for (const v of ['campagnes', 'calcul', 'suivi', 'studio', 'strategie']) {
      await start({ qs: 'theme=sombre', hash: v });
      const btns = await p.evaluate(() => [...document.querySelectorAll('.m-main button')].map((x) => (x.innerText || x.getAttribute('aria-label')).trim().replace(/\n/g, ' ')).filter(Boolean));
      log(`   ${v} : ${btns.join(' · ')}`);
      const l = p.locator('.m-main [data-a="layer"]').first();
      if (await l.count()) { await l.tap(); await p.waitForTimeout(400); log('     feuille :', (await sheet()).slice(0, 250)); await shot(`c2-atelier-${v}.png`); }
    }
  });

  await step('Hors ligne : tuiles et interrupteurs', async () => {
    await start({ qs: 'theme=sombre&etat=horsligne', hash: 'machines' });
    log('   tuiles :', await p.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.innerText.replace(/\n+/g, ' / '))));
    log('   en-tête :', await p.evaluate(() => (document.querySelector('.pg-n') || {}).textContent));
    log('   interrupteurs :', await p.evaluate(() => [...document.querySelectorAll('.sw')].map((s) => { const c = getComputedStyle(s); return `${s.disabled ? 'désactivé' : 'actif'} filter=${c.filter} opacity=${c.opacity} fond=${c.backgroundColor}`; })));
    await shot('c2-horsligne-machines.png');
    await start({ qs: 'theme=sombre&etat=horsligne' }); await shot('c2-horsligne-accueil.png');
    log('   accueil tuiles :', await p.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.innerText.replace(/\n+/g, ' / '))));
    log('   bouton moteur hors ligne :', await p.evaluate(() => { const f = document.querySelector('#todo-eval .fix'); return f ? `${f.innerText} disabled=${f.disabled}` : 'absent'; }));
  });

  await step('Données anciennes, chargement, #entrainements', async () => {
    for (const v of ['taches', 'machines', 'resultats']) { await start({ qs: 'theme=sombre&etat=ancien', hash: v }); log(`   ancien #${v} bandeau :`, await p.evaluate(() => (document.querySelector('.banner') || {}).textContent || 'aucun')); }
    await start({ qs: 'theme=sombre&etat=chargement' }); log('   chargement : badge', await p.evaluate(() => (document.querySelector('.dock .badge') || {}).textContent || 'aucun'));
    await start({ qs: 'theme=sombre', hash: 'entrainements' }); await p.waitForTimeout(500); log('   #entrainements iPhone →', await p.evaluate(() => [location.hash, NC.S.layer && NC.S.layer.k, NC.S.layer && NC.S.layer.id]));
  });

  await step('Recherche : nouvelles commandes', async () => {
    await start({ qs: 'theme=sombre' });
    await T('.m-top .search', 'Rechercher');
    for (const q of ['moteur', 'actualiser', 'enregistrer', 'thème', 'renommer', 'tout classer', 'reporter']) { await p.locator('#sr-in').fill(q); await p.waitForTimeout(150); log(`   « ${q} » :`, await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent))); }
  });

  // ----- PC -----
  await step('PC : vues enregistrées', async () => {
    await start({ w: 1280, h: 800, mobile: false, qs: 'theme=sombre', hash: 'machines' });
    await p.keyboard.press('Control+k'); await p.keyboard.type('enregistrer'); await p.waitForTimeout(200);
    log('   résultats :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent)));
    await p.locator('.sr-list .cr-row').first().click(); await p.waitForTimeout(400);
    log('   →', await st(), await sheet());
    const inp = p.locator('#layer input'); if (await inp.count()) { await inp.first().fill('Mes machines'); const ok = p.locator('#layer [data-a="save-view"]'); if (await ok.count()) await ok.first().click(); else await p.keyboard.press('Enter'); await p.waitForTimeout(400); log('   →', (await st()).toast); }
    log('   ofsi-views :', await p.evaluate(() => localStorage.getItem('ofsi-views')));
    await p.evaluate(() => { location.hash = 'preferences'; }); await p.waitForTimeout(400);
    log('   préférences :', (await p.evaluate(() => document.querySelector('.mid').innerText.replace(/\n+/g, ' | '))).slice(0, 500));
    await shot('c2-d-preferences.png');
    const del = p.locator('[data-a="del-view"]'); if (await del.count()) { await del.first().click(); await p.waitForTimeout(300); log('   supprimer →', (await st()).toast, await p.evaluate(() => localStorage.getItem('ofsi-views'))); }
  });
  await step('PC : Machines avec jauges, fiche, rail au clavier', async () => {
    await start({ w: 1280, h: 800, mobile: false, qs: 'theme=sombre', hash: 'machines' });
    await shot('c2-d-machines.png');
    log('   jauges :', await p.evaluate(() => document.querySelectorAll('.mid .gauge, .mid .bars i, .mid [style*="--v"]').length), 'mesures', await p.evaluate(MEASURE).then((m) => ({ overflow: m.overflow, clipped: m.clipped })));
    await p.locator('[data-a="open"][data-id="m:cloud"]').first().click(); await p.waitForTimeout(400); await shot('c2-d-fiche-cloud.png');
    log('   fiche cloud (PC) :', (await p.evaluate(() => document.querySelector('.det').innerText.replace(/\n+/g, ' | '))).slice(0, 500));
    await p.evaluate(() => document.activeElement.blur());
    const stops = [];
    for (let i = 0; i < 18; i++) { await p.keyboard.press('Tab'); stops.push(await p.evaluate(() => { const e = document.activeElement; const c = getComputedStyle(e); const vis = (c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) > 0) || c.boxShadow !== 'none'; return (e.getAttribute('aria-label') || e.innerText || e.className).trim().slice(0, 22) + (vis ? '' : ' [SANS CONTOUR]'); })); }
    log('   tabulation :', stops.join(' · '));
  });

  log('== Erreurs console :', errs.length ? errs : 'aucune');
  await b.close();
})().catch((e) => { log('ERREUR SCRIPT', e.stack); process.exit(1); });
