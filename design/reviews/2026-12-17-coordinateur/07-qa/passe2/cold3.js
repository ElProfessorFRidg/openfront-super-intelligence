const { chromium, sleep, fresh, ADMIN, sqlpy } = require('./lib'); const PORT = 8793;
(async () => { const b = await chromium.launch(); await fresh(PORT); const U = 'http://127.0.0.1:' + PORT;
  console.log(sqlpy(PORT, `print([r[0] for r in c.execute("select name from sqlite_master where type='table'")])`));
  sqlpy(PORT, `c.execute("UPDATE workers SET revoked=1 WHERE name='PC salon'")\nc.execute("UPDATE versions SET status='approved'")`);
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); const p = await ctx.newPage();
  await p.addInitScript(() => localStorage.setItem('ofsi-theme', 'dark')); await p.goto(U); await p.fill('#tok', ADMIN);
  const T0 = Date.now(); await p.route('**/api/v1/**', async r => { await sleep(1500); r.continue().catch(() => { }) }); await p.click('#lf button[type=submit]');
  const seen = []; for (let i = 0; i < 30; i++) { await sleep(400); const d = await p.evaluate(() => ({ v: document.querySelector('.verdict')?.innerText.replace(/\s+/g, ' ') || null, todo: document.querySelectorAll('.todo').length })); const s = JSON.stringify(d); if (!seen.length || seen.at(-1)[1] !== s) { seen.push([Date.now() - T0, s]); await p.screenshot({ path: `shots/cold3-${seen.length}.png` }) } }
  console.log(seen.map(x => '  +' + x[0] + ' ms ' + x[1]).join('\n')); await b.close(); })();
