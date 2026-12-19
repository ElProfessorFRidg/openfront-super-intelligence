// Vérifications ciblées complémentaires (cycle 2)
const { chromium, open, logger, OUT, path } = require('./lib');
const log = logger('cycle2b.log');
(async () => {
  const b = await chromium.launch();
  let p;
  const st = () => p.evaluate(() => ({ toast: document.getElementById('toast-m').textContent, layer: NC.S.layer && NC.S.layer.k, todos: NC.todos() }));
  const sheet = () => p.evaluate(() => { const s = document.querySelector('#layer .sheet'); return s ? s.innerText.replace(/\n+/g, ' | ').slice(0, 400) : '(aucune)'; });
  // 1. fin de réparation : Fermer, accueil
  p = await open(b, { qs: 'theme=sombre' });
  await p.locator('#todo-eval .fix').tap(); await p.waitForTimeout(450); await p.locator('#layer [data-a="do-engine"]').tap(); await p.waitForTimeout(5500);
  const fb = await p.locator('#layer [data-a="close"]').evaluateAll((els) => els.map((e) => { const r = e.getBoundingClientRect(); return `${e.innerText || e.getAttribute('aria-label')} ${Math.round(r.top)}-${Math.round(r.bottom)} cls=${e.className}`; }));
  log('1. boutons Fermer dans le suivi :', fb);
  await p.locator('#layer .foot-2 [data-a="close"]').tap({ timeout: 5000 }).catch((e) => log('   tap échoue :', e.message.split('\n')[0]));
  await p.waitForTimeout(500);
  log('   après fermeture :', await st(), await p.evaluate(() => ({ fix: (document.querySelector('#todo-eval .fix') || {}).innerText || 'absent', file: (document.querySelector('.qrow') || {}).innerText, carte: (document.querySelector('#todo-eval') || {}).innerText })));
  await p.screenshot({ path: path.join(OUT, 'c2b-accueil-apres-reparation.png') });
  await p.context().close();
  // 1b. pendant que l'installation tourne, re-render (une autre action) : le suivi survit-il ?
  // 2. Réparer le moteur de MSI occupée : que devient PPO ?
  p = await open(b, { qs: 'theme=sombre' });
  await p.evaluate(() => NC.openLayer({ k: 'engine', id: 'msi' })); await p.waitForTimeout(400);
  log('2. confirmation MSI occupée :', await sheet());
  await p.locator('#layer [data-a="do-engine"]').tap(); await p.waitForTimeout(500);
  log('   après : MSI', await p.evaluate(() => [NC.S.m.msi, NC.S.ppo, NC.S.engine.msi]));
  await p.context().close();
  // 3. versions en essai seul
  p = await open(b, { qs: 'theme=sombre', hash: 'machines' });
  await p.locator('[data-a="open"][data-id="m:cloud"]').first().tap(); await p.waitForTimeout(500);
  await p.locator('#layer [data-a="canary"]').tap(); await p.waitForTimeout(450); log('3. canari →', await sheet());
  await p.locator('#layer [data-a="do-canary"]').tap(); await p.waitForTimeout(450); log('   →', await st());
  await p.context().close();
  // 4. #auauto
  p = await open(b, { qs: 'theme=sombre', hash: 'machines' });
  log('4. #auauto html :', await p.evaluate(() => document.getElementById('auauto').outerHTML.slice(0, 400)));
  const sw = p.locator('#auauto [role=switch], #auauto button').first();
  log('   avant', await sw.getAttribute('aria-checked')); await sw.tap(); await p.waitForTimeout(400); log('   après', await p.locator('#auauto [role=switch], #auauto button').first().getAttribute('aria-checked'), (await st()).toast);
  await p.context().close();
  // 5. Atelier : vrais boutons
  for (const v of ['campagnes', 'calcul', 'studio', 'strategie']) {
    p = await open(b, { qs: 'theme=sombre', hash: v });
    const ks = await p.evaluate(() => [...document.querySelectorAll('.m-main [data-a]:not(.search)')].map((x) => `${x.dataset.a}:${x.dataset.k || x.dataset.t || ''}:${x.innerText.trim().slice(0, 25)}`));
    log(`5. ${v} :`, ks);
    const l = p.locator('.m-main [data-a="layer"]:not(.search):not(.avatar)').first();
    if (await l.count()) { await l.tap(); await p.waitForTimeout(450); log('   feuille :', await sheet()); await p.screenshot({ path: path.join(OUT, `c2b-atelier-${v}.png`) });
      const go = p.locator('#layer [data-a="do-atelier"], #layer [data-a="sim-run"]').first(); if (await go.count()) { await go.tap(); await p.waitForTimeout(400); log('   valider →', await st(), (await sheet()).slice(0, 120)); } }
    if (v === 'studio') { for (const t of ['lignage', 'actions', 'pipelines', 'qualite', 'export']) { const s = p.locator(`[data-a="stab"][data-t^="${t.slice(0, 4)}"]`).first(); if (await s.count()) { await s.tap(); await p.waitForTimeout(250); log(`   studio ${t} :`, (await p.evaluate(() => document.querySelector('.m-main').innerText.replace(/\n+/g, ' | '))).slice(-220)); } } }
    await p.context().close();
  }
  // 6. Journal : Pause du direct
  p = await open(b, { qs: 'theme=sombre', hash: 'journaux' });
  const lv = p.locator('[data-a="log-live"]'); log('6. avant :', await lv.innerText()); await lv.tap(); await p.waitForTimeout(300); log('   après :', await p.locator('[data-a="log-live"]').innerText(), 'mention :', await p.evaluate(() => (document.querySelector('.m-main').innerText.match(/direct[^\n]*/gi) || [])));
  const sel = p.locator('.m-main select').nth(2); await sel.selectOption({ index: 1 }); await p.waitForTimeout(300); log('   filtre machine MSI →', await p.evaluate(() => document.querySelectorAll('#log-list li').length), 'lignes');
  await p.context().close();
  // 7. Rail au clavier : style du conteneur focalisé
  p = await open(b, { w: 1280, h: 800, mobile: false, qs: 'theme=sombre' });
  for (let i = 0; i < 80; i++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => document.activeElement.classList.contains('rail'))) break; }
  log('7. rail focalisé :', await p.evaluate(() => { const e = document.activeElement, c = getComputedStyle(e); return { cls: e.className, tabindex: e.getAttribute('tabindex'), outline: c.outline, shadow: c.boxShadow.slice(0, 80), fv: e.matches(':focus-visible') }; }));
  await p.screenshot({ path: path.join(OUT, 'c2b-d-rail-focus.png') });
  await p.context().close();
  // 8. Hors ligne : contraste visuel des interrupteurs + capture
  p = await open(b, { qs: 'theme=clair&etat=horsligne', hash: 'machines' }); await p.screenshot({ path: path.join(OUT, 'c2b-horsligne-machines-clair.png') }); await p.context().close();
  await b.close();
})().catch((e) => { log('ERREUR', e.stack); process.exit(1); });
