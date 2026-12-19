const { chromium, sleep, fresh, Sess } = require('./lib'); const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
const flat = t => t.replace(/\s+/g, ' ');
(async () => { const b = await chromium.launch();
  for (const W of [390, 1280]) { await fresh(8799); const S = new Sess(b, 8799); const p = await S.open({ w: W, h: W < 700 ? 844 : 800 }); const m = W < 700;
    R(W + ' accueil PC salon', flat(await p.locator('.todo[data-key^="worker_offline"]').innerText())); R(W + ' accueil tuile PC salon', flat(await p.locator('[data-machine]').filter({ hasText: 'PC salon' }).first().innerText().catch(() => 'absente')));
    await S.go('#/machines'); await p.screenshot({ path: `shots/d4-${W}-machines.png` }); R(W + ' machines', flat(await p.locator('#view').innerText()).slice(0, 700));
    const t = p.locator('#view [data-machine]').filter({ hasText: 'PC salon' }).first(); R(W + ' tuile PC salon', flat(await t.innerText()));
    await t.click(); await p.waitForSelector('.drawer'); await sleep(800); R(W + ' fiche PC salon', flat(await p.locator('.drawer').innerText()).slice(0, 900)); await p.screenshot({ path: `shots/d4-${W}-fiche.png` });
    R(W + ' errs', JSON.stringify([S.errs, S.fails])); await S.ctx.close(); }
  // moteur en panne : machine en ligne sans moteur
  await fresh(8799, 'design/reviews/2026-12-17-coordinateur/06-implementation/lot6/seed_engine.py'); const S = new Sess(b, 8799); const p = await S.open({ w: 390 });
  R('E accueil', JSON.stringify(await S.cardTitles())); await S.go('#/machines'); R('E machines', flat(await p.locator('#view').innerText()).slice(0, 900));
  const t = p.locator('#view [data-machine]').filter({ hasText: 'cloud-ovh-1' }).first(); R('E tuile cloud', flat(await t.innerText())); await t.click(); await p.waitForSelector('.drawer'); await sleep(800); R('E fiche cloud avant', flat(await p.locator('.drawer').innerText()).slice(0, 700)); await p.screenshot({ path: 'shots/d4-E-fiche-avant.png' });
  const ib = p.locator('.drawer button:has-text("Installer le moteur")'); R('E bouton installer', await ib.count());
  if (await ib.count()) { await ib.first().click(); await sleep(800); R('E dlg', flat(await p.locator('.dlg').innerText().catch(() => 'aucun'))); const y = p.locator('.dlg [data-yes], .dlg button.pri, .dlg button[type=submit]').last(); if (await y.count()) { await y.click(); await sleep(2500) } await p.screenshot({ path: 'shots/d4-E-fiche-apres.png' }); R('E fiche cloud après', flat(await p.locator('.drawer').innerText()).slice(0, 900)); }
  await p.keyboard.press('Escape'); await sleep(500); await S.go('#/accueil', 3000); R('E accueil après', JSON.stringify(await S.cardTitles())); await p.screenshot({ path: 'shots/d4-E-accueil-apres.png' }); await S.go('#/machines', 2000); R('E tuile après', flat(await p.locator('#view [data-machine]').filter({ hasText: 'cloud-ovh-1' }).first().innerText())); await p.screenshot({ path: 'shots/d4-E-machines-apres.png' });
  R('E errs', JSON.stringify([S.errs, S.fails])); await S.ctx.close();
  require('fs').writeFileSync('mesures/d4.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
