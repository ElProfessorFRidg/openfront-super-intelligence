const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  const S0 = await api(p, '/api/v1/status'); console.log(S0.workers.map(w => [w.name, w.online, w.paused, !!w.task]).join(' | '));
  // A1 : pause d'une machine libre depuis l'accueil
  await go(p, '#/accueil');
  const free = S0.workers.find(w => w.online && !w.paused && !w.task), busy = S0.workers.find(w => w.online && !w.paused && w.task);
  console.log('libre:', free?.name, 'occupée:', busy?.name);
  if (free) {
    await p.click(`[data-machine="${free.id}"] [data-act=pc-sw]`); await p.waitForTimeout(500);
    ok('A1 libre : aucune boîte de dialogue', (await p.locator('.dlg').count()) === 0);
    ok('A1 libre : message avec Annuler', (await p.locator('.toast .toast-act').count()) === 1, await p.locator('.toast').innerText());
    let S = await api(p, '/api/v1/status'); ok('A1 libre : effet serveur (pause)', S.workers.find(w => w.id === free.id).paused === true);
    await p.click('.toast .toast-act'); await p.waitForTimeout(700); S = await api(p, '/api/v1/status'); ok('A1 libre : Annuler reprend', S.workers.find(w => w.id === free.id).paused === false);
  }
  if (busy) {
    await p.click(`[data-machine="${busy.id}"] [data-act=pc-sw]`); await p.waitForTimeout(500);
    const t = await p.locator('.dlg').innerText().catch(() => ''); ok('A1 occupée : confirmation qui nomme la tâche et l’avancement', /\d+\/\d+/.test(t) && t.includes(busy.task.name || ''), t.replace(/\n/g, ' / '));
    await p.click('.dlg [data-no], .dlg button:has-text("Garder")'); await p.waitForTimeout(300);
    let S = await api(p, '/api/v1/status'); ok('A1 occupée : Garder sans effet', !S.workers.find(w => w.id === busy.id).paused);
  }
  // A1 depuis la liste Machines
  await go(p, '#/machines');
  if (free) { await p.click(`[data-machine="${free.id}"] [data-act=pc-sw]`); await p.waitForTimeout(500); ok('A1 liste : sans confirmation + Annuler', (await p.locator('.dlg').count()) === 0 && (await p.locator('.toast .toast-act').count()) === 1); await p.click('.toast .toast-act'); await p.waitForTimeout(600) }
  // A1 depuis la fiche + recherche
  await p.keyboard.press('Control+k'); await p.waitForTimeout(400); await p.screenshot({ path: 'a-recherche.png' }); console.log(await p.locator('.pal').innerText().then(t => t.replace(/\n/g, ' | ').slice(0, 300)));
  console.log('erreurs:', JSON.stringify(errs)); done(); await b.close();
})();
