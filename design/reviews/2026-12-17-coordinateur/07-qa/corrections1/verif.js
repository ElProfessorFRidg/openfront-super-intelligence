// Vérification par la session principale des corrections de la passe 1 (D1 à D5, D7, D9) sur l'application réelle, serveur de démonstration neuf.
const { chromium } = require('playwright'); const { execSync } = require('child_process');
const U = 'http://127.0.0.1:8791', T = 'admin-token-0123456789abcdef', ROOT = '/home/user/openfront-super-intelligence';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fresh = async () => { try { execSync('pkill -f "seed_server.py 8791"') } catch { } await sleep(600); execSync(`cd ${ROOT} && (nohup python3 design/reviews/2026-12-17-coordinateur/00-baseline/seed_server.py 8791 > /dev/null 2>&1 &)`); for (let i = 0; i < 40; i++) { try { execSync(`curl -sf ${U}/healthz`); return } catch { await sleep(300) } } throw new Error('serveur') };
const out = []; const ok = (n, c, d = '') => { out.push(`${c ? 'OK ' : 'KO '} ${n}${d ? ' : ' + d : ''}`); console.log(out.at(-1)) };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const open = async (w = 390, h = 844) => { const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 }); const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => m.type() === 'error' && errs.push(m.text().slice(0, 200)));
    await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } }); await p.goto(U); await p.fill('#tok', T); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForSelector('.verdict', { timeout: 9000 }); await sleep(1500); return p };
  const api = (p, path) => p.evaluate(path => fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()), path);
  const vN = async p => (await p.locator('.verdict .n').count()) ? +(await p.innerText('.verdict .n')) : 0;
  // --- D5 et D4 : accueil à 390
  await fresh(); let p = await open();
  const now = await p.locator('#hl .hm-nowb').boundingBox(), nowTxt = (await p.locator('#hl').innerText().catch(() => '')).replace(/\s+/g, ' ');
  ok('D5 ligne « en cours » visible sans défiler', now && now.y + now.height < 300 && now.height >= 44, JSON.stringify(now) + ' « ' + nowTxt + ' »');
  const c1 = await p.locator('.todo >> nth=0').boundingBox(), btn = await p.locator('.todo [data-do=retry]').boundingBox();
  ok('T1 premier élément et Relancer toujours visibles', c1.y < 300 && btn.y + btn.height < 844 - 96, `carte y=${Math.round(c1.y)}, Relancer bas=${Math.round(btn.y + btn.height)}`);
  const cause = await p.locator('.todo[data-key^="worker_offline"]').innerText();
  ok('D4 cause lisible sur la carte de la machine', /Installation du moteur interrompue à « Collecting torch »/.test(cause) && !/==/.test(cause), cause.replace(/\s+/g, ' ').slice(0, 140));
  await p.screenshot({ path: 'accueil-390.png' });
  await p.click('#hl .hm-nowb'); await p.waitForSelector('.drawer', { timeout: 5000 }); ok('D5 la ligne ouvre la tâche en cours', /Entraînement PPO/.test(await p.innerText('.drawer h2'))); await p.screenshot({ path: 'ligne-ouvre-tache.png' }); await p.keyboard.press('Escape'); await sleep(400);
  // --- D2, D3 : recherche depuis l'accueil, sans être passé par Tâches
  const search = async q => { await p.click('#pal'); await p.waitForSelector('.pal #pq'); await sleep(900); await p.fill('#pq', q); await sleep(350); const r = await p.locator('.pal li[data-i]').allInnerTexts(); if (q === 'lot 3') await p.screenshot({ path: 'recherche-lot3.png' }); await p.keyboard.press('Escape'); await sleep(250); return r.map(x => x.replace(/\s+/g, ' ')) };
  const r1 = await search('lot 3'); ok('D2 « lot 3 » trouvé depuis l’accueil', r1.some(x => /Éval it5 lot 3/.test(x)), r1.join(' | ')); ok('D3 état en français', r1.some(x => /en file/.test(x)) && !r1.some(x => /\bready\b|\bfailed\b/.test(x)));
  const r2 = await search('journal'); ok('D3 « journal » trouve Journaux', r2.some(x => /^Journaux/.test(x)), r2.slice(0, 4).join(' | '));
  const r3 = await search('pause'); ok('D3 « pause » propose la mise en pause', r3.some(x => /^Mettre en pause /.test(x)), r3.slice(0, 5).join(' | '));
  const r4 = await search('relancer'); ok('D3 « relancer » propose la tâche échouée', r4.some(x => /^Relancer Éval it5 carte Monde/.test(x)), r4.slice(0, 4).join(' | '));
  const r5 = await search(''); ok('recherche vide : pas de verbes par objet dans la liste par défaut', !r5.some(x => /^Mettre en pause |^Relancer /.test(x)), r5.length + ' lignes');
  // --- D9 : la confirmation d'approbation se ferme en touchant le fond, sans effet
  const vs = async () => (await api(p, '/api/v1/versions')).map(v => v.id.slice(0, 6) + ':' + v.status).sort().join(','), v0 = await vs();
  await p.locator('.todo [data-slide] .slide-k').scrollIntoViewIfNeeded(); await p.click('.todo [data-slide] .slide-k'); await p.waitForSelector('.dlg [data-yes]'); await sleep(300); await p.mouse.click(195, 40); await sleep(500);
  ok('D9 toucher le fond ferme la confirmation sans approuver', (await p.locator('.dlg').count()) === 0 && (await vs()) === v0);
  // --- D1 a : relancer ailleurs depuis l'accueil
  const n0 = await vN(p); await p.evaluate(() => scrollTo(0, 0)); await p.click('.todo[data-key^="task:"] [data-do=more]'); await p.click('.menu >> text=Relancer ailleurs'); await p.waitForSelector('.dlg button[type=submit]'); await sleep(500); await p.click('.dlg button[type=submit]'); await sleep(3500);
  const f1 = (await api(p, '/api/v1/tasks?status=failed&limit=20')).length, n1 = await vN(p), txt1 = (await p.innerText('#ht')).replace(/\s+/g, ' ');
  ok('D1 relancer ailleurs : plus de carte fantôme', f1 === 0 && n1 === n0 - 1 && !/Tâche échouée/.test(txt1), `échouées serveur ${f1}, verdict ${n0} -> ${n1}`); await p.screenshot({ path: 'apres-relancer-ailleurs.png' });
  const badge = await p.locator('#tabbar [data-n=accueil], #nav [data-n=accueil]').allInnerTexts(); ok('D1 badge égal au verdict', badge.some(x => +x === n1), JSON.stringify(badge));
  await sleep(4000); ok('D1 stable après 4 s (pas de retour du fantôme)', (await vN(p)) === n1);
  await p.context().close();
  // --- D1 b : relancer depuis la fiche de tâche, puis retour à l'accueil
  await fresh(); p = await open(); const m0 = await vN(p); const fid = (await api(p, '/api/v1/tasks?status=failed&limit=20'))[0].id;
  await p.evaluate(id => { location.hash = '#/taches/' + id }, fid); await p.waitForSelector('.drawer', { timeout: 6000 }); await sleep(800);
  const rb = p.locator('.drawer button:has-text("Relancer") >> nth=0'); await rb.click(); await sleep(2500); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => { location.hash = '#/accueil' }); await p.waitForSelector('.verdict'); await sleep(3000);
  const m1 = await vN(p), txt2 = (await p.innerText('#ht')).replace(/\s+/g, ' ');
  ok('D1 relancer depuis la fiche : plus de carte fantôme', (await api(p, '/api/v1/tasks?status=failed&limit=20')).length === 0 && m1 === m0 - 1 && !/Tâche échouée/.test(txt2), `verdict ${m0} -> ${m1}`); await p.screenshot({ path: 'apres-relancer-fiche.png' });
  const un = (await api(p, '/api/v1/events?attention=1&limit=100')).filter(e => e.type === 'task_failed' && !e.acked).length; ok('D1 événement classé côté serveur', un === 0, un + ' non classé');
  await p.context().close();
  // --- D1 c : relance faite ailleurs (autre appareil, simulée par un appel direct), puis ouverture de l'accueil : pas de fantôme même sans acquittement
  await fresh(); execSync(`curl -s -X POST -H "Authorization: Bearer ${T}" -H "Content-Type: application/json" -d '{"action":"placement","value":{"best":false,"workers":[]}}' ${U}/api/v1/tasks/$(curl -s -H "Authorization: Bearer ${T}" "${U}/api/v1/tasks?status=failed&limit=1" | python3 -c "import json,sys;print(json.load(sys.stdin)[0]['id'])")/control`);
  p = await open(); const k = await vN(p), txt3 = (await p.innerText('#ht')).replace(/\s+/g, ' ');
  ok('D1 relance venue d’un autre appareil : pas de fantôme', k === 2 && !/Tâche échouée/.test(txt3), 'verdict ' + k);
  // --- PC : pas de ligne en double
  await p.context().close(); p = await open(1280, 800); ok('PC : la ligne compacte est masquée (le bloc « En cours » est déjà en haut)', !(await p.locator('#hl .hm-nowb').isVisible().catch(() => false))); await p.screenshot({ path: 'accueil-1280.png' });
  ok('aucune erreur de console', errs.length === 0, errs.join(' ; ')); await b.close(); await fresh();
  require('fs').writeFileSync('verif.log', out.join('\n') + '\n');
})().catch(e => { console.error('FAIL', e.message); process.exit(1) });
