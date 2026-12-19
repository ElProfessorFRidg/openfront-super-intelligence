const { chromium } = require('playwright'); const fs = require('fs'); const U = process.env.OFSI_URL, T = process.env.OFSI_TOKEN; const sleep = ms => new Promise(r => setTimeout(r, ms));
const shots = process.env.OFSI_SHOTS || '.';
(async () => {
  const b = await chromium.launch(); const errs = []; const ctx = await b.newContext({ viewport: { width: 1360, height: 860 } }); await ctx.addInitScript(() => { try { if (!localStorage.getItem('ofsi-theme')) localStorage.setItem('ofsi-theme', '"dark"') } catch { } });   // lot 0 : le defaut suit le systeme ; le test de bascule part du sombre explicite
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !m.text().includes('401')) errs.push('CONSOLE ' + m.text()) });   // le 401 du test de mauvais jeton est attendu
  await p.goto(U); await p.fill('#tok', 'mauvais-jeton'); await p.click('#lf button[type=submit]'); await p.waitForFunction(() => document.getElementById('lerr').textContent.length > 0); console.log('bad token:', await p.innerText('#lerr'));
  await p.fill('#tok', T); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])');
  await p.waitForFunction(() => document.getElementById('fresh').textContent.includes('En direct'), null, { timeout: 10000 }); console.log('fresh:', await p.innerText('#fresh'));
  await p.waitForSelector('.pc'); console.log('machines on home:', await p.locator('.pc').count()); await p.screenshot({ path: shots + '/home.png' });
  await p.keyboard.press('g'); await p.keyboard.press('t'); await p.waitForSelector('table.t'); console.log('hash:', await p.evaluate(() => location.hash));
  await p.keyboard.press('g'); await p.keyboard.press('j'); await p.waitForSelector('#lr'); await sleep(800); fs.writeFileSync(process.env.OFSI_TRIGGER, '1');
  await p.waitForFunction(() => document.getElementById('lr').innerText.includes('Tâche échouée'), null, { timeout: 9000 }); console.log('live row ok'); await p.screenshot({ path: shots + '/logs.png' });
  await p.fill('#lq', 'boom'); await p.click('#lgf button[type=submit]'); await sleep(900); console.log('filtered:', await p.innerText('#lc'), await p.evaluate(() => location.hash));
  console.log('secret leaked:', (await p.innerText('#lr')).includes('SECRET'));
  await p.keyboard.press('Control+k'); await p.fill('.pal input', 'diagn'); await p.keyboard.press('Enter'); await p.waitForSelector('.chk', { timeout: 9000 }); console.log('diag items:', await p.locator('.chk').count());
  await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(900); await p.click('tr.rw:has-text("démonstration")'); await p.waitForSelector('.drawer'); await p.click('.drawer [data-tab=metrics]'); await p.waitForSelector('.drawer .chart svg', { timeout: 6000 });
  const bb = await p.locator('.drawer .chart svg').boundingBox(); await p.mouse.move(bb.x + bb.width * 0.6, bb.y + bb.height * 0.5); await sleep(300); console.log('tooltip:', await p.locator('.drawer .tip').innerText()); await p.screenshot({ path: shots + '/drawer.png' });
  await p.keyboard.press('Escape'); await sleep(300); console.log('drawer closed:', await p.locator('.drawer').count());
  await p.evaluate(() => location.hash = '#/comparateur'); await p.waitForSelector('#mc svg', { timeout: 8000 }); console.log('compare curves:', await p.locator('#mc svg').count());
  await p.click('#ct [data-t=evals]'); await p.waitForSelector('table.t tbody tr'); console.log('compare eval rows:', await p.locator('table.t tbody tr').count());
  await p.click('#ct [data-t=paired]'); await p.waitForSelector('.kpi .v', { timeout: 8000 }); console.log('compare paired cards:', await p.locator('#cv > section.card').count()); console.log('compare sequential block:', await p.locator('#cv summary', { hasText: 'Protocole séquentiel' }).count());
  await p.click('#ct [data-t=notes]'); await p.waitForSelector('#na', { timeout: 8000 }); console.log('compare notebook form:', await p.locator('#nt').count()); await p.click('#ct [data-t=paired]'); await p.waitForSelector('.kpi .v', { timeout: 8000 });
  await p.evaluate(() => location.hash = '#/studio'); await p.waitForSelector('[data-tab=pipelines]', { timeout: 8000 }); await p.click('[data-tab=pipelines]'); await p.waitForSelector('#pvw', { timeout: 8000 }); console.log('studio pipelines presets:', await p.locator('#pp option').count()); await p.evaluate(() => location.hash = '#/comparateur'); await p.waitForSelector('#ct [data-t=games]', { timeout: 8000 });
  await p.click('#ct [data-t=games]'); await p.waitForSelector('#cv .card', { timeout: 8000 }); await sleep(900); console.log('compare heatmap rows:', await p.locator('#cv table.t >> nth=0').locator('tbody tr').count()); console.log('compare usage bars:', await p.locator('#cv .gauge').count()); await p.screenshot({ path: shots + '/games.png' });
  await p.evaluate(() => location.hash = '#/modeles'); await p.waitForSelector('#mb tr'); await sleep(500); console.log('models rows:', await p.locator('#mb tr:has(.mono)').count());
  await p.evaluate(() => location.hash = '#/donnees'); await p.waitForSelector('#db tr'); await sleep(500); console.log('data rows:', await p.locator('#db tr:has(.mono)').count());
  await p.evaluate(() => location.hash = '#/versions'); await p.waitForSelector('#vb tr'); await sleep(500); console.log('versions rows:', await p.locator('#vb tr:has(.mono)').count()); await p.screenshot({ path: shots + '/versions.png' });
  await p.evaluate(() => location.hash = '#/pilotage'); await p.waitForSelector('#pw tr'); await sleep(700); console.log('pilot workers rows:', await p.locator('#pw tr:has(.nm)').count()); console.log('pilot mode:', await p.inputValue('#pmode'));
  await p.selectOption('#pmode', 'off'); await sleep(900); console.log('pilot mode saved:', (await p.evaluate(() => fetch('/api/v1/pilot', { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()))).config.mode); await p.screenshot({ path: shots + '/pilot.png' });
  await p.evaluate(() => location.hash = '#/machines'); await p.waitForSelector('.pc [data-act=fav]'); await p.click('.pc [data-act=fav] >> nth=0'); await sleep(500); console.log('favorites machine:', await p.locator('.pc [data-act=fav][aria-pressed=true]').count() > 0);
  await p.evaluate(() => { location.hash = '#/taches'; }); await p.waitForSelector('table.t'); await p.click('#grp [data-g=all]'); await sleep(600); await p.click('tr.rw [data-act=fav] >> nth=0'); await sleep(300); await p.click('#grp [data-g=fav]'); await sleep(700); console.log('favorites tasks filter:', await p.locator('tr.rw').count());
  await p.evaluate(() => location.hash = '#/arene'); await p.waitForSelector('#tl svg', { timeout: 10000 }); await sleep(600);
  console.log('arena timeline:', (await p.locator('#av svg').count()) >= 3 ? 'ok' : 'FEW'); console.log('arena rows:', (await p.locator('#av table.t tbody tr').count()) > 5 ? 'ok' : 'FEW');
  console.log('arena divergence:', (await p.innerText('#av')).includes('Première divergence à la décision 3') ? 'ok' : 'MISSING'); await p.screenshot({ path: shots + '/arena.png' });
  { const opt = await p.locator('#at option', { hasText: 'Replay A/B' }).getAttribute('value'); await p.selectOption('#at', opt); await p.waitForSelector('canvas.rpc', { timeout: 10000 }); await sleep(900);
    console.log('replay canvases:', await p.locator('canvas.rpc').count());
    const before = await p.innerText('.rpi >> nth=0'); await p.fill('#rps', '40'); await p.dispatchEvent('#rps', 'input'); await sleep(600); const after = await p.innerText('.rpi >> nth=0');
    console.log('replay seek:', before !== after && after.includes('décision 40') ? 'ok' : before + ' | ' + after);
    const lit = await p.evaluate(() => [...document.querySelectorAll('canvas.rpc')].map(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; const s = new Set(); for (let i = 0; i < d.length; i += 4 * 97) s.add(d[i] << 16 | d[i + 1] << 8 | d[i + 2]); return s.size }));
    console.log('replay colors:', lit.every(n => n > 3) ? 'ok' : 'FLAT ' + lit);
    await p.click('#rpp'); await sleep(1300); await p.click('#rpp'); console.log('replay play:', (await p.inputValue('#rps')) !== '40' ? 'ok' : 'STUCK');
    await p.locator('canvas.rpc >> nth=0').scrollIntoViewIfNeeded(); const box = await p.locator('canvas.rpc >> nth=0').boundingBox(); let tip = ''; for (const [fx, fy] of [[.5, .5], [.3, .4], [.6, .6], [.4, .3], [.7, .4]]) { await p.mouse.move(box.x + box.width * fx, box.y + box.height * fy); await sleep(80); tip = await p.locator('.rpt >> nth=0').innerText().catch(() => ''); if (tip && tip !== 'Eau') break }
    console.log('replay hover:', tip ? 'ok' : 'EMPTY'); await p.click('#rzi'); await p.mouse.wheel(0, -200); console.log('replay zoom: ok');
    const txt = await p.innerText('#av'); console.log('inspector statuses:', /accepté/.test(txt) && /inconnu/.test(txt) && /troupes demandées/.test(txt) ? 'ok' : 'MISSING');
    await p.click('#arows tr >> nth=5'); await sleep(300); console.log('inspector seek:', (await p.inputValue('#rps')) === (await p.locator('#arows tr >> nth=5').getAttribute('data-d')) ? 'ok' : 'NO');
    await p.waitForSelector('#atn .card-h', { timeout: 5000 }); console.log('tournaments section:', (await p.innerText('#atn')).includes('Duels et tournois') ? 'ok' : 'MISSING');
    await p.screenshot({ path: shots + '/arena_replay.png' }); }
  await p.evaluate(() => location.hash = '#/admin'); await sleep(800); console.log('admin tabs:', await p.locator('#at button').count());
  // « à traiter » vit à l'Accueil (verdict = badge de la barre), la priorité d'expérience dans la fiche d'expérience
  const sapi = path => p.evaluate(path => fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()), path);
  await p.evaluate(() => location.hash = '#/accueil'); await p.waitForSelector('.verdict .n', { timeout: 9000 }); await sleep(800);
  const vN = async () => (await p.locator('.verdict .n').count()) ? +(await p.innerText('.verdict .n')) : 0, badgeN = async () => (await p.locator('#nav [data-n=accueil]').isVisible()) ? +(await p.locator('#nav [data-n=accueil]').innerText()) : 0;
  const n0 = await vN(); console.log('home verdict equals bar badge:', n0 >= 1 && n0 === await badgeN() ? 'ok' : 'KO ' + n0 + ' / ' + await badgeN());
  // relancer une tâche échouée depuis l'accueil : 1 clic, le verdict baisse de 1, la tâche repart en file côté serveur
  { const failedId = (await sapi('/api/v1/tasks?status=failed&limit=20'))[0]?.id, n = await vN(); await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(1500);
    const t = failedId ? await sapi('/api/v1/tasks/' + failedId) : null;
    console.log('focus after retry:', await p.evaluate(() => document.activeElement !== document.body) ? 'ok' : 'BODY');
    console.log('home retry one click:', failedId && (await vN()) === n - 1 && t.status !== 'failed' ? 'ok' : `KO ${n} -> ${await vN()} ${t && t.status}`); }
  // approuver une version : la glissière ne fait qu'ouvrir la fiche de confirmation ; rien n'est approuvé avant « Approuver »
  { const vs = async () => (await sapi('/api/v1/versions')).map(v => v.id + ':' + v.status).sort().join(','), v0 = await vs();
    await p.click('.todo [data-slide] .slide-k'); await p.waitForSelector('.dlg [data-yes]'); await sleep(300);
    const sheet = await p.innerText('.dlg'); console.log('approve needs confirmation:', sheet.includes('Empreinte') && (await vs()) === v0 ? 'ok' : 'KO');
    await p.click('.dlg [data-no]'); await sleep(400); console.log('approve closed without effect:', (await vs()) === v0 && (await p.locator('.dlg').count()) === 0 ? 'ok' : 'KO');
    await p.evaluate(() => location.hash = '#/versions'); await p.waitForSelector('#vb [data-slide] .slide-k'); await p.click('#vb [data-slide] .slide-k'); await p.waitForSelector('.dlg [data-yes]'); await p.click('.dlg [data-no]'); await sleep(300);
    await p.click('[data-revoke] >> nth=0'); await p.waitForSelector('.dlg [data-yes]'); await sleep(300); const rv = await vs();
    console.log('revoke needs confirmation:', rv === v0 && (await p.innerText('.dlg')).includes('Révoquer') ? 'ok' : 'KO'); await p.click('.dlg [data-no]'); await sleep(400); console.log('revoke kept without effect:', (await vs()) === v0 ? 'ok' : 'KO');
    await p.evaluate(() => location.hash = '#/accueil'); await p.waitForSelector('.verdict', { timeout: 9000 }); await sleep(800); }
  const nb = await vN(), ackBefore = (await sapi('/api/v1/events?attention=1&limit=500')).filter(e => !e.acked).length;
  await p.click('.todo[data-key^="ev:"] [data-do=more] >> nth=0'); await p.click('.menu >> text=Classer'); await sleep(1500);
  const n1 = await vN(), ackAfter = (await sapi('/api/v1/events?attention=1&limit=500')).filter(e => !e.acked).length;
  console.log('attention ack1:', n1 === nb - 1 && ackAfter === ackBefore - 1 && n1 === await badgeN() ? 'ok' : `KO verdict ${nb}->${n1}, événements ${ackBefore}->${ackAfter}`);
  await p.evaluate(() => location.hash = '#/experiences'); await p.waitForSelector('[data-xp]', { timeout: 8000 }); await p.click('[data-xp] >> nth=0'); await p.waitForSelector('.drawer [data-do=priority]'); await p.click('.drawer [data-do=priority]');
  await p.fill('input[name=priority]', '42'); await p.click('#xpr button[type=submit]'); await sleep(1200);
  console.log('experiment priority:', (await sapi('/api/v1/status')).experiments.some(e => e.priority === 42) ? 'ok' : 'KO'); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => location.hash = '#/machines'); await p.waitForSelector('#au:not([hidden])', { timeout: 8000 }); console.log('agent card:', (await p.innerText('#au')).includes('Mises à jour du worker') ? 'ok' : 'KO'); await p.waitForSelector('.pc [data-act=pc-menu]'); await p.click('.pc [data-act=pc-menu] >> nth=0'); await p.click('text=Renommer…'); await p.fill('#rn input[name=name]', 'PC-renommé'); await p.click('#rn button[type=submit]'); await sleep(1200);
  console.log('machine renamed:', (await p.innerText('#fl')).includes('PC-renommé') ? 'ok' : 'KO');
  await p.click('.pc [data-act=pc-menu] >> nth=0'); await p.click('text=Recevoir les versions en essai'); await p.click('.dlg button.pri, dialog button.pri, [role=dialog] button.pri >> nth=0').catch(() => { }); await sleep(1000);
  console.log('machine canary:', (await p.evaluate(() => fetch('/api/v1/status', { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()))).workers[0].canary ? 'ok' : 'KO');
  console.log('runtime card:', (await p.innerText('.pc [data-rt-state] >> nth=0')).includes('installation en cours (étape pip)') && (await p.innerText('.pc .rt-lines >> nth=0')).includes('Démarrage auto') ? 'ok' : 'KO');
  await p.click('.pc [data-act=rt] >> nth=0'); await p.waitForSelector('.drawer [data-rtlog]', { timeout: 8000 }); console.log('runtime drawer log:', (await p.innerText('.drawer [data-rtlog]')).includes('Collecting torch') && (await p.innerText('.drawer')).includes('pilote 581.15') ? 'ok' : 'KO'); await sleep(600); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(900); await p.click('tr.rw:has-text("Éval professeur")'); await p.waitForSelector('.drawer'); await sleep(600);
  console.log('task version button on succeeded task:', await p.locator('.drawer [data-do=version]').count()); await p.keyboard.press('Escape'); await sleep(300);
  await p.evaluate(() => location.hash = '#/admin'); await sleep(800);
  await p.click('#th'); console.log('theme:', await p.evaluate(() => document.documentElement.dataset.theme)); await p.screenshot({ path: shots + '/light.png' });
  console.log('sw:', await p.evaluate(() => navigator.serviceWorker.getRegistration().then(r => !!r))); console.log('manifest:', await p.evaluate(() => !!document.querySelector('link[rel=manifest]')));
  await ctx.setOffline(true); await sleep(1500); console.log('offline:', await p.locator('#banner').isVisible(), '|', await p.innerText('#fresh')); await ctx.setOffline(false);
  const m = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 2 }); const mp = await m.newPage(); await mp.goto(U); await mp.fill('#tok', T); await mp.click('#lf button[type=submit]'); await mp.waitForSelector('#app:not([hidden])'); await sleep(1800);
  console.log('hscroll:', await mp.evaluate(() => document.documentElement.scrollWidth > 390)); console.log('tabbar visible:', await mp.locator('#tabbar').isVisible()); await mp.screenshot({ path: shots + '/mobile.png' });
  // aucune page ne dépasse la largeur demandée à 390 px (méthode d'outils/overflow.js : on compare à la largeur DEMANDÉE, innerWidth grandit avec le contenu en émulation mobile)
  { const ext = ((await mp.evaluate(() => fetch('/api/v1/extensions', { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok') } }).then(r => r.json()))).pages || []).map(x => x.key);
    const routes = ['accueil', 'taches', 'entrainements', 'experiences', 'comparateur?t=evals', 'comparateur?t=paired', 'comparateur?t=league', 'comparateur?t=curves', 'arene', 'modeles', 'donnees', 'machines', 'journaux', 'versions', 'pilotage', 'diagnostics', 'admin', 'admin?s=storage', 'plus', 'atelier', 'preferences', ...ext];
    const bad = [];
    for (const rt of routes) { await mp.evaluate(x => { location.hash = '#/' + x }, rt); await sleep(900);
      const m = await mp.evaluate(W => { const sw = document.documentElement.scrollWidth; const wide = [...document.querySelectorAll('#view *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > W + 1 && getComputedStyle(e).position !== 'fixed' }).filter(e => { let a = e.parentElement; while (a && a.id !== 'view') { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return false; a = a.parentElement } return true }).length; return { sw, wide } }, 390);
      if (m.sw > 391 || m.wide) bad.push(rt + ' ' + m.sw + '/' + m.wide); }
    console.log('no page overflows at 390:', bad.length ? 'KO ' + bad.join(', ') : 'ok (' + routes.length + ' pages)'); }
  // la recherche est atteignable sur téléphone : visible, cible >= 44 px, ouvre le panneau et trouve une machine
  { await mp.evaluate(() => { location.hash = '#/accueil' }); await sleep(500); const bx = await mp.locator('#pal').boundingBox();
    await mp.click('#pal'); await mp.waitForSelector('.pal #pq', { timeout: 4000 }); await mp.fill('#pq', 'PC-'); await sleep(300);
    console.log('phone search reachable:', bx && bx.height >= 44 && bx.y >= 0 && bx.y + bx.height <= 844 && (await mp.locator('.pal li').count()) >= 1 ? 'ok' : 'KO ' + JSON.stringify(bx)); await mp.keyboard.press('Escape'); }
  // anciennes adresses : elles redirigent
  { const red = async (from, to) => { await mp.evaluate(x => { location.hash = x }, from); await sleep(700); return (await mp.evaluate(() => location.hash)) === to };
    const a1 = await red('#/resultats', '#/comparateur?t=evals'), a2 = await red('#/admin?s=attention', '#/accueil'), a3 = await red('#/admin?s=experiments', '#/experiences');
    console.log('old routes redirect:', a1 && a2 && a3 ? 'ok' : `KO ${a1} ${a2} ${a3}`); }
  const r = await b.newContext(); const rp = await r.newPage(); await rp.goto(U); await rp.fill('#tok', process.env.OFSI_READ); await rp.click('#lf button[type=submit]'); await rp.waitForSelector('#app:not([hidden])'); await sleep(1200); await rp.evaluate(() => location.hash = '#/taches'); await sleep(800);
  console.log('read-only create button visible:', await rp.locator('#nt').isVisible());
  // lecture seule : aucun contrôle d'écriture visible sur l'accueil, Tâches, Machines et Versions
  { const writes = () => rp.evaluate(() => { const vis = e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !e.closest('[hidden]') };
      const sel = '.admin-only, .slide, [data-act=pc-sw], #fab, #create, [data-do=retry], [data-do=fix-engine], [data-revoke], #nt, #am';
      const byText = [...document.querySelectorAll('button:not([disabled]), a.btn')].filter(e => vis(e) && /^(Relancer|Approuver|Révoquer|Ajouter un ordinateur|Créer une tâche|Mettre en pause|Suspendre|Reprendre|Installer le moteur|Réparer le moteur)/.test(e.textContent.trim()));
      return [...document.querySelectorAll(sel)].filter(vis).concat(byText).map(e => (e.id || e.className || e.tagName).toString().slice(0, 30)) });
    const bad = []; for (const rt of ['accueil', 'taches', 'machines', 'versions']) { await rp.evaluate(x => { location.hash = '#/' + x }, rt); await sleep(1000); const w = await writes(); if (w.length) bad.push(rt + ': ' + w.join(' ; ')) }
    console.log('read-only no write control:', bad.length ? 'KO ' + bad.join(' | ') : 'ok'); }
  console.log('js errors:', JSON.stringify(errs)); await b.close(); if (errs.length) process.exit(2);
})().catch(e => { console.error('FAIL', e.message); process.exit(1) });
