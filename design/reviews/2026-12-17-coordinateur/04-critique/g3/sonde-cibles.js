// Ce qui est touché autour des titres de tuile et de carte (±21 px)
const { chromium, open, logger } = require('./lib');
const log = logger('sonde-cibles.log');
(async () => {
  const b = await chromium.launch();
  for (const w of [390, 360]) {
    const p = await open(b, { w, h: 844, qs: 'theme=sombre' });
    log(w, await p.evaluate(() => [...document.querySelectorAll('.t-name, #todo-version .c-title')].map((el) => {
      el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect(); const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const d = (x, y) => { const h = document.elementFromPoint(x, y); return h === el || el.contains(h) ? 'ok' : (h.className.baseVal !== undefined ? h.tagName : h.className.toString().split(' ')[0] || h.tagName); };
      return `${el.textContent}: haut=${d(cx, cy - 21)} bas=${d(cx, cy + 21)} (${Math.round(r.width)}×${Math.round(r.height)})`;
    })));
    await p.context().close();
  }
  await b.close();
})();
