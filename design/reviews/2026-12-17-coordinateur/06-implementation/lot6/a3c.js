const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  console.log(await p.locator('#hr').innerText().then(t => t.replace(/\n+/g, ' | ')));
  const btn = p.locator('#hr [data-do=fix-engine]'); console.log(await btn.allInnerTexts());
  ok('A3 ligne « en file » : réparer le moteur', await btn.count() === 1 && (await btn.innerText()).includes('cloud-ovh-1'));
  await p.locator('#hr').scrollIntoViewIfNeeded(); await p.screenshot({ path: 'a3-file.png' });
  console.log('erreurs:', JSON.stringify(errs)); done(); await b.close();
})();
