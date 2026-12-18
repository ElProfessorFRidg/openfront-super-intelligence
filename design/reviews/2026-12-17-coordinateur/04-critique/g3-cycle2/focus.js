const { chromium, open, logger } = require('./lib');
const log = logger('focus.log');
(async () => {
  const b = await chromium.launch();
  let p = await open(b, { w: 1280, h: 800, mobile: false, qs: 'theme=sombre' });
  await p.locator('#todo-eval [data-a="retry"]').focus(); await p.keyboard.press('Enter');
  for (const t of [50, 300, 1000]) { await p.waitForTimeout(t); log(`après ${t} ms : focus`, await p.evaluate(() => { const e = document.activeElement; return e.tagName + ' ' + (e.id || e.className) + ' « ' + (e.innerText || '').slice(0, 30) + ' »'; })); }
  await p.context().close();
  p = await open(b, { qs: 'theme=sombre' });
  await p.locator('#todo-eval [data-a="retry"]').tap(); await p.waitForTimeout(500);
  log('iPhone après tap Relancer : focus', await p.evaluate(() => document.activeElement.tagName + ' ' + document.activeElement.className));
  await p.context().close();
  p = await open(b, { w: 1280, h: 800, mobile: false, qs: 'theme=sombre' });
  await p.keyboard.press('/'); await p.keyboard.type('approuver'); await p.waitForTimeout(200);
  log('recherche « approuver » :', await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row')].map((r) => r.innerText.replace(/\n/g, ' / ') + (r.disabled ? ' [désactivé]' : ''))));
  await p.keyboard.press('Enter'); await p.waitForTimeout(500); log('Entrée → couche', await p.evaluate(() => NC.S.layer && NC.S.layer.k));
  await b.close();
})();
