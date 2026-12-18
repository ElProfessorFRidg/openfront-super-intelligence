const { open, go } = require('./lib.js');
(async () => { for (const [w, h, m] of [[390, 844, true], [390, 600, true], [1280, 500, false]]) { const { b, p } = await open({ w, h, mobile: m }); await go(p, '#/studio', 1500);
  await p.locator('[data-sel]').first().click(); await p.waitForTimeout(1200);
  for (const pos of ['top', 'bottom']) { await p.evaluate(pos => scrollTo(0, pos === 'top' ? 0 : 1e6), pos); await p.waitForTimeout(500);
    const r = await p.evaluate(() => { const e = document.querySelector('#nset'), r = e.getBoundingClientRect(), t = document.elementFromPoint(Math.min(innerWidth - 1, r.x + r.width / 2), Math.min(innerHeight - 1, Math.max(0, r.y + r.height / 2))); return { top: Math.round(r.top), bottom: Math.round(r.bottom), ih: innerHeight, sy: scrollY, hit: t === e ? 'libre' : t.tagName + '#' + t.id + '.' + String(t.className).slice(0, 40) } }); console.log(w + 'x' + h, pos, JSON.stringify(r)); }
  await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(300);
  await p.locator('#nset').click({ timeout: 5000 }).then(() => console.log('  clic depuis le haut OK'), e => console.log('  clic KO', e.message.split('\n').slice(0, 10).join(' / ')));
  await b.close(); } })();
