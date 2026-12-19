// Vérification ciblée de la glissière : toucher simple, défilement vertical (avec témoin), souris.
const { chromium, open, logger } = require('./lib');
const log = logger('glissiere.log');
(async () => {
  const b = await chromium.launch();
  let p = await open(b, { qs: 'theme=sombre' });
  await p.evaluate(() => { window.__L = []; const o = NC.openLayer; NC.openLayer = function (L, e) { __L.push('open:' + L.k); return o.apply(this, arguments); }; document.addEventListener('click', (e) => __L.push('click:' + (e.target.className && e.target.className.baseVal === undefined ? e.target.className : e.target.tagName)), true); });
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(200);
  await p.locator('.slide-k').tap(); await p.waitForTimeout(700);
  log('Toucher simple du pouce (Playwright tap) : événements', await p.evaluate(() => __L), 'couche finale', await p.evaluate(() => NC.S.layer && NC.S.layer.k));
  // NB : openLayer interne n'est pas NC.openLayer (closure) : on observe la classe has-layer
  await p.context().close();
  p = await open(b, { qs: 'theme=sombre' });
  await p.evaluate(() => { window.__H = []; new MutationObserver(() => __H.push(document.body.classList.contains('has-layer') ? 'layer' : 'none')).observe(document.body, { attributes: true }); document.addEventListener('click', (e) => __H.push('click:' + (e.target.closest('[data-a]') ? e.target.closest('[data-a]').dataset.a : e.target.className)), true); });
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await p.waitForTimeout(200);
  await p.locator('.slide-k').tap(); await p.waitForTimeout(700);
  log('Séquence has-layer/click :', await p.evaluate(() => __H));
  // Défilement vertical : témoin sur une carte, puis départ sur le pouce, puis départ sur la piste
  const cdp = await p.context().newCDPSession(p);
  for (const [lab, sel] of [['témoin : texte de la carte Version', '#todo-version .c-st'], ['départ sur le pouce', '.slide-k'], ['départ sur la piste', '.slide-l']]) {
    await p.evaluate(() => { scrollTo(0, 0); document.getElementById('todo-version').scrollIntoView({ block: 'center' }); }); await p.waitForTimeout(300);
    const bb = await p.locator(sel).boundingBox(); const y0 = await p.evaluate(() => scrollY);
    await cdp.send('Input.synthesizeScrollGesture', { x: Math.round(bb.x + Math.min(24, bb.width / 2)), y: Math.round(bb.y + bb.height / 2), yDistance: -200, gestureSourceType: 'touch', speed: 600 });
    await p.waitForTimeout(500);
    log(`Défilement ${lab} : scrollY ${y0} → ${await p.evaluate(() => scrollY)} ; couche ${await p.evaluate(() => NC.S.layer && NC.S.layer.k)}`);
  }
  await p.context().close();
  // Souris (PC)
  p = await open(b, { w: 1280, h: 800, mobile: false, qs: 'theme=sombre' });
  await p.locator('.slide-k').click(); await p.waitForTimeout(500);
  log('PC : clic sur le pouce → couche', await p.evaluate(() => NC.S.layer && NC.S.layer.k));
  await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  const k = await p.locator('.slide-k').boundingBox(), s = await p.locator('.slide').boundingBox();
  await p.mouse.move(k.x + 24, k.y + 24); await p.mouse.down(); await p.mouse.move(k.x + 24 + (s.width * .5), k.y + 24, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(400);
  log('PC : glisser à 50 % puis lâcher → couche', await p.evaluate(() => NC.S.layer && NC.S.layer.k), 'transform pouce', await p.evaluate(() => document.querySelector('.slide-k').style.transform));
  await p.mouse.move(k.x + 24, k.y + 24); await p.mouse.down(); await p.mouse.move(s.x + s.width - 10, k.y + 24, { steps: 12 }); await p.mouse.up(); await p.waitForTimeout(500);
  log('PC : glisser jusqu\'au bout → couche', await p.evaluate(() => NC.S.layer && NC.S.layer.k));
  await b.close();
})();
