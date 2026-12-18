// États interactifs de la baseline : node states.js <url> <dossier>
const { chromium } = require('playwright'); const fs = require('fs');
const U = process.argv[2] || 'http://127.0.0.1:8791', OUT = process.argv[3] || '00-baseline/states'; const TOK = 'admin-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(); const log = [];
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm' }); const p = await ctx.newPage();
    p.on('pageerror', e => log.push(`${tag} ${e.message}`));
    await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1000);
    const shot = async n => { await sleep(700); await p.screenshot({ path: `${OUT}/${tag}-${n}.png` }) };
    const step = async (n, fn) => { try { await fn(); await shot(n) } catch (e) { log.push(`${tag} ${n}: ${e.message.split('\n')[0]}`) } };
    await step('01-tache-tiroir', async () => { await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(900); await p.click('tr.rw >> nth=0'); await p.waitForSelector('.drawer', { timeout: 4000 }) });
    await step('02-tache-tiroir-bas', async () => { await p.evaluate(() => { const d = document.querySelector('.drawer'); (d.querySelector('.body') || d).scrollTop = 9999; d.scrollTop = 9999 }) });
    await p.keyboard.press('Escape'); await sleep(300);
    await step('03-creer-tache', async () => { await p.evaluate(() => location.hash = '#/taches'); await sleep(700); await p.click('button:has-text("Créer une tâche")'); await sleep(600) });
    await p.keyboard.press('Escape'); await sleep(300);
    await step('04-machine-tiroir', async () => { await p.evaluate(() => location.hash = '#/machines'); await sleep(900); await p.click('.pc >> nth=2'); await p.waitForSelector('.drawer', { timeout: 4000 }) });
    await p.keyboard.press('Escape'); await sleep(300);
    await step('05-machine-menu', async () => { await p.click('.pc >> nth=2 >> button[aria-label*="ction"], .pc >> nth=2 >> button:has-text("⋯")', { timeout: 3000 }) });
    await p.keyboard.press('Escape'); await sleep(300);
    await step('06-ajouter-ordinateur', async () => { await p.click('button:has-text("Ajouter un ordinateur")'); await sleep(700) });
    await p.keyboard.press('Escape'); await sleep(300);
    await step('07-palette', async () => { if (tag === 'd') await p.keyboard.press('Control+k'); else await p.evaluate(() => document.getElementById('pal').click()); await sleep(400) });
    await p.keyboard.press('Escape');
    await ctx.close();
  }
  // lecture seule + hors ligne
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true }); const p = await ctx.newPage();
  await p.goto(U); await p.fill('#tok', 'read-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
  await p.evaluate(() => location.hash = '#/taches'); await sleep(900); await p.screenshot({ path: `${OUT}/m-08-lecture-seule-taches.png` });
  await ctx.setOffline(true); await sleep(2500); await p.screenshot({ path: `${OUT}/m-09-hors-ligne.png` });
  fs.writeFileSync(`${OUT}/log.json`, JSON.stringify(log, null, 1)); console.log(log); await b.close();
})();
