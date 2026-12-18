const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms));
const U = 'http://127.0.0.1:8802/', T = 'admin-token-0123456789abcdef', R = 'read-token-0123456789abcdef'; const out = []; const ok = (n, c, x = '') => { out.push((c ? 'OK  ' : 'KO  ') + n + (x ? ' ' + x : '')) };
const api = async (p, body) => (await fetch(U + 'api/v1' + p, { method: body ? 'POST' : 'GET', headers: { Authorization: 'Bearer ' + T, 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) })).json();
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, permissions: ['clipboard-read', 'clipboard-write'] });
  await ctx.addInitScript(t => sessionStorage.setItem('ofsi_tok', t), T);
  const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()) });
  const tasks = () => api('/tasks?limit=100'); const byName = async n => (await tasks()).find(t => t.name.startsWith(n));
  const open = async n => { const t = await byName(n); await p.evaluate(i => location.hash = '#/taches/' + i, t.id); await p.waitForSelector('.drawer'); await sleep(700); return t };
  const close = async () => { await p.keyboard.press('Escape'); await sleep(300) };
  const toast = async () => (await p.locator('.toast').last().innerText().catch(() => ''));
  await p.goto(U + '#/taches'); await p.waitForSelector('.tk-r'); await sleep(800);
  for (const g of ['follow', 'running', 'ready', 'failed', 'done', 'fav', 'all', 'exp']) { await p.click(`#grp [data-g=${g}]`); await sleep(500); ok('groupe ' + g, await p.locator('#grp [data-g=' + g + '][aria-pressed=true]').count() === 1) }
  await p.click('#grp [data-g=all]'); await sleep(400); await p.fill('#tq', 'lot 2'); await sleep(300); ok('recherche', await p.locator('.tk-r').count() === 1); await p.fill('#tq', '');
  await p.click('.tk-r [data-act=fav] >> nth=0'); await sleep(500); await p.click('#grp [data-g=fav]'); await sleep(500); ok('favori', await p.locator('.tk-r').count() === 1); await p.click('.tk-r [data-act=fav] >> nth=0'); await sleep(300);
  // onglets
  await open('Entraînement PPO'); for (const t of ['metrics', 'logs', 'config', 'resume']) { await p.click(`.drawer [data-tab=${t}]`); await sleep(600) } ok('onglets', true);
  await p.click('.drawer [data-tab=metrics]'); await p.waitForSelector('.drawer .chart svg'); ok('métriques graphe', true);
  await p.click('.drawer [data-tab=resume]'); await sleep(400);
  await p.click('.drawer [data-do=copycfg]').catch(() => {}); // via menu
  await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Copier le lien'); await sleep(300); ok('copier lien', (await toast()).includes('Lien copié'));
  await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Copier la configuration'); await sleep(300); ok('copier config', (await toast()).includes('Configuration copiée'));
  await p.click('.drawer [data-do=suspend]'); await p.waitForSelector('.dlg'); await p.click('.dlg [data-no]'); await sleep(300); ok('suspendre: Garder', (await byName('Entraînement PPO')).status === 'running');
  await p.click('.drawer [data-do=suspend]'); await p.click('.dlg [data-yes]'); await sleep(1200); const st = (await byName('Entraînement PPO')).status; ok('suspendre: effet', st === 'suspending' || st === 'suspended', st);
  await p.click('.drawer [data-do=cancel]'); await p.click('.dlg [data-no]'); await sleep(300); ok('annuler: Garder', (await byName('Entraînement PPO')).status !== 'cancelled'); await close();
  // en file: priorité, version, suspendre, reprendre, ailleurs, annuler
  await open('Éval it5 lot 1'); await p.click('.drawer [data-do=priority]'); await p.fill('#pr input', '7'); await p.click('#pr button[type=submit]'); await sleep(1000); ok('priorité', (await byName('Éval it5 lot 1')).priority === 7);
  await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Version du code'); await p.waitForSelector('#vf'); await p.click('#vf button[type=submit]'); await sleep(900); ok('version', (await toast()).includes('Version enregistrée'));
  await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Choisir une machine'); await p.waitForSelector('#pl'); await p.click('#pl [data-v=best]'); await p.click('.dlg footer button[type=submit]'); await sleep(1000); ok('attribuer (meilleure)', (await byName('Éval it5 lot 1')).placement.best === true);
  await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Suspendre'); await p.click('.dlg [data-yes]'); await sleep(1000); ok('suspendre en file', (await byName('Éval it5 lot 1')).status === 'suspended');
  await p.click('.drawer [data-do=resume]'); await sleep(1000); ok('reprendre', ['waiting', 'ready'].includes((await byName('Éval it5 lot 1')).status));
  await p.click('.drawer [data-do=cancel]'); await p.click('.dlg [data-yes]'); await sleep(1000); ok('annuler: effet', (await byName('Éval it5 lot 1')).status === 'cancelled'); await close();
  // échouée : relancer ailleurs puis relancer
  await open('Éval it5 carte'); await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Relancer ailleurs'); await p.waitForSelector('#pl'); ok('ailleurs: incompatibles grisées', await p.locator('#pl .radio[aria-disabled=true]').count() >= 1);
  await p.evaluate(() => document.querySelector('#pl .radio[aria-disabled=true]').click()); ok('ailleurs: grisé non sélectionnable', (await p.locator('#pl [aria-checked=true]').getAttribute('data-v')) === 'auto');
  await p.click('.dlg footer button[type=submit]'); await sleep(1200); const f = await byName('Éval it5 carte'); ok('ailleurs: effet', f.status !== 'failed', f.status); await close();
  await open('Éval it5 lot 2'); // retry sur une autre échec : on en fabrique via copie
  await close();
  // copie d'une réussie
  const n0 = (await tasks()).length; await open('Éval professeur'); await p.click('.drawer [data-do=more]'); await p.click('.menu >> text=Relancer une copie'); await p.waitForSelector('#pl'); await p.click('.dlg footer button[type=submit]'); await sleep(1200); ok('copie', (await tasks()).length === n0 + 1); await close();
  // création
  await p.evaluate(() => location.hash = '#/taches'); await sleep(500); await p.click('#nt'); await p.waitForSelector('#mk'); await sleep(600);
  ok('créer: bouton dans le pied', await p.locator('.dlg > footer button[type=submit]').isVisible());
  await p.click('#sc [data-v=synthetic]'); await sleep(400); await p.fill('#mk [name=steps]', '9'); await p.click('#held'); await p.click('#chk'); await sleep(1200); ok('créer: vérifier en ligne', (await p.locator('#fs').innerText()).length > 3, await p.locator('#fs').innerText());
  await p.fill('#mk [name=taskname]', 'Test parcours'); await p.click('.dlg > footer button[type=submit]'); await sleep(1500); const nt = await byName('Test parcours'); ok('créer en pause', nt && nt.status === 'held', nt && nt.status); ok('créer: valeur enregistrée', nt && nt.params.steps === 9);
  ok('mémoire ofsi-form', await p.evaluate(() => !!JSON.parse(localStorage.getItem('ofsi-form') || 'null')?.parScénario?.synthetic));
  await p.click('#nt'); await p.waitForSelector('#mk'); await p.click('#sc [data-v=synthetic]'); await sleep(400); ok('créer: mémoire rouverte', (await p.inputValue('#mk [name=steps]')) === '9'); await close();
  // reprendre la tâche en pause
  await open('Test parcours'); await p.click('.drawer [data-do=resume]'); await sleep(1000); ok('reprendre en pause', (await byName('Test parcours')).status !== 'held'); await close();
  // expériences
  await p.evaluate(() => location.hash = '#/experiences'); await p.waitForSelector('.xp-card'); await sleep(600); await p.click('.xp-card >> nth=2'); await p.waitForSelector('.drawer');
  await p.click('.drawer [data-do=priority]'); await p.fill('#xpr input', '5'); await p.click('#xpr button[type=submit]'); await sleep(1000); ok('exp priorité', (await api('/status')).experiments.some(e => e.priority === 5));
  await p.click('.drawer [data-do=pause]'); await sleep(1000); ok('exp pause', (await api('/status')).experiments.some(e => e.status === 'paused'));
  await p.click('.drawer [data-do=resume]'); await sleep(1000); ok('exp reprise', !(await api('/status')).experiments.some(e => e.status === 'paused'));
  const hasCancel = await p.locator('.drawer [data-do=cancel]').count(); if (hasCancel) { await p.click('.drawer [data-do=cancel]'); await p.click('.dlg [data-no]'); ok('exp annuler: Garder', !(await api('/status')).experiments.some(e => e.status === 'cancelled')); await p.click('.drawer [data-do=cancel]'); await p.click('.dlg [data-yes]'); await sleep(1000); ok('exp annuler: effet', (await api('/status')).experiments.some(e => e.status === 'cancelled')) } else ok('exp annuler (absent: aucune tâche ouverte)', true);
  await close();
  await p.evaluate(() => location.hash = '#/entrainements'); await sleep(2000); await p.click('.tr-item[data-act=task]').catch(() => {}); await sleep(800); ok('entraînements: ouvre une tâche', await p.locator('.drawer').count() === 1); await close();
  // lecture seule
  const c2 = await b.newContext({ viewport: { width: 390, height: 844 } }); await c2.addInitScript(t => sessionStorage.setItem('ofsi_tok', t), R); const q = await c2.newPage(); await q.goto(U + '#/taches'); await q.waitForSelector('.tk-r'); await sleep(800);
  ok('lecture seule: #nt masqué', !(await q.locator('#nt').isVisible())); await q.locator('.tk-main').first().click(); await q.waitForSelector('.drawer'); await sleep(700); ok('lecture seule: aucun bouton d’écriture', (await q.locator('.drawer .admin-only:visible').count()) === 0);
  console.log(out.join('\n')); console.log('erreurs console:', JSON.stringify(errs)); await b.close();
})().catch(e => { console.log(out.join('\n')); console.error('FAIL', e.message); process.exit(1) });
