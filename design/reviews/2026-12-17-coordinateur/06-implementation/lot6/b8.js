const { open, go, ok } = require('./lib.js');
(async () => { const { b, p, errs } = await open({ w: 1280, h: 800, mobile: false });
  for (const [route, sel] of [['#/comparateur?t=evals', '#view a[href^="#/taches/"]'], ['#/modeles', '#view a[href^="#/taches/"]'], ['#/donnees', '#view a[href^="#/taches/"]']]) {
    await go(p, route, 1800); const n = await p.locator(sel).count(); if (!n) { console.log(route, 'aucun lien tâche'); continue; }
    await p.locator(sel).first().click(); await p.waitForTimeout(1000);
    ok('B8 ' + route + ' : fiche dans le volet, page conservée', (await p.locator('.drawer').count()) === 1 && (await p.evaluate(() => location.hash)) === route, await p.evaluate(() => location.hash));
    await p.keyboard.press('Escape'); await p.waitForTimeout(300); }
  await p.screenshot({ path: 'b8.png' }); console.log(errs); await b.close() })();
