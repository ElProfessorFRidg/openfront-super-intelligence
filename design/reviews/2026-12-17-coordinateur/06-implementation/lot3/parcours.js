// Parcours scripté du lot 3 : node parcours.js [url]  (serveur de démonstration NEUF, jeton admin ; ne pas relancer sans le redémarrer)
const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms));
const U = process.argv[2] || 'http://127.0.0.1:8803/', T = 'admin-token-0123456789abcdef', R = 'read-token-0123456789abcdef';
const http = []; const res = []; const ok = (n, c, x = '') => { res.push([n, !!c, x]); console.log((c ? 'OK  ' : 'KO  ') + n + (x ? ' : ' + x : '')) };
const api = (p, path, body) => p.evaluate(async ([path, body, t]) => { const r = await fetch(path, { method: body ? 'POST' : 'GET', headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined }); return r.json() }, [path, body, T]);
const wk = async (p, name) => (await api(p, '/api/v1/status')).workers.find(w => w.name === name);
(async () => {
  const b = await chromium.launch(), errs = [];
  async function page(tok = T, w = 1280, h = 900, perm = true) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700, permissions: perm ? ['clipboard-read', 'clipboard-write'] : [] });
    await ctx.addInitScript(([t]) => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', '"dark"') }, [tok]);
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push('CONSOLE ' + m.text().slice(0, 160)) }); p.on('response', r => { if (r.status() >= 400) http.push(r.status() + ' ' + r.request().method() + ' ' + r.url().replace(/^https?:\/\/[^/]+/, '')) });
    await p.goto(U + '#/machines'); await p.waitForSelector('#app:not([hidden])'); await p.waitForSelector('.pc'); await sleep(800); return { ctx, p };
  }
  let { ctx, p } = await page();
  /* liste */
  const cnt = await p.$$eval('#mf button .n', e => e.map(x => x.textContent).join(','));
  ok('filtres avec comptes (Toutes 4, En ligne 3, Occupées 1, Hors ligne 1, Favoris 0)', cnt === '4,3,1,1,0', cnt);
  ok('une seule vue par machine : 4 .pc, pas de table d’ensemble', (await p.locator('.pc').count()) === 4 && (await p.locator('#ov, table.ov').count()) === 0);
  ok('#gt débit de parties', /Parties : /.test(await p.textContent('#gt')));
  ok('#am visible, #au visible avec « Mises à jour du worker » et #auauto', await p.isVisible('#am') && (await p.innerText('#au')).includes('Mises à jour du worker') && await p.isVisible('#auauto'));
  ok('états cohérents : PC salon seul « Hors ligne » dans la liste', (await p.locator('.pc[data-state=offline]').count()) === 1 && (await p.locator('.pc:has-text("Hors ligne")').count()) === 1);
  await p.click('#mf [data-f=busy]'); await sleep(300); ok('filtre Occupées : 1 machine (MSI)', (await p.locator('.pc').count()) === 1 && (await p.innerText('.pc')).includes('MSI'));
  await p.click('#mf [data-f=off]'); await sleep(300); ok('filtre Hors ligne : PC salon', (await p.innerText('#fl')).includes('PC salon') && (await p.locator('.pc').count()) === 1);
  await p.click('#mf [data-f=all]'); await sleep(300);
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=fav]'); await sleep(700); ok('favori : compte Favoris 1 et cloud-ovh-1 en tête', (await p.innerText('#mf [data-f=fav]')).includes('1') && (await p.locator('.pc >> nth=0').innerText()).includes('cloud-ovh-1'));
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=fav]'); await sleep(500);
  /* T4 : pause d'une machine libre en 1 action (interrupteur), sans confirmation */
  let sw = p.locator('.pc:has-text("cloud-ovh-1") [data-act=pc-sw]'); await sw.click(); await sleep(1200);
  ok('T4 pause libre : 1 clic, aucune confirmation, serveur paused', (await p.locator('.dlg').count()) === 0 && (await wk(p, 'cloud-ovh-1')).paused === true);
  await sw.click(); await sleep(1200); ok('T4 reprise libre : 1 clic, serveur resumed', (await wk(p, 'cloud-ovh-1')).paused === false);
  /* machine occupée : confirmation avec la conséquence */
  await p.click('.pc:has-text("MSI") [data-act=pc-sw]'); await p.waitForSelector('.dlg'); const tx = await p.innerText('.dlg');
  ok('pause occupée : confirmation nomme la tâche et l’avancement', /Entraînement PPO it5/.test(tx) && /212\/300/.test(tx), tx.replace(/\s+/g, ' ').slice(0, 140));
  await p.click('.dlg button:has-text("Garder")'); await sleep(500); ok('Garder : MSI toujours active', (await wk(p, 'MSI')).paused === false);
  await p.click('.pc:has-text("MSI") [data-act=pc-sw]'); await p.waitForSelector('.dlg'); await p.click('.dlg .btn.pri'); await sleep(1200); ok('pause occupée confirmée : serveur paused', (await wk(p, 'MSI')).paused === true);
  await p.click('.pc:has-text("MSI") [data-act=pc-sw]'); await sleep(1200); ok('reprise MSI (paused : pas de confirmation)', (await wk(p, 'MSI')).paused === false);
  /* fiche */
  await p.click('.pc:has-text("MSI") [data-act=mc-open]'); await p.waitForSelector('.drawer'); await sleep(900);
  const fi = await p.innerText('.drawer'); ok('fiche : état en grand, tâche, Moteur, 3 interrupteurs, matériel, agent, zone dangereuse', /Occupée/.test(fi) && /Entraînement PPO/.test(fi) && /Moteur/.test(fi) && /Recevoir des tâches/.test(fi) && /Démarrage automatique/.test(fi) && /Recevoir les versions en essai/.test(fi) && /Matériel/.test(fi) && /Agent/.test(fi) && /Zone dangereuse/.test(fi));
  ok('fiche : 4 onglets', (await p.locator('.drawer [role=tab]').allInnerTexts()).join('|') === 'Résumé|Performances|Journal|Mises à jour');
  await p.click('.drawer [data-tab=perf]'); await sleep(1400); ok('onglet Performances : jauges et historique', (await p.locator('.drawer .gauge').count()) >= 4 && (await p.innerText('.drawer')).includes('Historique matériel'));
  await p.click('.drawer [data-tab=log]'); await sleep(1200); ok('onglet Journal : événements de la machine', (await p.locator('.drawer .mc-evr').count()) >= 1, String(await p.locator('.drawer .mc-evr').count()));
  await p.click('.drawer [data-tab=upd]'); await sleep(900); ok('onglet Mises à jour : agent et interrupteur', (await p.innerText('.drawer')).includes('Mise à jour automatique') && (await p.innerText('.drawer')).includes('Mettre à jour maintenant'));
  await p.click('.drawer [data-tab=resume]'); await sleep(500);
  /* interrupteur de la fiche : Recevoir les versions en essai (confirmation) */
  await p.click('.drawer [data-do=canary]'); await p.waitForSelector('.dlg'); ok('canary : confirmation « Recevoir les versions en essai »', (await p.innerText('.dlg')).includes('Recevoir les versions en essai'));
  await p.click('.dlg button:has-text("Garder")'); await sleep(400); ok('Garder : canary inchangé', (await wk(p, 'MSI')).canary === false && (await p.locator('.drawer').count()) === 1, 'tiroir toujours ouvert après la confirmation');
  await p.click('.drawer [data-do=canary]'); await p.waitForSelector('.dlg'); await p.click('.dlg .btn.pri'); await sleep(1500); ok('canary confirmé : serveur canary=true, interrupteur allumé', (await wk(p, 'MSI')).canary === true && (await p.getAttribute('.drawer [data-do=canary]', 'aria-checked')) === 'true');
  await p.click('.drawer [data-do=canary]'); await p.waitForSelector('.dlg'); await p.click('.dlg .btn.pri'); await sleep(1300); ok('canary désactivé', (await wk(p, 'MSI')).canary === false);
  /* P2-1 : réparer le moteur d'une machine occupée annonce la conséquence */
  await p.click('.drawer [data-act=pc-menu]'); await p.click('[role=menuitem]:has-text("moteur")'); await p.waitForSelector('.dlg'); const rt = await p.innerText('.dlg');
  ok('P2-1 : moteur d’une machine occupée annonce la tâche remise en file', /Entraînement PPO it5.*remise en file/s.test(rt), rt.replace(/\s+/g, ' ').slice(0, 220));
  await p.click('.dlg button:has-text("Garder")'); await sleep(400); ok('Garder : aucune installation lancée pour MSI', !(await wk(p, 'MSI')).runtime_job);
  await p.click('.drawer [data-act=pc-menu]'); await p.click('[role=menuitem]:has-text("moteur")'); await p.waitForSelector('.dlg'); await p.click('.dlg .btn.pri'); await sleep(1800);
  const m1 = await wk(p, 'MSI'); ok('réinstaller confirmé : MSI mise en pause puis demande envoyée', m1.paused === true && m1.runtime_job && ['pending', 'sent', 'running'].includes(m1.runtime_job.status), JSON.stringify(m1.runtime_job && m1.runtime_job.status));
  ok('suivi de l’installation ouvert (tiroir moteur avec étapes)', (await p.innerText('.drawer >> nth=-1')).includes('Moteur de MSI') && (await p.locator('.mc-step').count()) === 5);
  ok('Annuler la demande présent (admin) puis effet', (await p.locator('[data-rtc]').count()) === 1); await p.click('[data-rtc]'); await sleep(1500); ok('demande annulée côté serveur', !['pending', 'sent'].includes((await wk(p, 'MSI')).runtime_job?.status || 'x'), (await wk(p, 'MSI')).runtime_job?.status);
  await p.keyboard.press('Escape'); await sleep(300); await p.keyboard.press('Escape'); await sleep(400);
  await p.click('.pc:has-text("MSI") [data-act=pc-sw]'); await sleep(1200); ok('MSI reprise', (await wk(p, 'MSI')).paused === false);
  /* menu de la liste (PC) : tous les libellés */
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=pc-menu]'); const items = (await p.locator('.menu [role=menuitem]').allInnerTexts()).map(s => s.trim());
  const want = ['Détails de la machine', 'Réinstaller le moteur', 'Créer une tâche pour cette machine', 'Mettre en pause', 'Mode et performances', 'Console à distance', 'Redémarrer le worker', 'Mettre à jour le worker', 'Renommer…', 'Recevoir les versions en essai', 'Copier le lien'];
  ok('menu « … » : 11 entrées attendues', want.every(x => items.includes(x)), items.join(' | ')); await p.keyboard.press('Escape');
  /* chaque entrée */
  async function viaMenu(card, label, wait) { await p.click(`.pc:has-text("${card}") [data-act=pc-menu]`); await p.click(`.menu [role=menuitem]:has-text("${label}")`); await p.waitForSelector(wait, { timeout: 6000 }); }
  await viaMenu('cloud-ovh-1', 'Détails', '.drawer'); ok('menu Détails ouvre la fiche', (await p.innerText('.drawer')).includes('cloud-ovh-1')); await p.keyboard.press('Escape'); await sleep(300);
  await viaMenu('cloud-ovh-1', 'Créer une tâche', '.dlg'); ok('menu Créer une tâche pour cette machine : feuille de création', (await p.innerText('.dlg')).length > 50); await p.keyboard.press('Escape'); await sleep(300);
  await viaMenu('cloud-ovh-1', 'Mode et performances', '#pf'); ok('menu Mode et performances : dialogue', true);
  await p.selectOption('#pf [name=profile]', 'eco'); await p.click('#pf button[type=submit], .dlg button[type=submit]'); await sleep(1200); ok('Appliquer au PC : réglage envoyé (serveur)', JSON.stringify((await api(p, '/api/v1/x/perf/' + (await wk(p, 'cloud-ovh-1')).id)).want || {}).includes('eco'));
  await viaMenu('cloud-ovh-1', 'Mode et performances', '#pf'); const hasCancel = await p.locator('#pf [data-cancel]').count(); ok('dialogue perf : Annuler la demande présent quand une demande attend', hasCancel === 1); if (hasCancel) { await p.click('#pf [data-cancel]'); await sleep(1000); ok('demande perf annulée', !(await api(p, '/api/v1/x/perf/' + (await wk(p, 'cloud-ovh-1')).id)).want) } else await p.keyboard.press('Escape'); await sleep(300);
  await viaMenu('cloud-ovh-1', 'Console à distance', '#rc'); ok('menu Console à distance : dialogue, data-copy all', (await p.locator('button[data-copy=all]').count()) === 1); await p.keyboard.press('Escape'); await sleep(300);
  await viaMenu('cloud-ovh-1', 'Redémarrer', '.dlg'); ok('Redémarrer le worker : confirmation', (await p.innerText('.dlg')).includes('Redémarrer')); await p.click('.dlg button:has-text("Garder")'); await sleep(300);
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=pc-menu]'); await p.click('.menu [role=menuitem]:has-text("Mettre à jour le worker")'); await sleep(900); ok('Mettre à jour le worker : demande (toast, aucune erreur bloquante)', (await p.locator('.toast').count()) >= 1, (await p.locator('.toast').allInnerTexts()).join(' / '));
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=pc-menu]'); await p.click('.menu [role=menuitem]:has-text("Copier le lien")'); await sleep(500); const link = await p.evaluate(() => navigator.clipboard.readText()); ok('Copier le lien : adresse avec ?m=', /#\/machines\?m=w_/.test(link), link);
  /* renommer */
  await viaMenu('cloud-ovh-1', 'Renommer', '#rn'); await p.fill('#rn input[name=name]', 'cloud-renommé'); await p.click('#rn button[type=submit]'); await sleep(1300); ok('Renommer : serveur et liste', (await wk(p, 'cloud-renommé')) && (await p.innerText('#fl')).includes('cloud-renommé'));
  await viaMenu('cloud-renommé', 'Renommer', '#rn'); await p.fill('#rn input[name=name]', 'cloud-ovh-1'); await p.click('#rn button[type=submit]'); await sleep(1200);
  /* ouverture par lien ?m= */
  const wid = (await wk(p, 'PC salon')).id; await p.evaluate(id => { location.hash = '#/machines?m=' + id }, wid); await sleep(900); ok('lien ?m= ouvre la fiche', (await p.locator('.drawer').count()) === 1 && (await p.innerText('.drawer')).includes('PC salon'));
  const sal = await p.innerText('.drawer'); ok('PC salon : Hors ligne, moteur « Installation en cours », interrupteur Recevoir des tâches grisé', /Hors ligne/.test(sal) && /Installation en cours/.test(sal) && (await p.isDisabled('.drawer [data-do=recv]')));
  ok('PC salon : pas de « Arrêter le worker » (hors ligne), Révoquer présent', !/Arrêter le worker/.test(sal) && /Révoquer PC salon/.test(sal));
  await p.click('.drawer [data-do=eng-follow]'); await p.waitForSelector('[data-rtlog]'); ok('Suivre l’installation : journal, pilote 581.15', (await p.innerText('[data-rtlog]')).includes('Collecting torch') && (await p.innerText('.drawer >> nth=-1')).includes('pilote 581.15')); await p.keyboard.press('Escape'); await sleep(300); await p.keyboard.press('Escape'); await sleep(300);
  /* zone dangereuse : Arrêter (MSI) et Révoquer avec confirmation qui nomme la conséquence */
  await p.click('.pc:has-text("MSI") [data-act=mc-open]'); await p.waitForSelector('.drawer'); await sleep(600);
  await p.click('.drawer [data-do=stop]'); await p.waitForSelector('.dlg'); ok('Arrêter le worker : confirmation avec conséquence', /tâche/i.test(await p.innerText('.dlg'))); await p.click('.dlg button:has-text("Garder")'); await sleep(400); ok('Garder : MSI pas en arrêt', !(await wk(p, 'MSI')).stopping);
  await p.click('.drawer [data-do=revoke]'); await p.waitForSelector('.dlg'); const rv = await p.innerText('.dlg'); ok('Révoquer : confirmation avec conséquence et retour à Machines › Révoquées', /ne pourra plus se connecter/.test(rv) && /Révoquées/.test(rv), rv.replace(/\s+/g, ' ').slice(0, 160)); await p.click('.dlg button:has-text("Garder")'); await sleep(300); ok('après la confirmation, la fiche est toujours là', (await p.locator('.drawer').count()) === 1);
  await p.keyboard.press('Escape'); await sleep(300);
  /* révoquer cloud-ovh-1 réellement, puis Révoquées / Réautoriser */
  await p.click('.pc:has-text("cloud-ovh-1") [data-act=pc-menu]'); await p.click('.menu [role=menuitem]:has-text("Détails")'); await p.waitForSelector('.drawer'); await p.click('.drawer [data-do=revoke]'); await p.waitForSelector('.dlg'); await p.click('.dlg .btn.dng'); await sleep(2200);
  ok('Révoquer confirmé : la fiche se ferme', (await p.locator('.drawer').count()) === 0);
  ok('Révoquer confirmé : section Révoquées avec cloud-ovh-1', (await p.innerText('#rv')).includes('Révoquées') && (await p.innerText('#rv')).includes('cloud-ovh-1') && (await p.locator('.pc').count()) === 3);
  await p.click('#rv [data-act=wallow]'); await sleep(1800); ok('Réautoriser : machine revenue dans la liste, section Révoquées disparue', (await p.locator('.pc').count()) === 4 && (await p.locator('#rv').innerText()) === '');
  /* #au : mise à jour automatique (effet serveur) et groupe À mettre à jour (réponse simulée) */
  const before = (await api(p, '/api/v1/x/agent')).auto; await p.click('#auauto'); await sleep(900); ok('Mise à jour automatique : bascule côté serveur', (await api(p, '/api/v1/x/agent')).auto === !before); await p.click('#auauto'); await sleep(700);
  await p.route('**/api/v1/x/agent', r => r.fetch().then(async x => { const j = await x.json(); j.latest = { agent: '3.3', version: 'abcdef123456' }; j.workers = j.workers.map(w => w.name === 'Portable Aubin' || w.name === 'PC salon' ? { ...w, state: 'en_attente' } : w); r.fulfill({ response: x, json: j }) }));
  await p.evaluate(() => window.dispatchEvent(new CustomEvent('ofsi:refresh'))); await sleep(1500);
  const au = await p.innerText('#au'); ok('groupe À mettre à jour : « 2 machines à mettre à jour », une seule pilule principale, boutons Mettre à jour', /2 machines à mettre à jour/.test(au) && (await p.locator('#au .btn.pri').count()) === 1 && (await p.locator('#au [data-au]').count()) === 2, au.replace(/\s+/g, ' ').slice(0, 200));
  await p.unroute('**/api/v1/x/agent');
  /* ajout d'un ordinateur : 3 actions, aucune saisie */
  const nTok = (await api(p, '/api/v1/enroll-tokens')).length; let clicks = 0;
  await p.click('#am'); clicks++; await p.waitForSelector('.dlg input[name=label]'); ok('T5 étape 1 : nom proposé en grisé (placeholder), champ non obligatoire', (await p.getAttribute('.dlg input[name=label]', 'placeholder')) === 'Ordinateur 5' && !(await p.getAttribute('.dlg input[name=label]', 'required') !== null));
  await p.click('.dlg button[type=submit]'); clicks++; await p.waitForSelector('#ec'); ok('T5 étape 2 : code OFSI1-…', (await p.inputValue('#ec')).startsWith('OFSI1-'));
  ok('jeton créé côté serveur avec le nom proposé', (await api(p, '/api/v1/enroll-tokens')).length === nTok + 1 && JSON.stringify(await api(p, '/api/v1/enroll-tokens')).includes('Ordinateur 5'));
  ok('Envoyer au PC absent sans navigator.share (Copier seul)', (await p.locator('#cs').count()) === 0);
  await p.click('#cc'); clicks++; await sleep(400); const cp = await p.evaluate(() => navigator.clipboard.readText()); ok('Copier : le code est dans le presse-papiers (3 actions au total : ' + clicks + ')', cp.startsWith('OFSI1-') && clicks === 3);
  ok('lien OFSI-Setup absent (releases_url vide)', (await p.locator('.mc-dl').count()) === 0);
  await p.click('.dlg .btn.pri'); await sleep(400); ok('Terminé ferme', (await p.locator('.dlg').count()) === 0);
  await ctx.close();
  /* navigator.share présent */
  ({ ctx, p } = await page()); await p.evaluate(() => { window.__shared = null; navigator.share = d => { window.__shared = d; return Promise.resolve() } });
  await p.click('#am'); await p.fill('.dlg input[name=label]', 'Bureau'); await p.click('.dlg button[type=submit]'); await p.waitForSelector('#cs'); await p.click('#cs'); await sleep(300); const sh = await p.evaluate(() => window.__shared);
  ok('Envoyer au PC : navigator.share appelé avec le code', sh && sh.text.startsWith('OFSI1-') && sh.title === 'Code OFSI'); await ctx.close();
  /* tuiles iPhone : ouverture, interrupteur, débordement */
  for (const w of [360, 390, 430]) {
    ({ ctx, p } = await page(T, w, 800)); const sc = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]); ok(`liste ${w} px : pas de débordement`, sc[0] <= sc[1], sc.join('/'));
    await p.click('.pc:has-text("PC salon") [data-act=mc-open]'); await p.waitForSelector('.drawer'); await sleep(800); const s2 = await p.evaluate(() => { const tb = document.querySelector('.drawer .tabs'); return [document.documentElement.scrollWidth, innerWidth, Math.max(...[...document.querySelectorAll('.drawer *')].filter(e => !e.closest('.tabs')).map(e => e.getBoundingClientRect().right)), tb.scrollWidth, tb.clientWidth] }); ok(`fiche ${w} px : rien ne dépasse, quatre onglets visibles sans défilement`, s2[0] <= s2[1] && s2[2] <= s2[1] + 1 && s2[3] <= s2[4], s2.join('/'));
    const small = await p.evaluate(() => [...document.querySelectorAll('.drawer button:not([hidden]), .fleet button:not([hidden]), #am, #mf button')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.height < 43.5 || (r.width < 43.5 && !e.classList.contains('sw'))) }).map(e => e.textContent.trim().slice(0, 20) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height)));
    ok(`cibles ≥ 44 px à ${w} px`, small.length === 0, small.join(' ; ')); await ctx.close();
  }
  /* lecture seule */
  ({ ctx, p } = await page(R)); ok('lecture seule : Ajouter un ordinateur masqué, interrupteurs masqués', !(await p.isVisible('#am')) && (await p.locator('.pc [data-act=pc-sw]:visible').count()) === 0);
  await p.click('.pc:has-text("MSI") [data-act=mc-open]'); await p.waitForSelector('.drawer'); await sleep(700); const ro = await p.innerText('.drawer'); ok('lecture seule : fiche avec mention, interrupteurs désactivés, pas de zone dangereuse', /Lecture seule/.test(ro) && (await p.isDisabled('.drawer [data-do=recv]')) && !/Zone dangereuse/.test(ro));
  await p.click('.drawer [data-act=pc-menu]'); const ri = (await p.locator('.menu [role=menuitem]').allInnerTexts()).join('|'); ok('lecture seule : le menu ne propose que « Copier le lien »', ri.trim() === 'Copier le lien', ri); await ctx.close();
  const okHttp = h => /\/x\/agent\/update$/.test(h);   /* refus attendu du serveur de démonstration : aucune version approuvée ne contient d'agent */
  console.log('réponses HTTP >= 400 :', JSON.stringify(http)); const bad = errs.filter(e => !(/status of 400/.test(e) && http.some(okHttp))); ok('zéro erreur de console / de page (hors le refus 400 de /x/agent/update, réponse du serveur de démonstration)', bad.length === 0 && http.every(okHttp), bad.join(' ; ')); await b.close();
  const ko = res.filter(r => !r[1]); console.log(`\n${res.length - ko.length}/${res.length} OK`); require('fs').writeFileSync(__dirname + '/parcours-out.json', JSON.stringify(res, null, 1)); process.exit(ko.length ? 1 : 0);
})().catch(e => { console.log('FATAL', e); process.exit(2) });
