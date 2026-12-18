// Captures, contrôles automatiques et parcours scripté de la direction 5 « Noir carbone × matière ».
// Usage : node capture.js            (tout)        node capture.js controles   (contrôles et parcours seulement)
// Polices : le conteneur Linux remplace SF Pro et -apple-system par Inter ; pour les captures seulement,
// on force « Liberation Sans ». Sur iPhone et Mac, c'est SF Pro.
// Captures iPhone « 2× » : viewport doublé + html{zoom:2}, car Chromium sans écran ne capture pas
// backdrop-filter à deviceScaleFactor 2 (le flou existe à l'écran, pas dans l'image).
const { chromium } = require('playwright');
const path = require('path');
const base = 'file://' + path.join(__dirname, 'index.html');
const out = (n) => path.join(__dirname, 'shots', n);
const FONT = ':root{--font:"Liberation Sans",Arial,sans-serif}';
const ZOOM = 'html{zoom:2} body{min-height:0}';
const ONLY_CHECKS = process.argv[2] === 'controles';
const VIEWS = ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie'];
const errors = [];
(async () => {
  const b = await chromium.launch();
  const vp = (w, h) => ({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const Z = (w = 390, h = 844) => ({ viewport: { width: w * 2, height: h * 2 }, deviceScaleFactor: 1, zoom: true });
  async function page(opts, qs, hash = '') {
    const { zoom, ...o } = opts; const ctx = await b.newContext(o); const p = await ctx.newPage();
    p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(qs + hash + ' : ' + m.text()); });
    p.on('pageerror', (e) => errors.push(qs + hash + ' : ' + e.message));
    await p.goto(base + '?' + qs + (hash ? '#' + hash : '')); await p.addStyleTag({ content: FONT + (zoom ? ZOOM : '') }); await p.waitForTimeout(250);
    return p;
  }
  const shot = async (p, n, full = false) => {
    if (full) await p.evaluate(() => document.body.classList.add('is-full'));
    await p.waitForTimeout(500); await p.screenshot({ path: out(n), fullPage: full });
    if (full) await p.evaluate(() => document.body.classList.remove('is-full'));
  };
  const close = (p) => p.context().close();
  const ev = (p, f, a) => p.evaluate(f, a);
  let p;

  if (!ONLY_CHECKS) {
    /* ---- Accueil et feuilles déjà livrées ---- */
    for (const t of ['clair', 'sombre']) {
      p = await page(Z(), 'theme=' + t); await shot(p, `m-accueil-${t}.png`, true); await shot(p, `m-accueil-${t}-ecran.png`); await close(p);
      p = await page(Z(), 'theme=' + t); await p.click('button.c-title[data-id="eval"]'); await shot(p, `m-tache-${t}.png`); await close(p);
      p = await page(Z(), 'theme=' + t); await p.click('.fab'); await shot(p, `m-creer-${t}.png`); await close(p);
      p = await page(Z(), 'theme=' + t); await ev(p, () => NC.openDetail('ppo')); await shot(p, `m-entrainement-${t}.png`); await close(p);
      p = await page(vp(1280, 800), 'theme=' + t); await shot(p, `d-accueil-${t}.png`); await close(p);
    }
    p = await page(Z(), 'theme=sombre'); await ev(p, () => scrollTo(0, 1000)); await p.waitForTimeout(400); await shot(p, 'm-accueil-defile-sombre.png'); await close(p);
    p = await page(Z(360, 780), 'theme=sombre'); await shot(p, 'm-accueil-360-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre'); await ev(p, () => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300);
    await ev(p, () => { const s = document.querySelector('.slide'); s.classList.add('dragging'); NC.setSlide(s, .5); }); await p.waitForTimeout(100); await p.screenshot({ path: out('m-approuver-sombre.png') }); await close(p);
    p = await page(Z(), 'theme=sombre'); await p.click('.sw[data-id="msi"]'); await shot(p, 'm-confirmer-pause-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre'); await ev(p, () => NC.openLayer({ k: 'approve' })); await shot(p, 'm-confirmer-approbation-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre'); await p.click('button.c-title[data-id="eval"]'); await p.waitForTimeout(450); await p.click('[data-k="ailleurs"]'); await p.click('[data-a="where"][data-t="MSI"]'); await shot(p, 'm-relancer-ailleurs-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'machines'); await p.click('.add'); await p.waitForTimeout(450); await p.click('[data-a="add-next"]'); await shot(p, 'm-ajouter-ordinateur-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre'); await p.click('.m-top .search'); await p.keyboard.type('msi'); await shot(p, 'm-recherche-sombre.png'); await close(p);

    /* ---- Toutes les vues, iPhone sombre (page entière) ---- */
    for (const v of VIEWS.slice(1)) { p = await page(Z(), 'theme=sombre', v); await shot(p, `m-${v}-sombre.png`, true); await close(p); }
    for (const v of ['taches', 'resultats', 'plus', 'machines']) { p = await page(Z(), 'theme=clair', v); await shot(p, `m-${v}-clair.png`, true); await close(p); }
    /* ---- Vues secondaires et feuilles nouvelles ---- */
    for (const [tab, n] of [['duels', 'duels'], ['parties', 'parties'], ['modeles', 'modeles']]) { p = await page(Z(), 'theme=sombre', 'resultats'); await p.click(`[data-a="rtab"][data-t="${tab}"]`); await shot(p, `m-resultats-${n}-sombre.png`, true); await close(p); }
    for (const rv of ['classement', 'courbes', 'carnet']) { p = await page(Z(), 'theme=sombre', 'resultats'); await ev(p, (x) => { NC.S.rview = x; NC.render(); }, rv); await shot(p, `m-resultats-${rv}-sombre.png`); await close(p); }
    p = await page(Z(), 'theme=sombre', 'taches'); await ev(p, () => NC.openDetail('prof')); await shot(p, 'm-tache-reussie-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'taches'); await ev(p, () => NC.openDetail('lot1')); await shot(p, 'm-tache-en-file-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'taches'); await p.click('.lead-btn'); await p.waitForTimeout(450); await shot(p, 'm-creer-tache-sombre.png'); await close(p);
    p = await page(Z(), 'theme=clair', 'taches'); await p.click('.lead-btn'); await p.waitForTimeout(450); await p.click('[data-a="scen"][data-t="eval"]'); await shot(p, 'm-creer-tache-eval-clair.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'resultats'); await p.click('[data-a="rtab"][data-t="parties"]'); await p.click('.row [data-k="replay"]'); await p.waitForTimeout(450);
    await ev(p, () => { NC.S.replay.pos = 46; }); await p.click('#rp-pos'); await shot(p, 'm-replay-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'machines'); await ev(p, () => NC.openDetail('m:msi', 'perf')); await shot(p, 'm-machine-performances-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'machines'); await ev(p, () => NC.openDetail('m:msi')); await ev(p, () => { const b = document.querySelector('.sheet-full .d-body'); b.scrollTop = b.scrollHeight; }); await shot(p, 'm-machine-zone-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'versions'); await p.click('[data-k="revoke-v"][data-id="d4865a22"]'); await shot(p, 'm-versions-revoquer-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'pilotage'); await p.click('[data-a="pilot"][data-t="auto"]'); await shot(p, 'm-pilotage-automatique-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'connexion'); await shot(p, 'm-connexion-sombre.png'); await p.click('button[type=submit]'); await shot(p, 'm-connexion-erreur-sombre.png'); await close(p);
    p = await page(Z(), 'theme=clair', 'connexion'); await shot(p, 'm-connexion-clair.png'); await close(p);
    /* ---- États ---- */
    for (const st of ['chargement', 'calme', 'erreur', 'horsligne', 'lecture', 'ancien']) {
      p = await page(Z(), 'theme=sombre&etat=' + st, st === 'lecture' ? 'machines' : '');
      if (st === 'erreur') { await p.click('#todo-eval [data-a="retry"]'); }
      await shot(p, `m-etat-${st}-sombre.png`); await close(p);
    }
    p = await page(Z(), 'theme=sombre&etat=calme'); await shot(p, 'm-accueil-calme-sombre.png'); await close(p);
    /* ---- Cycle 2 : moteur, menu machine, expérience, raccourcis ---- */
    p = await page(Z(), 'theme=sombre', 'machines'); await ev(p, () => NC.openDetail('m:cloud')); await shot(p, 'm-machine-moteur-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre'); await p.click('#todo-eval .fix'); await p.waitForTimeout(400); await p.click('[data-a="do-engine"]'); await p.waitForTimeout(1900); await shot(p, 'm-machine-installation-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'machines'); await ev(p, () => NC.openDetail('m:msi')); await p.waitForTimeout(400); await p.click('.d-head [data-a="more"]'); await shot(p, 'm-machine-menu-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'taches'); await ev(p, () => NC.openDetail('x:it5')); await shot(p, 'm-experience-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'taches'); await p.click('[data-a="group"][data-t="exp"]'); await shot(p, 'm-taches-par-experience-sombre.png', true); await close(p);
    p = await page(Z(), 'theme=sombre', 'acces'); await shot(p, 'm-acces-sombre.png', true); await close(p);
    p = await page(Z(), 'theme=sombre', 'machines'); await p.click('.add'); await p.waitForTimeout(400); await p.click('[data-a="add-next"]'); await p.waitForTimeout(300); await shot(p, 'm-ajouter-ordinateur-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'taches'); await p.click('.lead-btn'); await p.waitForTimeout(450); await p.click('[data-a="nt-check"]'); await ev(p, () => { const f = document.querySelector('.form-scroll'); f.scrollTop = f.scrollHeight; }); await shot(p, 'm-creer-tache-verifier-sombre.png'); await close(p);
    p = await page(Z(), 'theme=sombre', 'journaux'); await shot(p, 'm-journaux-sombre.png', true); await close(p);
    p = await page(Z(), 'theme=sombre', 'resultats'); await p.click('[data-a="rtab"][data-t="parties"]'); await p.click('.row [data-k="replay"]'); await p.waitForTimeout(450); await ev(p, () => { const sh = document.querySelector('.sheet'); sh.scrollTop = sh.scrollHeight; }); await shot(p, 'm-replay-inspecteur-sombre.png'); await close(p);
    for (const v of ['campagnes', 'studio', 'strategie', 'calcul']) { p = await page(Z(), 'theme=sombre', v); await shot(p, `m-${v}-sombre.png`, true); await close(p); }
    p = await page(vp(1280, 800), 'theme=sombre'); await p.keyboard.press('?'); await shot(p, 'd-raccourcis-sombre.png'); await close(p);
    /* ---- PC ---- */
    for (const [v, t] of [['taches', 'sombre'], ['taches', 'clair'], ['machines', 'sombre'], ['resultats', 'sombre'], ['plus', 'sombre'], ['versions', 'sombre'], ['journaux', 'sombre']]) {
      p = await page(vp(1280, 800), 'theme=' + t, v); await shot(p, `d-${v}-${t}.png`); await close(p);
    }
  }

  /* ---- Rognage, débordement et cibles, sur toutes les vues, à 360, 390 et 430 px ---- */
  const clip = [], small = [];
  const extra = [['entraînement', () => NC.openDetail('ppo')], ['tâche réussie', () => NC.openDetail('prof')], ['tâche en file', () => NC.openDetail('lot1')],
    ['machine', () => NC.openDetail('m:msi', 'perf')], ['formulaire', () => NC.openLayer({ k: 'newtask' })], ['approbation', () => NC.openLayer({ k: 'approve' })],
    ['ailleurs', () => NC.openLayer({ k: 'ailleurs' })], ['replay', () => NC.openLayer({ k: 'replay', id: 1 })], ['recherche', () => NC.openLayer({ k: 'search' })], ['ajout', () => NC.openLayer({ k: 'add' })], ['menu machine', () => { NC.openLayer({ k: 'more', id: 'm:msi' }); }], ['installation', () => { NC.startInstall('cloud'); NC.openLayer({ k: 'install', id: 'cloud' }); }],
    ['expérience', () => NC.openDetail('x:it5')], ['moteur', () => NC.openDetail('m:cloud')], ['console', () => NC.openLayer({ k: 'console', id: 'msi' })], ['perf', () => NC.openLayer({ k: 'perf', id: 'msi' })], ['raccourcis', () => NC.openLayer({ k: 'keys' })], ['artefact', () => NC.openDetail('r:ckpt')]];
  const screens = [...VIEWS.map((v) => [v, v, null]), ...extra.map(([n, f]) => [n, 'accueil', f]), ['connexion', 'connexion', null]];
  for (const [w, h] of [[360, 780], [390, 844], [430, 932], [1280, 800]]) for (const t of (w === 390 ? ['clair', 'sombre'] : ['sombre'])) for (const [n, hash, act] of screens) {
    p = await page(vp(w, h), 'theme=' + t, hash); if (act) { await p.evaluate(act); await p.waitForTimeout(450); }
    const r = await p.evaluate(() => {
      const bad = [], tiny = [];
      if (document.documentElement.scrollWidth > innerWidth) bad.push('page ' + document.documentElement.scrollWidth);
      for (const el of document.querySelectorAll('body *')) {
        const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        if (/hidden|clip/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0 && cs.textOverflow !== 'ellipsis' && !el.matches('.slide, .slide *, .sw, .vh, .r-dot, .seg-scroll, .player, .gauge, .bars i'))
          bad.push('rogné ' + (el.className.baseVal ?? el.className) + ' ' + el.scrollWidth + '>' + el.clientWidth);
      }
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) {
        const tn = w.currentNode; if (!tn.textContent.trim()) continue; const el = tn.parentElement; if (el.closest('.vh, .seg-scroll')) continue;
        const rg = document.createRange(); rg.selectNodeContents(tn); const bb = rg.getBoundingClientRect(); if (!bb.width) continue;
        const box = el.closest('.card, .hero, .sheet, .dock, .cbar, .rail'); if (!box) continue;
        const bx = box.getBoundingClientRect();
        if (bb.right > bx.right + 1 || bb.left < bx.left - 1) bad.push('dépasse « ' + tn.textContent.trim().slice(0, 20) + ' » de ' + Math.round(Math.max(bb.right - bx.right, bx.left - bb.left)) + ' px');
      }
      const layer = document.querySelector('#layer .sheet');
      for (const e of document.querySelectorAll('button, a, input, select')) {
        const rr = e.getBoundingClientRect(); if (!rr.width || e.getAttribute('aria-disabled') === 'true' || e.disabled || e.closest('[inert]')) continue;
        if (layer && !layer.contains(e) && !e.closest('.dock')) continue;
        if (e.matches('.c-title, .t-name, .mr-t')) continue; /* zone élargie à 44 px par ::after ou par la ligne entière */
        if (innerWidth < 900 && (rr.width < 44 || rr.height < 44)) tiny.push((e.className.baseVal ?? e.className) + ' ' + Math.round(rr.width) + '×' + Math.round(rr.height));
      }
      return { bad, tiny };
    });
    if (r.bad.length) clip.push(`${w}/${t}/${n} : ${[...new Set(r.bad)].join(' | ')}`);
    if (r.tiny.length) small.push(`${w}/${t}/${n} : ${[...new Set(r.tiny)].join(' | ')}`);
    await close(p);
  }
  console.log(clip.length ? 'ROGNAGES :\n' + clip.join('\n') : `aucun texte rogné ni débordant (${screens.length} écrans, 360/390/430/1280 px)`);
  console.log(small.length ? 'CIBLES < 44 px :\n' + small.join('\n') : 'aucune cible tactile de moins de 44 px');

  /* ---- Premier écran ---- */
  p = await page(vp(390, 844), 'theme=sombre');
  console.log('C1 :', await ev(p, () => { const v = document.querySelector('h1').getBoundingClientRect(); const c = document.querySelectorAll('.todo')[1].querySelector('.acts').getBoundingClientRect(); return `verdict jusqu'à ${Math.round(v.bottom)} px, boutons du 2e élément jusqu'à ${Math.round(c.bottom)} px, dock à ${Math.round(document.querySelector('.dock').getBoundingClientRect().top)} px`; }));
  await close(p);

  /* ---- Parcours scripté : toutes les vues puis T1 à T6 ---- */
  p = await page(vp(390, 844), 'theme=sombre');
  const log = (...a) => console.log('  ', ...a);
  const v = () => ev(p, () => document.querySelector('h1').textContent.trim());
  const act = () => ev(p, () => { const a = document.activeElement; return a === document.body ? 'BODY' : (a.getAttribute('aria-label') || a.textContent.trim().slice(0, 30)); });
  for (const vv of ['taches', 'machines', 'resultats', 'plus']) { await p.click(`.dock [data-v="${vv}"]`); await p.waitForTimeout(120); }
  for (const vv of ['versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences']) { await p.click('.dock [data-v="plus"]'); await p.waitForTimeout(80); await p.click(`.cr-row[data-v="${vv}"]`); await p.waitForTimeout(80); }
  for (const vv of ['campagnes', 'calcul', 'suivi', 'studio', 'strategie']) { await ev(p, () => { location.hash = 'atelier'; }); await p.waitForTimeout(80); await p.click(`.cr-row[data-v="${vv}"]`); await p.waitForTimeout(80); }
  log('toutes les vues visitées par les contrôles visibles :', await v());
  await p.click('.dock [data-v="accueil"]'); await p.waitForTimeout(150);
  log('T1 verdict :', await v());
  await p.click('button.c-title[data-id="eval"]'); await p.waitForTimeout(450);
  log('T2 cause à l\'ouverture :', await ev(p, () => document.querySelector('.sheet .cause-fail').textContent));
  for (let i = 0; i < 14; i++) await p.keyboard.press('Tab');
  log('   Tab ×14 reste dans la feuille :', await ev(p, () => !!document.activeElement.closest('[role="dialog"]')));
  await p.click('.d-foot [data-a="retry"]'); await p.waitForTimeout(150); await p.keyboard.press('Escape'); await p.waitForTimeout(350);
  log('T2 après Relancer puis Échap :', await v(), '· focus sur', await act());
  await p.click('.h-acts [data-t="resume"]'); await p.waitForTimeout(450);
  log('T3 entraînement :', await ev(p, () => document.querySelector('.sheet .h-end').textContent + ' · ' + document.querySelector('.sheet .ring-n').textContent));
  await p.keyboard.press('Escape'); await p.waitForTimeout(350);
  await p.click('.dock [data-v="resultats"]'); await p.waitForTimeout(150); await p.click('.ev[data-id="r:prof"]'); await p.waitForTimeout(450);
  log('T3 résultat d\'éval (2 taps) :', await ev(p, () => document.querySelector('.sheet .ev-big').textContent.replace(/\s+/g, ' ').trim()));
  await p.keyboard.press('Escape'); await p.waitForTimeout(350);
  await p.click('.dock [data-v="machines"]'); await p.waitForTimeout(150);
  await p.click('.sw[data-id="cloud"]'); log('T4 pause de cloud-ovh-1 (1 tap) :', await ev(p, () => document.querySelector('.sw[data-id="cloud"]').getAttribute('aria-checked')), '· défaire :', await ev(p, () => !document.getElementById('toast-u').hidden));
  await p.click('#toast-u');
  await p.click('.sw[data-id="msi"]'); await p.waitForTimeout(400); log('T4 MSI occupée → confirmation :', await ev(p, () => document.getElementById('lt').textContent));
  await p.click('[data-a="do-pause-msi"]'); await p.waitForTimeout(200);
  await p.click('.add'); await p.waitForTimeout(400); await p.click('[data-a="add-next"]'); await p.waitForTimeout(200);
  log('T5 code d\'ajout (3 taps, 0 saisie) :', await ev(p, () => document.getElementById('add-code').textContent));
  await p.click('[data-a="add-done"]'); await p.waitForTimeout(200);
  await p.click('.dock [data-v="accueil"]'); await p.waitForTimeout(150);
  await ev(p, () => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300);
  const k = await p.locator('.slide-k').boundingBox(); const s = await p.locator('.slide').boundingBox();
  await p.mouse.move(k.x + 20, k.y + 20); await p.mouse.down(); await p.mouse.move(s.x + s.width - 10, k.y + 22, { steps: 12 }); await p.mouse.up(); await p.waitForTimeout(600);
  log('T6 glisser ouvre :', await ev(p, () => document.querySelector('[data-a="do-approve"]')?.textContent.trim()));
  await p.click('[data-a="do-approve"]'); await p.waitForTimeout(300);
  log('T6 après approbation :', await v());
  await p.click('.dock [data-v="taches"]'); await p.waitForTimeout(150); await p.click('.lead-btn'); await p.waitForTimeout(450);
  await p.click('[data-a="scen"][data-t="eval"]'); await p.click('[data-a="nt-create"]'); await p.waitForTimeout(300);
  log('Créer une tâche : tête de liste =', await ev(p, () => document.querySelector('.list .mr-t b').textContent));
  await p.click('.dock [data-v="plus"]'); await p.click('.logout'); await p.waitForTimeout(400); await p.click('[data-a="do-logout"]'); await p.waitForTimeout(200);
  await p.click('button[type=submit]'); log('Connexion vide :', await ev(p, () => document.querySelector('.f-err')?.textContent));
  await p.fill('#tok', 'lecture'); await p.click('button[type=submit]'); await p.waitForTimeout(200);
  log('Connexion « lecture » :', await ev(p, () => document.querySelector('.ro-tag')?.textContent + ' · Créer ' + (document.querySelector('.fab').disabled ? 'grisé' : 'actif') + ' · interrupteurs ' + (document.querySelector('.sw').disabled ? 'grisés' : 'actifs')));
  await close(p);
  /* Réparer le moteur depuis l'accueil (1 tap jusqu'à la confirmation), toucher la glissière en tactile, se déconnecter */
  { const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }); p = await ctx.newPage();
    p.on('pageerror', (e) => errors.push('tactile : ' + e.message)); await p.goto(base + '?theme=sombre'); await p.waitForTimeout(250);
    await p.tap('#todo-eval .fix'); await p.waitForTimeout(450);
    log('Moteur depuis l\'accueil (1 tap) :', await ev(p, () => document.getElementById('lt').textContent));
    await p.tap('[data-a="do-engine"]'); await p.waitForTimeout(5600);
    log('   après réparation :', await ev(p, () => document.querySelector('.step').textContent + ' · moteur ' + NC.S.engine.cloud));
    await p.tap('.sheet [data-a="close"]'); await p.waitForTimeout(400);
    await ev(p, () => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300);
    await p.tap('.slide-k'); await p.waitForTimeout(800);
    log('Toucher (sans glisser) le pouce, en tactile :', await ev(p, () => (NC.S.layer && NC.S.layer.k) || 'fermé'));
    await p.tap('.sheet [data-a="close"]'); await p.waitForTimeout(400);
    await p.tap('.avatar'); await p.waitForTimeout(450); await p.tap('.sheet .logout'); await p.waitForTimeout(450); await p.tap('[data-a="do-logout"]'); await p.waitForTimeout(300);
    log('Se déconnecter depuis le compte :', await ev(p, () => document.querySelector('h1').textContent));
    await ctx.close(); }
  p = await page(vp(390, 844), 'theme=sombre');
  log('surfaces floutées visibles :', await ev(p, () => [...document.querySelectorAll('*')].filter((e) => { const cs = getComputedStyle(e); return cs.backdropFilter && cs.backdropFilter !== 'none' && e.getBoundingClientRect().height && cs.opacity !== '0' && cs.display !== 'none'; }).length));
  await close(p);
  /* PC : clavier et rail */
  p = await page(vp(1280, 800), 'theme=sombre');
  for (const vv of ['taches', 'machines', 'resultats', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences', 'accueil']) { await p.click(`.rail [data-v="${vv}"]`); await p.waitForTimeout(80); }
  await p.keyboard.press('/'); await p.waitForTimeout(300); log('PC : « / » ouvre la recherche :', await ev(p, () => document.activeElement.id));
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  await p.keyboard.press('Control+k'); await p.waitForTimeout(300); log('PC : Ctrl K :', await ev(p, () => document.activeElement.id)); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  const gk = []; for (const [k, v] of [['t', 'taches'], ['m', 'machines'], ['r', 'resultats'], ['j', 'journaux'], ['v', 'versions'], ['i', 'pilotage'], ['d', 'diagnostics'], ['x', 'acces'], ['a', 'accueil']]) { await p.keyboard.press('g'); await p.keyboard.press(k); await p.waitForTimeout(150); gk.push(k + '→' + await ev(p, () => location.hash.slice(1))); }
  log('PC : g + lettre :', gk.join(' '));
  await p.keyboard.press('g'); await p.keyboard.press('p'); await p.waitForTimeout(150); log('   g p :', await ev(p, () => location.hash + ' · ' + NC.S.rtab));
  await p.keyboard.press('g'); await p.keyboard.press('e'); await p.waitForTimeout(150); log('   g e :', await ev(p, () => NC.S.sel));
  await p.keyboard.press('?'); await p.waitForTimeout(300); log('PC : ? :', await ev(p, () => document.getElementById('lt').textContent));
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  log('PC : focus du rail visible :', await ev(p, () => { const r = document.querySelector('.rail [data-v="taches"]'); r.focus(); return getComputedStyle(r).outlineStyle; }));
  await close(p);
  await b.close();
  console.log(errors.length ? 'ERREURS :\n' + errors.join('\n') : 'zéro erreur ni avertissement de console');
})();
