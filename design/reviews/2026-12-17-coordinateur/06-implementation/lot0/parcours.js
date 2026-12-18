// Parcours scripté du lot 0 (section 5 de LOT0.md). node parcours.js [url]. Affiche OK/KO par vérification.
const { chromium } = require('playwright'); const U = process.argv[2] || 'http://127.0.0.1:8791', ADM = 'admin-token-0123456789abcdef', RO = 'read-token-0123456789abcdef'; const sleep = ms => new Promise(r => setTimeout(r, ms));
const res = []; const ck = (n, ok, d = '') => { res.push(ok); console.log((ok ? 'OK ' : 'KO ') + n + (d ? ' : ' + d : '')) };
(async () => {
  const b = await chromium.launch(); const errs = [];
  const mk = async (o, init) => { const c = await b.newContext(o); if (init) await c.addInitScript(init); const p = await c.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/401|DISCONNECTED/.test(m.text())) errs.push(m.text()) }); return [c, p] };
  // --- connexion
  let [c, p] = await mk({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, colorScheme: 'dark' });
  await p.goto(U); await p.waitForSelector('#tok');
  ck('connexion : champ jeton password + autocomplete', await p.evaluate(() => { const t = document.getElementById('tok'), u = document.querySelector('#lf input[autocomplete=username]'); return t.type === 'password' && t.autocomplete === 'current-password' && !!u && u.value === 'coordinateur' && parseFloat(getComputedStyle(t).fontSize) >= 16 }));
  ck('connexion : pas de paragraphe sous le titre', await p.evaluate(() => !document.querySelector('#lf h1 + p:not(#lerr)')));
  await p.fill('#tok', 'mauvais'); await p.click('#lf button[type=submit]'); await p.waitForFunction(() => document.getElementById('lerr').textContent.length > 0); ck('connexion : mauvais jeton -> erreur', true, await p.innerText('#lerr'));
  await p.fill('#tok', ADM); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500); ck('connexion : bon jeton', true);
  // --- dock
  const dock = await p.$$eval('#tabbar a, #tabbar button', e => e.map(x => x.textContent.trim() || x.getAttribute('aria-label')));
  ck('dock : 6 éléments dont « + »', dock.length === 6 && dock.includes('Créer'), dock.join(' | '));
  for (const [t, h] of [['Tâches', 'taches'], ['Machines', 'machines'], ['Résultats', 'comparateur?t=evals'], ['Plus', 'plus'], ['Accueil', 'accueil']]) {
    await p.click(`#tabbar a:has-text("${t}")`); await sleep(500);
    ck('dock -> ' + t, (await p.evaluate(() => location.hash)).includes(h) && (await p.getAttribute(`#tabbar a:has-text("${t}")`, 'aria-current')) === 'page');
  }
  // --- + et 3 entrées
  for (const [c1, test] of [['task', () => !!document.querySelector('#mk')], ['machine', () => document.querySelector('.dlg h2')?.textContent.includes('ordinateur')], ['eval', () => document.querySelector('#mk select[name=preset]')?.value === 'eval']]) {
    await p.click('#fab'); await p.waitForSelector('.dlg [data-c]'); await p.click(`[data-c=${c1}]`); await sleep(1200);
    ck('« + » entrée ' + c1, await p.evaluate(test), await p.evaluate(() => document.querySelector('.dlg h2')?.textContent)); await p.keyboard.press('Escape'); await sleep(400);
  }
  // --- recherche (Entrée)
  await p.click('#pal'); await p.keyboard.type('diagn'); await p.keyboard.press('Enter'); await sleep(900); ck('recherche : Entrée lance le premier résultat', (await p.evaluate(() => location.hash)) === '#/diagnostics');
  // --- thème
  await p.click('#acct'); await p.waitForSelector('.menu'); ck('compte : menu avec thème, notifications, déconnexion', (await p.$$eval('.menu button', e => e.length)) === 5); await p.keyboard.press('Escape');
  await p.evaluate(() => window.OFSI.setTheme('light')); ck('thème clair appliqué + meta', (await p.evaluate(() => document.documentElement.dataset.theme + '|' + document.querySelector('meta[name=theme-color]').content)) === 'light|#E6E3DB');
  await p.reload(); await p.waitForSelector('#app:not([hidden])'); ck('thème conservé après rechargement', (await p.evaluate(() => document.documentElement.dataset.theme)) === 'light');
  await p.evaluate(() => window.OFSI.setTheme('system')); await c.close();
  // --- tiroir au clavier, confirmation depuis un tiroir, glissière (PC)
  [c, p] = await mk({ viewport: { width: 1360, height: 860 }, colorScheme: 'dark' });
  await p.addInitScript(t => sessionStorage.setItem('ofsi_tok', t), ADM); await p.goto(U + '#/taches?g=all'); await p.waitForSelector('table.t'); await sleep(1200);
  for (const [t, h] of [['Machines', '#/machines'], ['Tâches', '#/taches'], ['Journaux', '#/journaux'], ['Accueil', '#/accueil']]) { await p.click(`#nav a:has-text("${t}")`); await sleep(500); ck('rail -> ' + t, (await p.evaluate(() => location.hash)).startsWith(h)) }
  await p.evaluate(() => location.hash = '#/taches?g=all'); await sleep(1000);
  await p.focus('tr.rw [data-act=fav] >> nth=0'); await p.click('tr.rw >> nth=0'); await p.waitForSelector('.drawer'); await sleep(500);
  ck('tiroir : role=dialog, aria-modal, nom accessible', await p.evaluate(() => { const d = document.querySelector('.drawer'); return d.getAttribute('role') === 'dialog' && d.getAttribute('aria-modal') === 'true' && !!document.getElementById(d.getAttribute('aria-labelledby'))?.textContent }));
  let inside = true; for (let i = 0; i < 25; i++) { await p.keyboard.press('Tab'); inside = inside && await p.evaluate(() => !!document.activeElement.closest('.drawer')) } ck('tiroir : Tab piégé (25 Tab)', inside);
  await p.evaluate(async () => { const m = await import('/web/js/ui.js'); window.__c = m.confirmDialog({ title: 'Test', text: 'Conséquence.', ok: 'Oui' }).then(v => window.__cr = v) }); await sleep(500);
  ck('confirmation au-dessus du tiroir (2 couches)', await p.evaluate(() => document.querySelectorAll('.drawer,.dlg').length === 2));
  await p.keyboard.press('Escape'); await sleep(400); ck('Échap ferme la confirmation, le tiroir reste, focus dedans', await p.evaluate(() => !!document.querySelector('.drawer') && !document.querySelector('.dlg') && window.__cr === false && !!document.activeElement.closest('.drawer')));
  await p.keyboard.press('Escape'); await sleep(400); ck('Échap ferme le tiroir, focus rendu à la page', await p.evaluate(() => !document.querySelector('.drawer') && document.activeElement !== document.body && !!document.activeElement.closest('#app')), await p.evaluate(() => document.activeElement.tagName + '.' + document.activeElement.className));
  // glissière
  await p.evaluate(async () => { const m = await import('/web/js/ui.js'); window.__n = 0; const s = m.slideConfirm({ label: 'Glisser pour approuver', ariaLabel: 'Approuver', onConfirm: () => { window.__n++ } }); s.style.cssText = 'position:fixed;left:100px;top:100px;width:320px;z-index:200'; s.id = 'sl'; document.body.append(s) });
  await p.click('#sl .slide-k'); await sleep(200); ck('glissière : click = confirme', (await p.evaluate(() => window.__n)) === 1);
  await p.focus('#sl .slide-k'); await p.keyboard.press('Enter'); await sleep(200); ck('glissière : Entrée = confirme', (await p.evaluate(() => window.__n)) === 2);
  await p.keyboard.press('Space'); await sleep(200); ck('glissière : Espace = confirme', (await p.evaluate(() => window.__n)) === 3);
  const k = await p.locator('#sl .slide-k').boundingBox(); await p.mouse.move(k.x + 20, k.y + 20); await p.mouse.down(); await p.mouse.move(k.x + 120, k.y + 22, { steps: 5 }); await p.mouse.up(); await sleep(700); ck('glissière : glisser à moitié ne confirme pas', (await p.evaluate(() => window.__n)) === 3);
  const k2 = await p.locator('#sl .slide-k').boundingBox(); await p.mouse.move(k2.x + 20, k2.y + 20); await p.mouse.down(); await p.mouse.move(k2.x + 400, k2.y + 22, { steps: 10 }); await p.mouse.up(); await sleep(400); ck('glissière : glisser jusqu’au bout confirme', (await p.evaluate(() => window.__n)) === 4);
  ck('glissière : touch-action pan-y', await p.evaluate(() => getComputedStyle(document.querySelector('#sl')).touchAction === 'pan-y'));
  // hors ligne
  await c.setOffline(true); await sleep(1500); ck('hors ligne : bandeau + #fresh', (await p.isVisible('#banner')) && (await p.innerText('#fresh')) === 'Hors ligne'); await c.setOffline(false); await c.close();
  // --- lecture seule
  [c, p] = await mk({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); await p.addInitScript(t => sessionStorage.setItem('ofsi_tok', t), RO); await p.goto(U); await p.waitForSelector('#app:not([hidden])'); await sleep(1200);
  let vis = 0; for (const r of ['accueil', 'taches', 'machines', 'versions', 'pilotage', 'admin', 'plus', 'comparateur?t=evals']) { await p.evaluate(x => location.hash = '#/' + x, r); await sleep(900); vis += await p.evaluate(() => [...document.querySelectorAll('.admin-only')].filter(e => e.offsetParent).length) }
  ck('lecture seule : aucun .admin-only visible, « + » masqué', vis === 0 && !(await p.isVisible('#fab')), 'visibles=' + vis);
  ck('lecture seule : rôle affiché', (await p.evaluate(() => document.getElementById('role').textContent)) === 'Lecture seule'); await c.close();
  ck('aucune erreur JS/console', errs.length === 0, JSON.stringify(errs).slice(0, 300));
  console.log(res.filter(Boolean).length + '/' + res.length + ' vérifications OK'); await b.close();
})();
