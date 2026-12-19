// États interactifs de la section Tâches : node etats.js <largeur> <hauteur> <thème> <dossier>
const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms));
const U = process.env.OFSI_URL || 'http://127.0.0.1:8802/', T = 'admin-token-0123456789abcdef';
(async () => {
  const [w, h, theme, dir] = [+process.argv[2], +process.argv[3], process.argv[4], process.argv[5]];
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: w < 700, hasTouch: w < 700, colorScheme: theme === 'light' ? 'light' : 'dark' });
  await ctx.addInitScript(([t, th]) => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', JSON.stringify(th)) }, [T, theme]);
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push('CONSOLE ' + m.text()) });
  const shot = async n => { await sleep(700); const m = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]); if (m[0] > m[1]) errs.push(`OVERFLOW ${n} ${m}`); await p.screenshot({ path: `${dir}/${n}-${w}-${theme}.png` }) };
  const tasks = await (await fetch(U + 'api/v1/tasks?limit=50', { headers: { Authorization: 'Bearer ' + T } })).json();
  const id = nm => tasks.find(t => t.name.startsWith(nm)).id;
  await p.goto(U + '#/taches'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
  await shot('01-liste');
  await p.click('#grp [data-g=all]'); await shot('02-toutes');
  await p.click('#grp [data-g=exp]'); await shot('03-par-experience');
  for (const [k, nm] of [['04-en-cours', 'Entraînement PPO'], ['05-echouee', 'Éval it5 carte'], ['06-en-file', 'Éval it5 lot 1'], ['07-reussie', 'Éval professeur'], ['08-duel', 'Professeur contre']]) {
    await p.evaluate(i => location.hash = '#/taches/' + i, id(nm)); await p.waitForSelector('.drawer'); await shot(k);
    if (k === '04-en-cours') { await p.click('.drawer [data-tab=metrics]'); await p.waitForSelector('.drawer .chart svg'); await shot('04b-metriques'); await p.click('.drawer [data-tab=logs]'); await shot('04c-journal'); await p.click('.drawer [data-tab=config]'); await shot('04d-config') }
    if (k === '05-echouee') { await p.click('.drawer [data-do=more]'); await shot('05b-menu'); await p.keyboard.press('Escape'); await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Relancer ailleurs'); await p.waitForSelector('#pl'); await shot('05c-ailleurs'); await p.keyboard.press('Escape') }
    await p.keyboard.press('Escape'); await sleep(300);
  }
  await p.evaluate(() => location.hash = '#/taches'); await sleep(500); await p.click('#nt'); await p.waitForSelector('#mk'); await sleep(900); await shot('09-creer');
  await p.evaluate(() => document.querySelector('.dlg.tk-form .body').scrollTo(0, 99999)); await shot('09b-creer-bas');
  await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => location.hash = '#/experiences'); await sleep(1500); await shot('10-experiences');
  await p.click('.xp-card >> nth=0'); await p.waitForSelector('.drawer'); await shot('11-fiche-experience'); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => location.hash = '#/entrainements'); await sleep(2000); await shot('12-entrainements');
  console.log(JSON.stringify(errs)); await b.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1) });
