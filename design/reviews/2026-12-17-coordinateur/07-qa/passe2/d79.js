const { chromium, sleep, fresh, Sess, sqlpy } = require('./lib'); const PORT = 8795; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) }; const flat = t => t.replace(/\s+/g, ' ');
(async () => { const b = await chromium.launch();
  // D7 : bandeau hors ligne 0 / 1 / 2 échecs
  for (const n of [1, 0, 2]) { await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: 390 });
    if (n === 0) { await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(2000) }
    if (n === 2) { sqlpy(PORT, `c.execute("UPDATE tasks SET status='failed', reason='x', finished=?, attention=1 WHERE name='Éval it5 lot 1'",(now,))`) }
    await sleep(n === 2 ? 7000 : 6500); await S.ctx.setOffline(true); await sleep(2500); R('D7 bandeau ' + n + ' échec(s)', flat(await p.locator('#banner').innerText().catch(() => 'absent')) + ' | verdict ' + flat(await p.locator('.verdict').first().innerText()));
    if (n === 1) await p.screenshot({ path: 'shots/d7-offline-390.png' }); await S.ctx.close(); }
  // D9 : le fond ferme les confirmations, pas les formulaires
  const tap = async (p, W) => { await p.mouse.click(W < 700 ? 195 : 60, W < 700 ? 40 : 400); await sleep(500) };
  for (const W of [390, 1280]) { const H = W < 700 ? 844 : 800; await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: W, h: H }); const vs = async () => JSON.stringify([(await S.api('/api/v1/versions')).map(v => v.status), (await S.api('/api/v1/status')).workers.map(w => w.paused)]); const v0 = await vs();
    const chk = async (name, expectClose) => { const open = await p.locator('.dlg').count(); await tap(p, W); const after = await p.locator('.dlg').count(); R(`D9 ${W} ${name}`, `ouvert ${open} -> après fond ${after} (attendu ${expectClose ? 'fermé' : 'ouvert'}) ; données ${await vs() === v0 ? 'inchangées' : 'MODIFIÉES'}`); if (after) { await p.keyboard.press('Escape'); await sleep(400) } };
    // approbation
    await p.locator('.todo [data-slide] .slide-k').scrollIntoViewIfNeeded(); await p.locator('.todo [data-slide] .slide-k').click(); await p.waitForSelector('.dlg [data-yes]'); await sleep(300); await chk('approbation', true);
    // tout classer
    await p.evaluate(() => scrollTo(0, 0)); await p.click('[data-do=todo-menu]'); await p.click('.menu >> text=Tout classer'); await p.waitForSelector('.dlg'); await sleep(300); await chk('tout classer', true); R('D9 ' + W + ' éléments après', await S.vN());
    // pause machine occupée
    const busy = (await S.api('/api/v1/status')).workers.find(w => w.task).id; await S.go('#/machines', 1200); await p.locator(`[data-machine="${busy}"] [data-act=pc-sw]`).click(); await p.waitForSelector('.dlg'); await sleep(300); await chk('pause occupée', true);
    // révocation version
    await S.go('#/versions', 1200); await p.locator('button:has-text("Révoquer")').first().click(); await p.waitForSelector('.dlg'); await sleep(300); await chk('révocation', true);
    // formulaires
    await S.go('#/taches', 1000); await p.locator('#nt').click(); await p.waitForSelector('.dlg,.drawer'); await sleep(500); const isDlg = await p.locator('.dlg').count(); await tap(p, W); R(`D9 ${W} création de tâche`, `${isDlg ? 'dlg' : 'drawer'} -> après fond: dlg ${await p.locator('.dlg').count()} drawer ${await p.locator('.drawer').count()} (attendu : ouvert)`); await p.keyboard.press('Escape'); await sleep(500);
    await S.go('#/machines', 1000); await p.locator('text=Ajouter un ordinateur').first().click(); await p.waitForSelector('.dlg'); await sleep(500); await tap(p, W); R(`D9 ${W} ajout d'ordinateur`, `dlg après fond ${await p.locator('.dlg').count()} (attendu : ouvert)`); await p.keyboard.press('Escape'); await sleep(400);
    // tiroir : le fond ferme
    await S.go('#/taches', 1000); await p.locator('#view [data-id], #view .row, #view li').filter({ hasText: 'Éval it5 lot 1' }).first().click().catch(() => { }); await sleep(900); const dr = await p.locator('.drawer').count(); if (dr) { await tap(p, W); R(`D9 ${W} tiroir de tâche`, `ouvert ${dr} -> ${await p.locator('.drawer').count()} après fond`) }
    R('D9 ' + W + ' errs', JSON.stringify([S.errs, S.fails])); await S.ctx.close(); }
  require('fs').writeFileSync('mesures/d79.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
