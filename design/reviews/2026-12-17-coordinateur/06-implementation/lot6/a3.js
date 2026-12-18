const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  const F = await api(p, '/api/v1/tasks?status=failed&limit=50'); console.log(F.map(t => [t.name, t.lease_worker, t.finished && Math.round((Date.now()/1000 - t.finished)/3600) + 'h', (t.reason||'').slice(0,60)].join(' ; ')).join('\n'));
  const S = await api(p, '/api/v1/status'); console.log(S.workers.map(w => [w.id, w.name, w.hw?.engine, JSON.stringify(w.runtime_job||null).slice(0,80)].join(' ; ')).join('\n'));
  console.log(await p.locator('#ht').innerText().then(t => t.replace(/\n+/g, ' | ')));
  await p.screenshot({ path: 'a3-accueil.png', fullPage: true });
  console.log('fix buttons:', await p.locator('[data-do=fix-engine]').allInnerTexts());
  console.log('erreurs:', JSON.stringify(errs)); await b.close();
})();
