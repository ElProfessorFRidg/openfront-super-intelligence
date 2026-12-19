const { chromium, sleep, fresh, ADMIN } = require('./lib'); const PORT = 8793;
(async () => { const b = await chromium.launch(); await fresh(PORT); const U = 'http://127.0.0.1:' + PORT;
  for (const D of [600, 2500]) { const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); const p = await ctx.newPage();
    await p.addInitScript(() => localStorage.setItem('ofsi-theme', 'dark')); await p.goto(U); await p.fill('#tok', ADMIN);
    const T0 = Date.now(); await p.route('**/api/v1/**', async r => { await sleep(D); r.continue().catch(() => { }) }); await p.click('#lf button[type=submit]'); 
    const seen = []; for (let i = 0; i < 24; i++) { await sleep(500); const d = await p.evaluate(() => ({ app: !document.querySelector('#app').hidden, v: document.querySelector('.verdict')?.innerText.replace(/\s+/g, ' ') || null, sk: document.querySelectorAll('.sk').length, todo: document.querySelectorAll('.todo').length, hero: !!document.querySelector('.hero') })); const s = JSON.stringify(d); if (!seen.length || seen.at(-1)[1] !== s) { seen.push([Date.now() - T0, s]); if (D === 2500 && seen.length < 8) await p.screenshot({ path: `shots/cold2-${D}-${seen.length}.png` }) } }
    console.log('délai ' + D + ' ms:\n' + seen.map(x => '  +' + x[0] + ' ms ' + x[1]).join('\n')); await ctx.close(); }
  await b.close(); })();
