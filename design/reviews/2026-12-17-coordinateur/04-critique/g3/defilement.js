// Défilement vertical tactile (Input.dispatchTouchEvent) : témoin, puis départ sur la glissière.
const { chromium, open, logger } = require('./lib');
const log = logger('defilement.log');
(async () => {
  const b = await chromium.launch();
  for (const [lab, sel] of [['témoin : statut de la carte Version', '#todo-version .c-st'], ['départ sur le pouce', '.slide-k'], ['départ sur la piste', '.slide-l'], ['témoin : carte échec', '#todo-eval .cause']]) {
    const p = await open(b, { qs: 'theme=sombre' });
    await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300);
    const cdp = await p.context().newCDPSession(p);
    const bb = await p.locator(sel).boundingBox(); const x = bb.x + Math.min(20, bb.width / 2), y = bb.y + bb.height / 2; const y0 = await p.evaluate(() => scrollY);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
    for (let i = 1; i <= 15; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + (i % 2), y: y - i * 14 }] }); await p.waitForTimeout(16); }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await p.waitForTimeout(600);
    log(`${lab} : scrollY ${Math.round(y0)} → ${Math.round(await p.evaluate(() => scrollY))} ; couche ${await p.evaluate(() => NC.S.layer && NC.S.layer.k)} ; pouce ${await p.evaluate(() => document.querySelector('.slide-k').style.transform || 'au repos')}`);
    await p.context().close();
  }
  await b.close();
})();
