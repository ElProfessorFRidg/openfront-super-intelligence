const { chromium } = require('playwright'); const fs = require('fs'); const U = process.env.OFSI_URL, T = process.env.OFSI_TOKEN; const sleep = ms => new Promise(r => setTimeout(r, ms));
const shots = process.env.OFSI_SHOTS || '.';
(async () => {
  const b = await chromium.launch(); const errs = []; const ctx = await b.newContext({ viewport: { width: 1360, height: 860 } }); const p = await ctx.newPage();
  p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !m.text().includes('401')) errs.push('CONSOLE ' + m.text()) });   // le 401 du test de mauvais jeton est attendu
  await p.goto(U); await p.fill('#tok', 'mauvais-jeton'); await p.click('#lf button[type=submit]'); await p.waitForFunction(() => document.getElementById('lerr').textContent.length > 0); console.log('bad token:', await p.innerText('#lerr'));
  await p.fill('#tok', T); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])');
  await p.waitForFunction(() => document.getElementById('fresh').textContent.includes('En direct'), null, { timeout: 10000 }); console.log('fresh:', await p.innerText('#fresh'));
  await p.waitForSelector('.pc'); console.log('machines on home:', await p.locator('.pc').count()); await p.screenshot({ path: shots + '/home.png' });
  await p.keyboard.press('g'); await p.keyboard.press('t'); await p.waitForSelector('table.t'); console.log('hash:', await p.evaluate(() => location.hash));
  await p.keyboard.press('g'); await p.keyboard.press('j'); await p.waitForSelector('#lr'); await sleep(800); fs.writeFileSync(process.env.OFSI_TRIGGER, '1');
  await p.waitForFunction(() => document.getElementById('lr').innerText.includes('Tâche échouée'), null, { timeout: 9000 }); console.log('live row ok'); await p.screenshot({ path: shots + '/logs.png' });
  await p.fill('#lq', 'boom'); await p.click('#lgf button[type=submit]'); await sleep(900); console.log('filtered:', await p.innerText('#lc'), await p.evaluate(() => location.hash));
  console.log('secret leaked:', (await p.innerText('#lr')).includes('SECRET'));
  await p.keyboard.press('Control+k'); await p.fill('.pal input', 'diagn'); await p.keyboard.press('Enter'); await p.waitForSelector('.chk', { timeout: 9000 }); console.log('diag items:', await p.locator('.chk').count());
  await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(900); await p.click('tr.rw >> nth=0'); await p.waitForSelector('.drawer'); await p.click('.drawer [data-tab=metrics]'); await p.waitForSelector('.drawer .chart svg', { timeout: 6000 });
  const bb = await p.locator('.drawer .chart svg').boundingBox(); await p.mouse.move(bb.x + bb.width * 0.6, bb.y + bb.height * 0.5); await sleep(300); console.log('tooltip:', await p.locator('.drawer .tip').innerText()); await p.screenshot({ path: shots + '/drawer.png' });
  await p.keyboard.press('Escape'); await sleep(300); console.log('drawer closed:', await p.locator('.drawer').count());
  await p.evaluate(() => location.hash = '#/admin'); await sleep(800); console.log('admin tabs:', await p.locator('#at button').count());
  await p.click('#th'); console.log('theme:', await p.evaluate(() => document.documentElement.dataset.theme)); await p.screenshot({ path: shots + '/light.png' });
  console.log('sw:', await p.evaluate(() => navigator.serviceWorker.getRegistration().then(r => !!r))); console.log('manifest:', await p.evaluate(() => !!document.querySelector('link[rel=manifest]')));
  await ctx.setOffline(true); await sleep(1500); console.log('offline:', await p.locator('#banner').isVisible(), '|', await p.innerText('#fresh')); await ctx.setOffline(false);
  const m = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 2 }); const mp = await m.newPage(); await mp.goto(U); await mp.fill('#tok', T); await mp.click('#lf button[type=submit]'); await mp.waitForSelector('#app:not([hidden])'); await sleep(1800);
  console.log('hscroll:', await mp.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)); console.log('tabbar visible:', await mp.locator('#tabbar').isVisible()); await mp.screenshot({ path: shots + '/mobile.png' });
  const r = await b.newContext(); const rp = await r.newPage(); await rp.goto(U); await rp.fill('#tok', process.env.OFSI_READ); await rp.click('#lf button[type=submit]'); await rp.waitForSelector('#app:not([hidden])'); await sleep(1200); await rp.evaluate(() => location.hash = '#/taches'); await sleep(800);
  console.log('read-only create button visible:', await rp.locator('#nt').isVisible());
  console.log('js errors:', JSON.stringify(errs)); await b.close(); if (errs.length) process.exit(2);
})().catch(e => { console.error('FAIL', e.message); process.exit(1) });
