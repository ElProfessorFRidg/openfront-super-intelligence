const { chromium, sleep, fresh, Sess } = require('./lib'); const PORT = 8798; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
const meas = p => p.evaluate(() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); const cs = getComputedStyle(e); return { y: Math.round(b.top), b: Math.round(b.bottom), h: Math.round(b.height), w: Math.round(b.width), vis: cs.display !== 'none' && b.height > 0 } };
  const nb = document.querySelector('#hl .hm-nowb'); let clip = null; if (nb) clip = [...nb.querySelectorAll('b,span')].map(e => ({ t: e.textContent.trim().slice(0, 40), sw: e.scrollWidth, cw: e.clientWidth }));
  return { ih: innerHeight, now: r('#hl .hm-nowb'), verdict: r('.verdict'), card: r('.todo'), retry: r('.todo [data-do=retry]'), hero: r('.hero'), text: nb ? nb.innerText.replace(/\s+/g, ' ') : null, clip, sw: document.documentElement.scrollWidth } });
(async () => { const b = await chromium.launch();
  for (const theme of ['dark', 'light']) for (const W of [360, 390, 430, 1280]) {
    const H = W === 360 ? 780 : W === 390 ? 844 : W === 430 ? 932 : 800; await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: W, h: H, theme }); const tag = `${theme}-${W}`;
    let m = await meas(p); R(tag + ' 3 éléments', JSON.stringify(m)); await p.screenshot({ path: `shots/d5-${tag}-3.png` });
    if (W === 390 && theme === 'dark') { await S.ctx.close(); continue }
    if (W < 700) { // 2, 1, 0
      await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(2500); m = await meas(p); R(tag + ' 2 éléments', JSON.stringify({ n: await S.vN(), now: m.now, text: m.text })); await p.screenshot({ path: `shots/d5-${tag}-2.png` });
      await p.click('.todo[data-key^="worker_offline"] [data-do=more]').catch(() => { }); await sleep(400); const menuTxt = await p.locator('.menu').allInnerTexts().catch(() => []); R(tag + ' menu carte machine', JSON.stringify(menuTxt));
      const cl = p.locator('.menu >> text=Classer').first(); if (await cl.count()) { await cl.click(); await sleep(1500) }
      m = await meas(p); R(tag + ' 1 élément', JSON.stringify({ n: await S.vN(), now: m.now, text: m.text })); await p.screenshot({ path: `shots/d5-${tag}-1.png` });
      await p.click('[data-do=todo-menu]'); await sleep(400); R(tag + ' menu todo', JSON.stringify(await p.locator('.menu').allInnerTexts())); const ca = p.locator('.menu >> text=/Tout classer|Classer tout/').first(); if (await ca.count()) { await ca.click(); await sleep(600); R(tag + ' dlg', (await p.locator('.dlg').allInnerTexts()).join('|').replace(/\s+/g, ' ')); const y = p.locator('.dlg [data-yes], .dlg button.pri').first(); if (await y.count()) { await y.click(); await sleep(1500) } }
      m = await meas(p); R(tag + ' 0 élément', JSON.stringify({ n: await S.vN(), verdict: await S.txt('.verdict').catch(() => ''), now: m.now, text: m.text, badges: await S.badges() })); await p.screenshot({ path: `shots/d5-${tag}-0.png` }); if (W === 390) await p.screenshot({ path: `shots/d5-${tag}-0-full.png`, fullPage: true });
    }
    R(tag + ' errs', JSON.stringify([S.errs, S.fails])); await S.ctx.close();
  }
  require('fs').writeFileSync('mesures/d5.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
