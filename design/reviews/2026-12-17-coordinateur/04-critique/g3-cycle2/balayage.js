// Balayage : chaque vue × thème × largeur ; chaque état ; feuilles ouvertes ; mesures (débordement, rognage, cibles, flous, console).
const { chromium, open, MEASURE, logger, OUT, path } = require('./lib');
const log = logger('balayage.log');
const VIEWS = ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'preferences', 'connexion'];
const OLD = ['entrainements', 'experiences', 'comparateur', 'arene', 'modeles', 'donnees', 'admin'];
const errs = [];
(async () => {
  const b = await chromium.launch();
  const issues = [];
  const rec = (ctx, m) => {
    if (m.overflow) issues.push(`${ctx} DÉBORDEMENT scrollWidth ${m.scrollW} > ${m.vw}`);
    m.clipped.forEach((c) => issues.push(`${ctx} ROGNÉ « ${c.t} » de ${c.over} px (${c.clip})`));
    m.small.forEach((s) => issues.push(`${ctx} CIBLE < 44 effective : ${s.el} « ${s.name} » ${s.w}×${s.h}`));
  };
  const sizes = [[390, 844, true], [360, 780, true], [430, 932, true], [1280, 800, false]];
  for (const [w, h, mob] of sizes) {
    for (const th of ['sombre', 'clair']) {
      for (const v of VIEWS) {
        const p = await open(b, { w, h, mobile: mob, qs: 'theme=' + th, hash: v, errs });
        // page entière : mesurer à plusieurs positions de défilement (mobile)
        const H = await p.evaluate(() => document.documentElement.scrollHeight);
        const blurMax = [];
        for (let y = 0; y < (mob ? H : 1); y += 600) {
          await p.evaluate((yy) => scrollTo(0, yy), y); await p.waitForTimeout(120);
          const m = await p.evaluate(MEASURE); rec(`${w} ${th} #${v} y=${y}`, m); blurMax.push(m.blur.length);
        }
        if (w === 390 || w === 1280) { await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(150); await p.screenshot({ path: path.join(OUT, `vue-${w === 390 ? 'm' : 'd'}-${th}-${v}.png`), fullPage: mob }); }
        log(`${w}×${h} ${th} #${v} hauteur ${H} flous max ${Math.max(...blurMax)}`);
        await p.context().close();
      }
    }
  }
  // Anciennes routes
  for (const o of OLD) { const p = await open(b, { qs: 'theme=sombre', hash: o, errs }); log(`ancienne route #${o} → ${await p.evaluate(() => location.hash + ' / ' + NC.S.view + ' / rtab=' + NC.S.rtab + ' / sel=' + NC.S.sel)}`); await p.context().close(); }
  // États
  for (const e of ['chargement', 'calme', 'erreur', 'horsligne', 'lecture', 'ancien']) {
    for (const [w, h, mob] of [[390, 844, true], [1280, 800, false]]) {
      for (const v of ['accueil', 'taches', 'machines', 'resultats']) {
        const p = await open(b, { w, h, mobile: mob, qs: `theme=sombre&etat=${e}`, hash: v, errs });
        const m = await p.evaluate(MEASURE); rec(`${w} état=${e} #${v}`, m);
        const info = await p.evaluate(() => ({ titre: (document.querySelector('h1') || {}).textContent, fresh: (document.querySelector('.fresh, .banner') || {}).textContent, ro: (document.querySelector('.ro-tag') || {}).textContent, skel: document.querySelectorAll('.skel').length, ecritsGrises: [...document.querySelectorAll('[data-w]')].filter((x) => x.disabled).length + '/' + document.querySelectorAll('[data-w]').length }));
        log(`état ${e} ${w} #${v} :`, info);
        if (v === 'accueil' || e === 'horsligne') await p.screenshot({ path: path.join(OUT, `etat-${w === 390 ? 'm' : 'd'}-${e}-${v}.png`) });
        if (e === 'chargement' && v === 'accueil') { await p.waitForTimeout(2600); log('   après 2,6 s :', await p.evaluate(() => (document.querySelector('h1') || {}).textContent)); }
        if (e === 'erreur' && v === 'accueil') {
          await p.locator('#todo-eval [data-a="retry"]').click(); await p.waitForTimeout(300);
          log('   1re relance :', await p.evaluate(() => ({ err: (document.querySelector('.err') || {}).textContent, bouton: document.querySelector('#todo-eval [data-a="retry"]').textContent.trim(), todos: NC.todos().length })));
          await p.screenshot({ path: path.join(OUT, `etat-${w === 390 ? 'm' : 'd'}-erreur-apres-relance.png`) });
          await p.locator('#todo-eval [data-a="retry"]').click(); await p.waitForTimeout(300);
          log('   2e relance :', await p.evaluate(() => ({ todos: NC.todos().length, toast: document.getElementById('toast-m').textContent })));
        }
        if (e === 'horsligne' && v === 'accueil') log('   boutons non grisés visibles :', await p.evaluate(() => [...document.querySelectorAll('#app button:not([disabled])')].filter((x) => x.offsetParent).map((x) => (x.innerText || x.getAttribute('aria-label')).trim().slice(0, 25))));
        await p.context().close();
      }
    }
  }
  // Feuilles ouvertes sur iPhone (mesures + flous), dans les deux thèmes
  const sheets = [['detail', 'eval'], ['detail', 'ppo'], ['detail', 'm:msi'], ['detail', 'm:pcsalon'], ['detail', 'r:prof'], ['detail', 'r:duel'], ['detail', 'r:ckpt'], ['detail', 'lot1'], ['detail', 'prof'], ['detail', 'replay'], ['newtask'], ['add'], ['approve'], ['ailleurs'], ['search'], ['creer'], ['compte'], ['replay', 1], ['rviews'], ['more', 'eval'], ['prio', 'lot1'], ['pause-msi'], ['revoke-m', 'msi'], ['detail', 'm:cloud'], ['detail', 'x:it5'], ['engine', 'cloud'], ['install', 'cloud'], ['perf', 'msi'], ['console', 'msi'], ['rename', 'msi'], ['send'], ['keys'], ['classall'], ['codever', 'lot1'], ['trial'], ['campagne'], ['planifier'], ['more', 'm:pcsalon'], ['autostart', 'cloud']];
  for (const th of ['sombre', 'clair']) {
    for (const [w, h] of [[390, 844], [360, 780]]) {
      for (const [k, id] of sheets) {
        const p = await open(b, { w, h, qs: 'theme=' + th, errs });
        await p.evaluate(([kk, ii]) => { if (kk === 'detail') NC.openDetail(ii); else NC.openLayer({ k: kk, id: ii }); }, [k, id]); await p.waitForTimeout(600);
        const m = await p.evaluate(MEASURE); rec(`${w} ${th} feuille ${k}:${id || ''}`, m);
        const geo = await p.evaluate(() => { const s = document.querySelector('#layer .sheet'); const r = s.getBoundingClientRect(); return { haut: Math.round(r.top), bas: Math.round(r.bottom), defile: s.scrollHeight > s.clientHeight + 2 || (s.querySelector('.d-body') && s.querySelector('.d-body').scrollHeight > s.querySelector('.d-body').clientHeight + 2) }; });
        log(`feuille ${w} ${th} ${k}:${id || ''} flous ${m.blur.length} (${m.blur}) géométrie`, geo);
        if (w === 390 && (th === 'sombre' || ['detail'].includes(k) && id === 'ppo' || k === 'approve' || k === 'newtask')) await p.screenshot({ path: path.join(OUT, `feuille-${th}-${k}-${String(id || '').replace(':', '')}.png`) });
        await p.context().close();
      }
    }
  }
  // Flous pendant le défilement et avec feuille sur l'accueil
  const p = await open(b, { qs: 'theme=sombre', errs });
  await p.evaluate(() => scrollTo(0, 700)); await p.waitForTimeout(300); log('flous accueil défilé :', await p.evaluate(() => MEASURE_BLUR()).catch(async () => (await p.evaluate(MEASURE)).blur));
  await p.screenshot({ path: path.join(OUT, 'm-accueil-defile.png') });
  await p.evaluate(() => NC.openLayer({ k: 'more', id: 'eval' })); await p.waitForTimeout(500); log('flous accueil défilé + petite feuille :', (await p.evaluate(MEASURE)).blur);
  await p.screenshot({ path: path.join(OUT, 'm-accueil-defile-feuille.png') });
  await p.context().close();

  log('\n== PROBLÈMES (' + issues.length + ')');
  const uniq = {}; issues.forEach((i) => { const k = i.replace(/^\d+ (sombre|clair) /, '').replace(/ y=\d+/, ''); uniq[k] = (uniq[k] || []).concat(i.split(' ').slice(0, 2).join(' ')); });
  Object.entries(uniq).forEach(([k, v]) => log(`${k}   [${[...new Set(v)].join(', ')}]`));
  log('== Erreurs console :', errs.length ? errs : 'aucune');
  await b.close();
})().catch((e) => { log('ERREUR SCRIPT', e.stack); process.exit(1); });
