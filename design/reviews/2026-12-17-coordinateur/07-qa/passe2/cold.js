const { chromium, sleep, fresh, ADMIN } = require('./lib'); const PORT = 8793; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
(async () => { const b = await chromium.launch(); await fresh(PORT); const U = 'http://127.0.0.1:' + PORT;
  for (const [W, H, theme] of [[390, 844, 'dark'], [390, 844, 'light'], [1280, 800, 'dark']]) {
    const ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: W < 700, hasTouch: W < 700 }); const p = await ctx.newPage(); const errs = [], fails = [];
    p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (['error', 'warning'].includes(m.type())) errs.push(m.text().slice(0, 150)) }); p.on('response', r => { if (r.status() >= 400) fails.push(r.status() + r.url()) });
    await p.addInitScript(t => { if (!sessionStorage.__t) { sessionStorage.__t = 1; localStorage.setItem('ofsi-theme', t) } }, theme);
    await p.route('**/api/v1/**', async r => { await sleep(2500); r.continue().catch(() => { }) });
    await p.goto(U); await p.fill('#tok', ADMIN); const t0 = Date.now(); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])', { timeout: 30000 }); R(`${W}${theme} app visible après`, (Date.now() - t0) + ' ms');
    for (const t of [150, 900, 2000, 3500, 6500]) { await sleep(t - (Date.now() - t0 - 0) % 100000 > 0 ? 0 : 0); const el = Date.now() - t0; if (el < t) await sleep(t - el);
      const d = await p.evaluate(() => ({ verdict: document.querySelector('.verdict')?.innerText.replace(/\s+/g, ' '), sk: document.querySelectorAll('.sk').length, todo: document.querySelectorAll('.todo').length, text: document.querySelector('#view')?.innerText.replace(/\s+/g, ' ').slice(0, 120), badge: [...document.querySelectorAll('#tabbar [data-n=accueil], #nav [data-n=accueil]')].map(e => e.innerText.trim()) }));
      R(`${W}${theme} +${t} ms`, JSON.stringify(d)); await p.screenshot({ path: `shots/cold-${theme}-${W}-${t}.png` }) }
    R(`${W}${theme} erreurs`, JSON.stringify([errs, fails])); await ctx.close(); }
  // persistance du thème
  for (const choice of ['Clair', 'Sombre', 'Système']) { const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); const p = await ctx.newPage(); await p.goto(U); await p.fill('#tok', ADMIN); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
    await p.evaluate(() => { location.hash = '#/preferences' }); await sleep(1200); const btn = p.locator(`#view >> text="${choice}"`).first(); R('thème ' + choice + ' bouton', await btn.count()); if (await btn.count()) await btn.tap(); await sleep(500);
    const a = await p.evaluate(() => [document.documentElement.dataset.theme, localStorage.getItem('ofsi-theme'), getComputedStyle(document.body).backgroundColor]); await p.reload(); await p.waitForSelector('#app:not([hidden])'); await sleep(1500); const c = await p.evaluate(() => [document.documentElement.dataset.theme, localStorage.getItem('ofsi-theme'), getComputedStyle(document.body).backgroundColor]);
    R('thème ' + choice, 'avant ' + JSON.stringify(a) + ' après rechargement ' + JSON.stringify(c)); await ctx.close(); }
  // thème sur l'écran de connexion après rechargement (clair)
  { const ctx = await b.newContext({ viewport: { width: 390, height: 844 } }); const p = await ctx.newPage(); await p.addInitScript(() => { if (!sessionStorage.__t) { sessionStorage.__t = 1; localStorage.setItem('ofsi-theme', 'light') } }); await p.goto(U); await p.waitForSelector('#tok'); R('connexion thème clair', await p.evaluate(() => document.documentElement.dataset.theme + ' ' + getComputedStyle(document.body).backgroundColor)); await p.screenshot({ path: 'shots/connexion-light-390.png' }); await ctx.close(); }
  require('fs').writeFileSync('mesures/cold.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
