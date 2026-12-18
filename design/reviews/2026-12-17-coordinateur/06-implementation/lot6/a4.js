const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  const st = async () => (await api(p, '/api/v1/status')).versions.map(v => v.status).join(',');
  const before = await st();
  await p.click('.todo [data-slide] .slide-k'); await p.waitForTimeout(700);
  const t = await p.locator('.dlg').innerText(); ok('A4 la glissière ouvre la fiche (empreinte, essai, conséquence)', /Approuver/.test(t) && /Empreinte/.test(t) && /Toutes les machines/.test(t), t.replace(/\n+/g, ' | ').slice(0, 200));
  ok('A4 rien approuvé tant que la fiche n’est pas confirmée', (await st()) === before);
  await p.screenshot({ path: 'a4-fiche.png' });
  await p.click('.dlg [data-no]'); await p.waitForTimeout(400); ok('A4 Fermer : sans effet', (await st()) === before && (await p.locator('.dlg').count()) === 0);
  await p.click('.todo [data-slide] .slide-k'); await p.waitForTimeout(500); await p.click('.dlg [data-yes]'); await p.waitForTimeout(1200);
  ok('A4 confirmer : version approuvée côté serveur', (await st()).split(',').every(s => s === 'approved'), await st());
  ok('A4 la carte disparaît de l’accueil', (await p.locator('.todo [data-slide]').count()) === 0);
  console.log('erreurs:', JSON.stringify(errs)); done(); await b.close();
})();
