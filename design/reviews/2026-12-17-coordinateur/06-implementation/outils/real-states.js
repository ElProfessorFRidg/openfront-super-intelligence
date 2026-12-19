// États de Tâches dans l'app réelle : fiche d'une tâche échouée, fiche en cours, création, relancer ailleurs
const { chromium } = require('playwright'); const OUT = process.argv[2]; const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => { const b = await chromium.launch(); const log = [];
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm' }); const p = await ctx.newPage();
    p.on('pageerror', e => log.push(tag + ' ERR ' + e.message)); p.on('console', m => m.type() === 'error' && log.push(tag + ' console ' + m.text().slice(0, 140)));
    await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } });
    await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1000);
    const step = async (n, fn) => { try { await fn(); await sleep(700); await p.screenshot({ path: `${OUT}/${tag}-etat-${n}.png` }) } catch (e) { log.push(`${tag} ${n}: ${e.message.split('\n')[0]}`) } };
    await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(1200);
    await step('tache-echouee', async () => { await p.click('text=Éval it5 carte Monde >> nth=0'); await p.waitForSelector('.drawer', { timeout: 4000 }) });
    await p.keyboard.press('Escape'); await sleep(400);
    await step('tache-en-cours', async () => { await p.click('text=Entraînement PPO it5 >> nth=0'); await p.waitForSelector('.drawer', { timeout: 4000 }) });
    await p.keyboard.press('Escape'); await sleep(400);
    await step('creer-tache', async () => { await p.click('#nt'); await sleep(900) });
    await p.keyboard.press('Escape'); await ctx.close(); }
  console.log(log.length ? log : 'aucune erreur'); await b.close(); })();
