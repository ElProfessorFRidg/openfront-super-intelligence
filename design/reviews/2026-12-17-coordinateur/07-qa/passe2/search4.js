const { chromium, sleep, fresh, Sess } = require('./lib'); const PORT = 8797;
const R = (n, v) => console.log(n, ':', v);
(async () => { const b = await chromium.launch(); await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: 390, h: 844 });
  await p.locator('#pal').tap(); await p.waitForSelector('.pal #pq'); await sleep(900); await p.fill('#pq', 'it5 lot 3'); await sleep(300); const t0 = Date.now(); await p.keyboard.press('Enter'); await p.waitForSelector('.drawer h2'); R('drawer ms', Date.now() - t0); await p.keyboard.press('Escape'); await sleep(500);
  await p.locator('#pal').tap(); await p.waitForSelector('.pal #pq'); await sleep(900); await p.fill('#pq', 'Mettre en pause MSI'); await sleep(300); await p.keyboard.press('Enter'); await sleep(1000); R('dlg', (await p.locator('.dlg').innerText()).replace(/\s+/g, ' ')); await p.screenshot({ path: 'shots/s2-390-pause-msi-palette.png' });
  await b.close(); })();
