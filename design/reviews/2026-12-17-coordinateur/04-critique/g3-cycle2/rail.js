const { chromium, open, logger, OUT, path } = require('./lib');
const log = logger('rail.log');
(async () => {
  const b = await chromium.launch();
  const p = await open(b, { w: 1280, h: 800, mobile: false, qs: 'theme=sombre' });
  const seen = [];
  for (let i = 0; i < 70; i++) {
    await p.keyboard.press('Tab');
    const r = await p.evaluate(() => { const e = document.activeElement, c = getComputedStyle(e); return { tag: e.tagName, cls: String(e.className).slice(0, 30), txt: (e.getAttribute('aria-label') || e.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 25), outline: c.outlineStyle + ' ' + c.outlineWidth, shadow: c.boxShadow !== 'none', scroll: e.scrollHeight > e.clientHeight }; });
    if (!['BUTTON', 'INPUT', 'SELECT', 'A'].includes(r.tag)) { seen.push(i + 1 + ': ' + JSON.stringify(r)); if (seen.length === 1) await p.screenshot({ path: path.join(OUT, 'c2b-d-focus-conteneur.png') }); }
  }
  log('Arrêts de focus qui ne sont pas des contrôles :', seen.length ? seen : 'aucun');
  await b.close();
})();
