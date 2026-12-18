// Critères d'acceptation T1 à T6 : taps comptés sur l'application réelle à 390 × 844 (écran tactile), serveur de démonstration neuf
const { open, api, go, ok } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390, h: 844 }); let taps = 0; const rows = [];
  const tap = async (sel, opts) => { taps++; await p.locator(sel).first().click(opts); await p.waitForTimeout(500) };
  const start = async () => { taps = 0 }, end = (t, tapsN, notes) => { rows.push([t, tapsN, notes]); console.log(t.padEnd(46), String(tapsN).padStart(2), 'taps', notes) };
  const inView = async sel => p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) } }, sel);
  // T1
  await go(p, '#/accueil'); await p.evaluate(() => scrollTo(0, 0)); const v = await inView('.verdict'), c = await inView('.todo');
  end('T1 verdict + premier élément à traiter', 0, `verdict y=${v.top}-${v.bottom}, 1er élément y=${c.top}-${c.bottom} (cible : < 600, 0 défilement) ${c.top < 600 ? 'OK' : 'KO'}`);
  // T2 cause lisible
  const cause = await p.locator('.todo .cause').first().innerText(); end('T2 lire la cause d’un échec', 0, `cause visible sur la carte : « ${cause.slice(0, 40)}… » (cible 1)`);
  const PART = process.argv[2] || 'a';
  if (PART === 'a') { // relancer en 1 tap
    await start(); await tap('.todo [data-do=retry]'); await p.waitForTimeout(700); const S = await api(p, '/api/v1/status'); end('T2 relancer la tâche échouée', taps, `1 tap sur la carte, échouées côté serveur : ${S.tasks.failed || 0}, alerte retirée de l’accueil : ${(await p.locator('.todo [data-do=retry]').count()) === 0} (cible 2)`); }
  if (PART === 'b') {
    await start(); await tap('.todo [data-do=more]'); await tap('.menu >> text=Relancer ailleurs'); await p.waitForSelector('.dlg'); const pre = await p.locator('.dlg [role=radio][aria-checked=true]').innerText();
    const btn = p.locator('.dlg footer button.pri, .dlg button[type=submit]').first(); const lab = await btn.innerText(); taps++; await btn.click(); await p.waitForTimeout(900); end('T2 relancer sur une autre machine', taps, `présélection « ${pre.split('\n')[0]} », bouton « ${lab} » (cible 4)`); }
  if (PART === 'c') { // T3 entraînement, résultat d'éval
    await go(p, '#/accueil'); await p.evaluate(() => scrollTo(0, 0)); const h = await inView('.hero'), txt = await p.locator('.hero').innerText();
    end('T3 voir l’entraînement en cours', 0, `bloc « En cours » y=${h.top}-${h.bottom}, ${/\d+ ?%/.test(txt) ? 'avancement' : 'SANS avancement'}, ${/Fin (vers|dans)/.test(txt) ? 'fin estimée' : 'SANS fin'}, ${(await p.locator('.hero .curve').count()) ? 'courbe' : 'SANS courbe'} (cible 0 à 1 tap, sans défiler)`);
    await start(); await tap('#tabbar [data-s=resultats]'); await p.waitForSelector('table.t tbody tr, .ev-card, [data-ev]', { timeout: 6000 }).catch(() => { }); const first = p.locator('#view [data-act], #view tr.rw, #view .ev-row, #view .card button').first(); 
    console.log('   page Résultats :', (await p.locator('#view').innerText()).replace(/\n+/g, ' | ').slice(0, 200)); }
  if (PART === 'd') { // T4 pause
    await go(p, '#/accueil'); const S = await api(p, '/api/v1/status'), free = S.workers.find(w => w.online && !w.paused && !w.task), busy = S.workers.find(w => w.online && !w.paused && w.task);
    await start(); await tap(`[data-machine="${free.id}"] [data-act=pc-sw]`); end('T4 pause d’une machine libre (depuis l’accueil)', taps, `sans confirmation, message avec Annuler (cible 2)`);
    await start(); await tap(`[data-machine="${busy.id}"] [data-act=pc-sw]`); await tap('.dlg button:has-text("Mettre en pause")'); end('T4 pause d’une machine occupée', taps, `confirmation qui nomme la tâche (cible 3)`); }
  if (PART === 'e') { // T5 ajout
    await start(); await tap('#fab'); await tap('.dlg [data-c=machine]'); await tap('.dlg button[type=submit]'); const code = await p.locator('.dlg #ec').inputValue(); end('T5 ajouter un ordinateur (code affiché)', taps, `0 saisie, code ${code.slice(0, 8)}… (cible 3)`);
    await tap('.dlg #cc'); end('T5 … et copier le code', taps, ''); }
  if (PART === 'f') { // T6 approuver
    await start(); await tap('.todo [data-slide] .slide-k'); await p.waitForSelector('.dlg [data-yes]'); await tap('.dlg [data-yes]'); await p.waitForTimeout(800); const S = await api(p, '/api/v1/versions'); end('T6 approuver une version', taps, `élément à traiter → confirmation nommant la version → approuvée côté serveur : ${S.every(v => v.status === 'approved')} (cible 3)`); }
  await b.close(); })();
