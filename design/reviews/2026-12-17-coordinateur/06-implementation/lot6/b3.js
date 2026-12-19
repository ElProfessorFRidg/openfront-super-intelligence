const { open, go } = require('./lib.js');
(async () => { for (const [w, h, m] of [[1280, 800, false], [390, 844, true]]) { const { b, p } = await open({ w, h, mobile: m }); await go(p, '#/studio', 1500);
  await p.locator('[data-sel]').first().click(); await p.waitForTimeout(1200);
  const el = p.locator('#nset'); console.log(w, 'compte', await el.count());
  await el.scrollIntoViewIfNeeded(); await p.waitForTimeout(400); const bb = await el.boundingBox(); console.log('box', JSON.stringify(bb), 'viewport h', h);
  const hit = await p.evaluate(() => { const e = document.querySelector('#nset'), r = e.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return t === e || e.contains(t) ? 'libre' : t.tagName + '#' + t.id + '.' + t.className });
  console.log('élément au centre :', hit);
  await el.click({ timeout: 4000 }).then(() => console.log('clic normal OK'), e => console.log('clic KO', e.message.split('\n').slice(0, 8).join(' / ')));
  await b.close(); } })();
