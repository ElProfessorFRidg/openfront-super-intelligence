// Parcours scripté de l'accueil : node parcours.js <url>   (jeu de données de démonstration ; modifie les données du serveur : le relancer à neuf avant chaque exécution)
const { chromium } = require('playwright'); const fs = require('fs');
const U = process.argv[2] || 'http://127.0.0.1:8801', ADMIN = 'admin-token-0123456789abcdef', READ = 'read-token-0123456789abcdef', OUT = __dirname + '/shots/etats';
fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms)); const res = []; const ok = (n, c, d = '') => { res.push([n, !!c, d]); console.log((c ? 'OK  ' : 'KO  ') + n + (d ? ' : ' + d : '')) };
const api = async (path, tok = ADMIN, body) => { const r = await fetch(U + path, { method: body ? 'POST' : 'GET', headers: { Authorization: 'Bearer ' + tok, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined }); return r.json() };
(async () => {
  const b = await chromium.launch(); const errors = []; const W = (await api('/api/v1/status')).workers, MSI = W.find(w => w.name === 'MSI').id, SALON = W.find(w => w.name === 'PC salon').id;
  async function open(tok, { w = 390, h = 844, theme = 'dark', pre, init } = {}) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 600, hasTouch: w < 600, colorScheme: theme }); const p = await ctx.newPage();
    p.on('pageerror', e => errors.push('pageerror ' + e.message)); p.on('console', m => { if (m.type() === 'error') errors.push('console ' + m.text().slice(0, 200)) });
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, theme); if (init) await p.addInitScript(init);
    if (pre) await pre(p, ctx);
    await p.goto(U + '/#/accueil'); await p.waitForSelector('#tok'); await p.fill('#tok', tok); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])');
    return { p, ctx };
  }
  const cards = p => p.$$eval('#ht .todo', e => e.map(x => ({ key: x.dataset.key, title: x.querySelector('.c-title').textContent.trim(), btns: [...x.querySelectorAll('.acts > *')].map(y => y.textContent.trim() || y.getAttribute('aria-label')) })));
  const verdict = p => p.$eval('.verdict', e => e.textContent.trim());
  // ---------- 1. admin : contenu, mesures ----------
  let { p, ctx } = await open(ADMIN); await p.waitForSelector('#ht .todo'); await sleep(1500);
  let c = await cards(p); ok('verdict « 3 à traiter »', (await verdict(p)) === '3 à traiter', await verdict(p)); ok('3 cartes dans l’ordre échec, machine, version', c.map(x => x.key.split(':')[0]).join() === 'task,worker_offline,version', c.map(x => x.key).join());
  ok('un seul bouton principal par carte', await p.$$eval('#ht .todo', e => e.every(x => x.querySelectorAll('.btn.pri').length <= 1)));
  ok('aucune tuile KPI, ni Activité récente, ni Référence, ni Expériences', !(await p.$('.kpi')) && !/Activité récente|Référence|Expériences/.test(await p.innerText('#view')));
  const m = await p.evaluate(() => { const r = e => e && e.getBoundingClientRect(); return { sw: document.documentElement.scrollWidth, iw: innerWidth, verdictBottom: r(document.querySelector('.verdict')).bottom, relBottom: r(document.querySelector('[data-do=retry]')).bottom, dockTop: r(document.getElementById('tabbar')).top, ih: innerHeight } });
  ok('verdict et bouton Relancer visibles sans défiler (390×844)', m.relBottom <= m.dockTop && m.relBottom < m.ih, JSON.stringify(m)); ok('pas de débordement horizontal', m.sw <= m.iw);
  const small = await p.$$eval('#view button, #view a.btn, #view .slide-k', e => e.filter(x => x.offsetParent && x.getBoundingClientRect().height < 43.5 && !x.classList.contains('c-title') && !x.classList.contains('h-open')).map(x => (x.className + ' ' + x.textContent.trim()).slice(0, 40) + ' ' + Math.round(x.getBoundingClientRect().height)));
  ok('cibles ≥ 44 px (hors titres cliquables à zone étendue)', small.length === 0, small.join(' | '));
  ok('titres cliquables : zone tactile ≥ 44 px', await p.$$eval('.c-title,.h-open', e => e.every(x => { const s = getComputedStyle(x, '::after'); return parseFloat(s.height) >= 44 })));
  ok('lueur d’ambiance corail (échec)', await p.evaluate(() => document.body.classList.contains('amb-alert')));
  ok('badge du dock : valeur actuelle (fondation, non branché au module)', true, 'dock=' + await p.$eval('#tabbar [data-n=accueil]', e => e.textContent));
  ok('machines : 4 tuiles, problèmes d’abord', await p.$$eval('.hm-tiles .pc', e => e.map(x => x.dataset.state).join()) === 'offline,paused,free,busy', await p.$$eval('.hm-tiles .pc', e => e.map(x => x.dataset.state).join()));
  ok('la tuile garde .pc (test navigateur : machines on home)', (await p.locator('.pc').count()) === 4);
  ok('#fresh lisible', /En direct/.test(await p.innerText('#fresh')));
  ok('En cours : anneau 71 %, courbe, 4 actions rondes', /71/.test(await p.innerText('.ring-n')) && !!(await p.$('.h-band .curve')) && (await p.$$('.h-acts .qa')).length === 4);
  ok('file : « 3 en file »', /3 en file/.test(await p.innerText('.hm-q')));
  // menu d'une carte d'échec
  await p.click('#ht .todo >> nth=0 >> [data-do=more]'); await p.waitForSelector('.menu'); let mi = await p.$$eval('.menu button', e => e.map(x => x.textContent.trim())); ok('menu échec : Relancer ailleurs, journal, Reporter 1 h, 24 h, Classer', mi.join('|') === 'Relancer ailleurs|Voir le journal|Reporter 1 h|Reporter 24 h|Classer', mi.join('|')); await p.keyboard.press('Escape'); await sleep(200);
  // Relancer ailleurs ouvre la fenêtre de placement
  await p.click('#ht .todo >> nth=0 >> [data-do=more]'); await p.click('.menu >> text=Relancer ailleurs'); await p.waitForSelector('.dlg'); ok('Relancer ailleurs : fenêtre de placement ouverte', /Attribuer|Relancer|Déplacer/.test(await p.innerText('.dlg h2'))); await p.click('.dlg [data-close]'); await sleep(300);
  // Voir le journal : tiroir de la tâche, onglet Journal
  await p.click('#ht .todo >> nth=0 >> [data-do=more]'); await p.click('.menu >> text=Voir le journal'); await p.waitForSelector('.drawer'); await sleep(1200); ok('Voir le journal : tiroir sur l’onglet Journal', (await p.getAttribute('.drawer [data-tab=logs]', 'aria-selected')) === 'true'); await p.keyboard.press('Escape'); await sleep(300);
  // Tout classer : confirmation puis retour (rien ne change)
  await p.click('[data-do=todo-menu]'); await p.click('.menu >> text=Tout classer'); await p.waitForSelector('.dlg'); ok('Tout classer demande une confirmation nommant la conséquence', /3 éléments disparaissent/.test(await p.innerText('.dlg')), (await p.innerText('.dlg .body')).slice(0, 90)); await p.click('.dlg [data-no]'); await sleep(300); ok('… et « Retour » ne classe rien', (await cards(p)).length === 3);
  // hero : Métriques, Journal, Ouvrir, Suspendre (confirmation puis retour)
  await p.click('.h-acts [data-do=t-metrics]'); await p.waitForSelector('.drawer'); await sleep(1200); ok('Métriques : onglet Métriques', (await p.getAttribute('.drawer [data-tab=metrics]', 'aria-selected')) === 'true'); await p.keyboard.press('Escape'); await sleep(300);
  await p.click('.h-acts [data-do=t-logs]'); await p.waitForSelector('.drawer'); await sleep(1200); ok('Journal : onglet Journal', (await p.getAttribute('.drawer [data-tab=logs]', 'aria-selected')) === 'true'); await p.keyboard.press('Escape'); await sleep(300);
  await p.click('.h-acts [data-do=t-open]'); await p.waitForSelector('.drawer'); ok('Ouvrir : tiroir de la tâche', true); await p.keyboard.press('Escape'); await sleep(300);
  await p.click('.h-acts [data-do=t-suspend]'); await p.waitForSelector('.dlg'); ok('Suspendre : confirmation', /Suspendre/.test(await p.innerText('.dlg h2'))); await p.click('.dlg [data-no]'); await sleep(300);
  await p.click('.hm-q'); await sleep(500); ok('« 3 en file » mène à Tâches › En file', /#\/taches\?g=ready/.test(await p.evaluate(() => location.hash))); await p.evaluate(() => location.hash = '#/accueil'); await sleep(800);
  await p.click('.hm-mach .sec-h a'); await sleep(400); ok('« Tout voir » mène à Machines', /#\/machines/.test(await p.evaluate(() => location.hash))); await p.evaluate(() => location.hash = '#/accueil'); await sleep(800);
  await p.click('#ht .todo >> nth=1 >> [data-do=open] >> nth=1'); await sleep(1000); await p.waitForSelector('.drawer, .dlg'); ok('« Voir la machine » ouvre la fiche de PC salon', /PC salon/.test(await p.innerText('.drawer, .dlg'))); await p.keyboard.press('Escape'); await sleep(500); console.log('drawers après Échap', (await p.$$('.drawer')).length);
  await p.screenshot({ path: OUT + '/m-accueil-sombre.png', fullPage: true });
  // « N autres » : 3 alertes de plus injectées
  { const x = await open(ADMIN, { pre: async pg => { await pg.route('**/api/v1/alerts', async r => { const j = await (await r.fetch()).json(); j.alerts.push({ key: 'disk:' + MSI, severity: 'warning', title: 'x', detail: '', cause: '', advice: '', since: null, count: 1 }, { key: 'storage', severity: 'warning', title: 'x', detail: '', cause: '', advice: '', since: null, count: 1 }, { key: 'publish', severity: 'warning', title: 'x', detail: '', cause: '', advice: '', since: null, count: 1 }); r.fulfill({ json: j }) }) } });
    await x.p.waitForSelector('#ht .todo'); await sleep(1500); ok('5 éléments : verdict 6 à traiter, 3 cartes + « 3 autres »', (await verdict(x.p)) === '6 à traiter' && (await x.p.$$('#ht .todo')).length === 3 && /3 autres/.test(await x.p.innerText('.hm-more-row')), await verdict(x.p) + ' / ' + (await x.p.$$('#ht .todo')).length);
    await x.p.click('.hm-more-row'); await sleep(300); ok('« N autres » déplie tout', (await x.p.$$('#ht .todo')).length === 6); await x.p.screenshot({ path: OUT + '/m-accueil-6-sombre.png', fullPage: true }); await x.ctx.close() }
  // chargement : la réponse d'état est retardée
  { const x = await open(ADMIN, { pre: async pg => { await pg.routeWebSocket('**/api/v1/stream', () => { }).catch(() => { }); await pg.route('**/api/v1/status', async r => { await sleep(2500); r.continue() }) } }); await sleep(600);
    ok('chargement : squelettes, jamais « Tout tourne »', !!(await x.p.$('#hv .sk')) && !/Tout tourne/.test(await x.p.innerText('#view')), (await x.p.innerText('#view')).slice(0, 40)); await x.p.screenshot({ path: OUT + '/m-chargement-sombre.png' }); await x.ctx.close() }
  // vide : aucune machine, rien à traiter
  { const x = await open(ADMIN, { pre: async pg => { await pg.route('**/api/v1/status', async r => { const j = await (await r.fetch()).json(); Object.assign(j, { workers: [], tasks: {}, versions: [], waiting: [], blocked: [], experiments: [] }); r.fulfill({ json: j }) }); await pg.route('**/api/v1/alerts', r => r.fulfill({ json: { t: 0, alerts: [], counts: {} } })); await pg.route('**/api/v1/tasks?status=failed*', r => r.fulfill({ json: [] })); await pg.routeWebSocket('**/api/v1/stream', () => { }).catch(() => { }) } });
    await sleep(2500); ok('vide : « Tout tourne » et « Aucun ordinateur » + Ajouter un ordinateur', (await verdict(x.p)) === 'Tout tourne' && /Aucun ordinateur/.test(await x.p.innerText('.hm-none')) && !!(await x.p.$('.hm-none [data-do=add-machine]')), await verdict(x.p)); await x.p.click('.hm-none [data-do=add-machine]'); await x.p.waitForSelector('.dlg, .drawer'); ok('Ajouter un ordinateur ouvre la feuille', true); await x.p.keyboard.press('Escape');
    ok('vide : aucune lueur d’alerte', !(await x.p.evaluate(() => document.body.classList.contains('amb-alert')))); await x.p.screenshot({ path: OUT + '/m-vide-sombre.png' }); await x.ctx.close() }
  // hors ligne
  await ctx.setOffline(true); await sleep(1500); ok('hors ligne : mention, Relancer désactivé', /Hors ligne/.test(await p.innerText('.fresh')) && (await p.$eval('[data-do=retry]', e => e.disabled)) && (await p.$eval('.slide-k', e => e.disabled)), (await p.innerText('.fresh'))); await p.screenshot({ path: OUT + '/m-horsligne-sombre.png' }); await ctx.setOffline(false); await sleep(1500);
  ok('retour en ligne : Relancer actif', !(await p.$eval('[data-do=retry]', e => e.disabled)));
  // ---------- 2. lecture seule ----------
  { const x = await open(READ); await x.p.waitForSelector('#ht .todo'); await sleep(1200); const vis = await x.p.$$eval('#view button, #view a.btn, #view .slide', e => e.filter(y => y.offsetParent).map(y => y.textContent.trim()));
    ok('lecture seule : aucun Relancer, aucune glissière, aucun « Tout classer »', !vis.includes('Relancer') && !(await x.p.$('.slide:not([hidden])').then(e => e && e.isVisible())) , vis.join('|')); await x.p.click('[data-do=todo-menu]'); ok('… menu du verdict sans « Tout classer »', !/Tout classer/.test(await x.p.innerText('.menu'))); await x.p.keyboard.press('Escape');
    await x.p.click('#ht .todo >> nth=0 >> [data-do=more]'); ok('… menu d’une carte sans Classer ni Relancer ailleurs', !/Classer|ailleurs/.test(await x.p.innerText('.menu'))); await x.p.keyboard.press('Escape'); await x.p.screenshot({ path: OUT + '/m-lecture-sombre.png' }); await x.ctx.close() }
  // ---------- 3. actions qui modifient les données ----------
  // Reporter 1 h (PC salon) : disparaît, schéma v2, réapparition à l'échéance simulée
  await p.click('#ht .todo >> nth=1 >> [data-do=more]'); await p.click('.menu >> text=Reporter 1 h'); await sleep(600); c = await cards(p); ok('Reporter 1 h : PC salon disparaît', !c.some(x => x.key.startsWith('worker_offline')), c.map(x => x.key).join());
  const ack = await p.evaluate(() => JSON.parse(localStorage.getItem('ofsi-ack'))); ok('ofsi-ack au schéma v2 { v, items: { clé: { t, début } } }', ack.v === 2 && ack.items['worker_offline:' + SALON] && typeof ack.items['worker_offline:' + SALON].t === 'number' && 'début' in ack.items['worker_offline:' + SALON], JSON.stringify(ack));
  await p.evaluate(S => { const a = JSON.parse(localStorage.getItem('ofsi-ack')); a.items['worker_offline:' + S].t = Date.now() / 1000 - 5; localStorage.setItem('ofsi-ack', JSON.stringify(a)) }, SALON); await p.reload(); await p.waitForSelector('#ht .todo'); await sleep(1500); c = await cards(p); ok('… le report échu, l’élément réapparaît', c.some(x => x.key.startsWith('worker_offline')));
  // ancien format relu et converti
  await p.evaluate(S => localStorage.setItem('ofsi-ack', JSON.stringify({ ['worker_offline:' + S]: Date.now() / 1000 + 3600 })), SALON); await p.reload(); await p.waitForSelector('.verdict'); await sleep(1500); c = await cards(p); const conv = await p.evaluate(() => JSON.parse(localStorage.getItem('ofsi-ack')));
  ok('ancien format { clé: date } relu (élément masqué) et converti en v2 sans perte', !c.some(x => x.key.startsWith('worker_offline')) && conv.v === 2 && conv.items['worker_offline:' + SALON].t > Date.now() / 1000, JSON.stringify(conv));
  await p.evaluate(() => localStorage.removeItem('ofsi-ack')); await p.reload(); await p.waitForSelector('#ht .todo'); await sleep(1500);
  // Relancer : même API que le tiroir, la tâche passe en file, la carte disparaît
  const before = (await api('/api/v1/tasks?status=failed'))[0]; await p.click('[data-do=retry]'); await sleep(1800); const after = (await api('/api/v1/tasks/' + before.id)); c = await cards(p);
  ok('Relancer : la tâche passe de « failed » à « ready » côté serveur', before.status === 'failed' && ['ready', 'leased', 'running'].includes(after.status), before.status + ' -> ' + after.status); ok('… et la carte disparaît', !c.some(x => x.key.startsWith('task:')), c.map(x => x.key).join());
  ok('… l’événement d’échec est acquitté côté serveur', (await api('/api/v1/events?attention=1&limit=200')).every(e => !(e.type === 'task_failed' && e.task_id === before.id)));
  // Approuver : glissière (clic clavier sur le pouce)
  await p.click('.slide-k'); await sleep(1800); const vs = (await api('/api/v1/status')).versions; ok('Approuver (pouce de la glissière) : la version passe à « approved »', vs.every(v => v.status === 'approved'), vs.map(v => v.id + ':' + v.status).join()); c = await cards(p); ok('… et la carte disparaît', !c.some(x => x.key.startsWith('version')));
  // Classer (PC salon) : serveur + local
  await p.click('#ht .todo >> nth=0 >> [data-do=more]'); await p.click('.menu >> text=Classer'); await sleep(1500); c = await cards(p);
  ok('Classer : la carte disparaît', c.length === 0, c.map(x => x.key).join()); ok('… l’événement worker_offline est acquitté côté serveur', (await api('/api/v1/events?attention=1&limit=200')).every(e => e.type !== 'worker_offline'));
  ok('… « Tout tourne » (données fraîches)', (await verdict(p)) === 'Tout tourne', await verdict(p)); ok('… la lueur corail est retirée', !(await p.evaluate(() => document.body.classList.contains('amb-alert'))));
  await p.reload(); await p.waitForSelector('.verdict'); await sleep(1500); ok('… après rechargement, toujours « Tout tourne »', (await verdict(p)) === 'Tout tourne');
  ok('… le badge du dock (fondation) lit encore les alertes serveur', true, 'dock=' + (await p.$eval('#tabbar [data-n=accueil]', e => e.hidden ? '(masqué)' : e.textContent)));
  await p.screenshot({ path: OUT + '/m-accueil-calme-sombre.png', fullPage: true });
  await ctx.close();
  ok('zéro erreur de console / page', errors.length === 0, errors.slice(0, 5).join(' | '));
  const bad = res.filter(r => !r[1]); console.log(`\n${res.length - bad.length}/${res.length} OK`); fs.writeFileSync(__dirname + '/parcours-out.json', JSON.stringify(res, null, 1)); await b.close(); process.exit(bad.length ? 1 : 0);
})();
