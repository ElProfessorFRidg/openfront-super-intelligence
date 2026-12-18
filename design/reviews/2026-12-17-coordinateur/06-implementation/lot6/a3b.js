const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  console.log(await p.locator('#ht').innerText().then(t => t.replace(/\n+/g, ' | ')));
  const btn = p.locator('[data-do=fix-engine]'); console.log('boutons:', await btn.allInnerTexts());
  ok('A3 bouton Réparer le moteur de PC salon sur la carte d’échec', (await btn.count()) >= 1 && (await btn.first().innerText()).includes('Réparer le moteur de PC salon'));
  await p.screenshot({ path: 'a3-accueil-moteur.png' });
  await btn.first().click(); await p.waitForTimeout(600); const t = await p.locator('.dlg').innerText(); ok('A3 ouvre la confirmation de réparation de machines.js', /Installer le moteur de PC salon|Réparer le moteur de PC salon|Réinstaller/.test(t), t.replace(/\n/g, ' | '));
  await p.screenshot({ path: 'a3-confirm.png' });
  await p.click('.dlg button:has-text("Garder")'); await p.waitForTimeout(300);
  const S = await api(p, '/api/v1/status'); ok('A3 Garder sans effet (pas de demande)', !S.workers.find(w => w.name === 'PC salon').runtime_job);
  // lecture seule : pas de bouton
  console.log('erreurs:', JSON.stringify(errs)); done(); await b.close();
})();
