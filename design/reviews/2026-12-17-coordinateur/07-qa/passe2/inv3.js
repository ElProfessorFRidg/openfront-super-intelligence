const { chromium, sleep, fresh, Sess } = require('./lib'); const PORT = 8792; const fl = t => t.replace(/\n+/g, ' ¦ ');
(async () => { const b = await chromium.launch(); await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: 1280, h: 800 });
  for (const st of ['running', 'succeeded', 'ready']) { const l = await S.api('/api/v1/tasks?status=' + st + '&limit=3'); if (!l[0]) continue; await S.go('#/taches/' + l[0].id, 1400); console.log('FICHE', st, '=>', fl(await p.locator('.drawer').innerText()).slice(-260)); const m = p.locator('.drawer [aria-label="Autres actions"]'); if (await m.count()) { await m.first().click(); await sleep(500); console.log('  MENU', st, '=>', fl(await p.locator('.menu').innerText())); await p.keyboard.press('Escape'); await sleep(300) } else console.log('  (pas de menu Autres actions)'); await p.keyboard.press('Escape'); await sleep(400) }
  await S.go('#/accueil', 1500); await p.locator('.todo[data-key^="task:"] [data-do=more]').click(); await sleep(400); console.log('MENU CARTE ECHEC', fl(await p.locator('.menu').innerText())); await p.keyboard.press('Escape'); await sleep(300);
  await p.locator('.todo[data-key^="worker_offline"] [data-do=more]').click(); await sleep(400); console.log('MENU CARTE MACHINE', fl(await p.locator('.menu').innerText())); await p.keyboard.press('Escape'); await sleep(300);
  await p.click('#acct'); await sleep(400); console.log('MENU COMPTE', fl(await p.locator('.menu').innerText())); await p.keyboard.press('Escape');
  await S.go('#/plus', 1000); console.log('PLUS', fl(await p.locator('#view').innerText()).slice(0, 700));
  await S.go('#/admin', 1000); console.log('ADMIN', fl(await p.locator('#view').innerText()).slice(0, 700));
  await S.go('#/pilotage', 1000); console.log('PILOTAGE', fl(await p.locator('#view').innerText()).slice(0, 500));
  await b.close(); })().catch(e => { console.log('FATAL', e.message.split('\n')[0]); process.exit(1) });
