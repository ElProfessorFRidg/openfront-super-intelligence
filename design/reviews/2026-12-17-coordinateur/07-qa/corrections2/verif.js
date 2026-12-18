// Vérification par la session principale des corrections de la passe 2 (N1 à N6, N8) sur l'application réelle, serveur de démonstration neuf.
const { chromium } = require('playwright'); const { execSync } = require('child_process');
const U = 'http://127.0.0.1:8791', T = 'admin-token-0123456789abcdef', ROOT = '/home/user/openfront-super-intelligence';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fresh = async () => { try { execSync('pkill -f "seed_server.py 8791"') } catch { } await sleep(600); execSync(`cd ${ROOT} && (nohup python3 design/reviews/2026-12-17-coordinateur/00-baseline/seed_server.py 8791 > /dev/null 2>&1 &)`); for (let i = 0; i < 40; i++) { try { execSync(`curl -sf ${U}/healthz`); return } catch { await sleep(300) } } throw new Error('serveur') };
const out = []; const ok = (n, c, d = '') => { out.push(`${c ? 'OK ' : 'KO '} ${n}${d ? ' : ' + d : ''}`); console.log(out.at(-1)) };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctxOf = async (w = 390, h = 844) => { const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 }); const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => m.type() === 'error' && errs.push(m.text().slice(0, 200))); await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } }); return p };
  const login = async p => { await p.goto(U); await p.fill('#tok', T); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])') };
  const api = (p, path) => p.evaluate(path => fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()), path);
  // --- N1 : chargement à froid, chaque réponse de l'API retardée
  for (const delay of [700, 2000]) {
    await fresh(); const p = await ctxOf(); await p.route('**/api/**', async r => { await sleep(delay); r.continue().catch(() => { }) });
    await login(p); const seen = [], t0 = Date.now(); let skFirst = null, blank = 0;
    for (let i = 0; i < 90; i++) {
      const s = await p.evaluate(() => ({ v: document.querySelector('#view .verdict')?.innerText.replace(/\s+/g, ' ') || '', sk: document.querySelectorAll('#view .sk').length, badge: [...document.querySelectorAll('[data-n=accueil]')].filter(e => !e.hidden).map(e => e.textContent).join(','), txt: document.querySelector('#view').innerText.trim().length }));
      if (s.sk && skFirst == null) skFirst = Date.now() - t0; if (!s.sk && !s.txt) blank++;
      const k = s.v + ' | badge ' + s.badge; if (seen.at(-1) !== k) seen.push(k); if (i === 3) await p.screenshot({ path: `froid-${delay}-debut.png` });
      await sleep(150);
    }
    const verdicts = seen.map(x => x.split(' | ')[0]).filter(Boolean), badges = seen.map(x => x.split('badge ')[1]).filter(Boolean);
    ok(`N1 (${delay} ms par réponse) : un seul verdict affiché, le bon`, verdicts.length === 1 && verdicts[0] === '3 à traiter', seen.join(' → '));
    ok(`N1 (${delay} ms) : le badge n'affiche que la valeur finale`, new Set(badges).size === 1 && /^3(,3)?$/.test(badges[0]), [...new Set(badges)].join(' / '));
    ok(`N1 (${delay} ms) : squelette dès l'ouverture, jamais d'écran vide`, skFirst != null && skFirst < 400 && blank === 0, `squelette à ${skFirst} ms, ${blank} relevés vides`);
    await p.screenshot({ path: `froid-${delay}-fin.png` }); await p.context().close();
  }
  // --- N2 : machine hors ligne, même mot partout
  await fresh(); let p = await ctxOf(); await login(p); await p.waitForSelector('.verdict .n', { timeout: 9000 }); await sleep(800);
  const nowBox = await p.evaluate(() => { const b = document.querySelector('#hl .hm-nowb b'); return b ? { w: Math.round(b.getBoundingClientRect().width), t: document.querySelector('#hl').innerText.replace(/\s+/g, ' ') } : null });
  ok('N6 ligne « en cours » : le nom a plus de place', nowBox && nowBox.w >= 150, JSON.stringify(nowBox)); await p.screenshot({ path: 'accueil-390.png' });
  await p.evaluate(() => { location.hash = '#/machines' }); await sleep(1500);
  const tile = await p.evaluate(() => [...document.querySelectorAll('#view [data-rt]')].map(e => e.innerText.replace(/\s+/g, ' ')).join(' || '));
  ok('N2 tuile : « interrompue », sans ligne brute', /installation interrompue/.test(tile) && !/==/.test(tile) && !/en cours/.test(tile), tile.slice(0, 200)); await p.screenshot({ path: 'machines-390.png' });
  const w = (await api(p, '/api/v1/status')).workers, salon = w.find(x => x.name === 'PC salon'), busy = w.find(x => x.name === 'MSI');
  await p.evaluate(id => import('/web/js/pages/machines.js').then(m => m.openMachine(id)), salon.id); await p.waitForSelector('.drawer', { timeout: 6000 }); await sleep(900);
  const fiche = (await p.innerText('.drawer')).replace(/\s+/g, ' '); ok('N2 fiche : « Installation interrompue »', /Installation interrompue/.test(fiche) && !/Installation en cours/.test(fiche), (fiche.match(/Moteur.{0,120}/) || [''])[0]); await p.screenshot({ path: 'fiche-pc-salon.png' }); await p.keyboard.press('Escape'); await sleep(400);
  // --- N3 : pause d'une machine occupée, toucher le fond ferme sans effet
  await p.evaluate(() => { location.hash = '#/accueil' }); await p.waitForSelector('.verdict'); await sleep(1200);
  const sw = p.locator(`[data-act=pc-sw][data-id="${busy.id}"]`); await sw.scrollIntoViewIfNeeded(); await sw.click(); await p.waitForSelector('.dlg [data-yes]'); await sleep(300); const dtxt = (await p.innerText('.dlg')).replace(/\s+/g, ' ');
  await p.mouse.click(195, 30); await sleep(600);
  ok('N3 pause d’une machine occupée : le fond ferme sans mettre en pause', (await p.locator('.dlg').count()) === 0 && !(await api(p, '/api/v1/status')).workers.find(x => x.id === busy.id).paused, dtxt.slice(0, 110));
  // un formulaire ne se ferme pas ainsi
  await p.click('#fab'); await p.waitForSelector('.dlg [data-c=task]'); await p.click('.dlg [data-c=task]'); await p.waitForSelector('.dlg form', { timeout: 6000 }); await sleep(500); await p.mouse.click(195, 12); await sleep(500);
  ok('un formulaire reste ouvert quand on touche le fond', (await p.locator('.dlg form').count()) === 1); await p.keyboard.press('Escape'); await sleep(300); if (await p.locator('.dlg').count()) { await p.locator('.dlg [data-close]').first().click().catch(() => { }); await sleep(300) }
  // --- N5, N4 : recherche
  const search = async q => { await p.click('#pal'); await p.waitForSelector('.pal #pq'); await sleep(900); await p.fill('#pq', q); await sleep(350); const r = await p.locator('.pal li[data-i]').allInnerTexts(); await p.keyboard.press('Escape'); await sleep(250); return r.map(x => x.replace(/\s+/g, ' ')) };
  const s1 = await search('reprise'); ok('N5 « reprise » trouve « Reprendre … »', s1.some(x => /^Reprendre /.test(x)), s1.slice(0, 3).join(' | '));
  await p.evaluate(() => scrollTo(0, 0)); await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(1800);
  ok('N8 un message bref ne bloque pas les clics', await p.evaluate(() => getComputedStyle(document.querySelector('.toasts')).pointerEvents === 'none'));
  const s2 = await search('relancer'); ok('N4 après une relance, la recherche ne propose plus de relancer cette tâche', !s2.some(x => /^Relancer Éval it5 carte Monde/.test(x)), s2.slice(0, 3).join(' | ') || 'aucune ligne');
  await p.context().close();
  ok('aucune erreur de console', errs.length === 0, errs.join(' ; ')); await b.close(); await fresh();
  require('fs').writeFileSync('verif.log', out.join('\n') + '\n');
})().catch(e => { console.error('FAIL', e.message); process.exit(1) });
