const { chromium, sleep, fresh, Sess } = require('./lib'); const PORT = 8797;
const R = (n, v) => console.log(n, ':', v);
(async () => { const b = await chromium.launch(); await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: 1280, h: 800 });
  const open = async () => { await p.keyboard.press('Control+k'); await p.waitForSelector('.pal #pq'); await sleep(900) };
  await open(); await p.fill('#pq', 'Relancer'); await sleep(300); await p.keyboard.press('Enter'); await sleep(2500);
  await open(); await p.fill('#pq', 'it5 lot 3'); await sleep(400); await p.keyboard.press('Enter'); await sleep(2000); R('hash', await p.evaluate(() => location.hash)); R('drawer', await p.locator('.drawer').count()); R('h2', await p.locator('.drawer h2').allInnerTexts()); await p.keyboard.press('Escape'); await sleep(500);
  await open(); await p.fill('#pq', 'Relancer'); await sleep(300); R('relancer encore proposé', (await p.locator('.pal li').allInnerTexts()).join('|')); await p.keyboard.press('Enter'); await sleep(1500); R('toast', await p.locator('.toast').allInnerTexts()); R('errs', JSON.stringify([S.errs, S.fails])); R('statut tâche', JSON.stringify((await S.api('/api/v1/tasks?status=failed')).length));
  await S.go('#/accueil'); await open(); await p.fill('#pq', 'Mettre en pause MSI'); await sleep(300); await p.keyboard.press('Enter'); await sleep(1000); R('dlg', (await p.locator('.dlg').innerText()).replace(/\s+/g, ' ')); await p.screenshot({ path: 'shots/s2-pause-msi.png' });
  await b.close(); })();
