// Replay : captures et vérifications au doigt (390 px) et à la souris (1280 px)
const { chromium } = require('playwright'); const fs = require('fs');
const OUT = process.argv[2] || 'shots/replay', U = 'http://127.0.0.1:8804', TOK = 'admin-token-0123456789abcdef'; fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms)); const res = {}, errors = [];
(async () => {
  const b = await chromium.launch();
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm', colorScheme: theme });
    const p = await ctx.newPage(); p.on('pageerror', e => errors.push(e.message)); p.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 160)) });
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, theme);
    await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(800);
    await p.evaluate(() => location.hash = '#/arene'); await p.waitForSelector('#tl svg'); await sleep(500);
    const opt = await p.locator('#at option', { hasText: 'Replay A/B' }).getAttribute('value'); await p.selectOption('#at', opt); await p.waitForSelector('canvas.rpc'); await sleep(1200);
    const k = `${tag}-${theme}`;
    res[k] = { overflow: await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), small: await p.evaluate(() => [...document.querySelectorAll('#rp button, #rp input, #rp select')].filter(e => e.getBoundingClientRect().height < 43.5).map(e => e.id || e.className)) };
    await p.locator('#rp').scrollIntoViewIfNeeded(); await sleep(300); await p.screenshot({ path: `${OUT}/${k}-replay.png` });
    await p.screenshot({ path: `${OUT}/${k}-replay-full.png`, fullPage: true });
    if (tag === 'm' && theme === 'dark') { // doigt : appui = lit la case, pincer/zoom bouton, curseur
      const box = await p.locator('canvas.rpc >> nth=0').boundingBox();
      await p.touchscreen.tap(box.x + box.width * .5, box.y + box.height * .5); await sleep(300);
      res[k].tapTip = await p.evaluate(() => document.querySelector('.rpt')?.textContent || '');
      await p.click('#rzi'); await p.click('#rzi'); await sleep(200); res[k].zoomed = await p.evaluate(() => document.querySelector('canvas.rpc').classList.contains('zoomed'));
      await p.click('#rz0'); res[k].unzoomed = await p.evaluate(() => !document.querySelector('canvas.rpc').classList.contains('zoomed'));
      const rb = await p.locator('#rps').boundingBox(); await p.touchscreen.tap(rb.x + rb.width * .8, rb.y + rb.height / 2); await sleep(500); res[k].slider = await p.inputValue('#rps');
      await p.click('#rpp'); await sleep(1500); await p.click('#rpp'); res[k].play = await p.inputValue('#rps');
    }
    await ctx.close();
  }
  console.log(JSON.stringify({ res, errors }, null, 1)); await b.close();
})();
