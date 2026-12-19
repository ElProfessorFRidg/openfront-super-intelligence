// Parcours réels des 6 tâches (iPhone 390x844 puis desktop 1280x800). Compte taps/clics et changements d'écran.
// Aucune action irréversible : la pause est annulée (Reprendre), les dialogues d'ajout/approbation sont refermés sans valider.
const { chromium } = require('playwright'); const fs = require('fs');
const U = 'http://127.0.0.1:8791', TOK = 'admin-token-0123456789abcdef', D = __dirname + '/shots/';
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch(); const log = [];
  for (const [w, h, tag] of [[390, 844, 'm'], [1280, 800, 'd']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: tag === 'm', hasTouch: tag === 'm' }); const p = await ctx.newPage();
    p.on('pageerror', e => log.push(`${tag} ERR ${e.message}`));
    let n = 0, scr = 0; const L = s => log.push(`${tag} ${s}`);
    const tap = async (sel, what) => { await p.click(sel, { timeout: 5000 }); n++; await sleep(700); L(`  tap ${n}: ${what}`) };
    const shot = async name => p.screenshot({ path: D + `${tag}-${name}.png` });
    const scrollTo = async sel => { const y = await p.evaluate(s => { const e = document.querySelector(s); if (!e) return -1; const r = e.getBoundingClientRect(); return Math.round(r.top + scrollY) }, sel); L(`  défilement jusqu'à ${sel} : y=${y}px`); return y };
    const reset = async (pg = 'accueil') => { n = 0; await p.evaluate(x => location.hash = '#/' + x, pg); await sleep(1200); await p.evaluate(() => scrollTo(0, 0)) };
    await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
    // T1 voir si tout tourne
    L('T1 voir si tout tourne'); await reset(); await shot('T1-accueil');
    await scrollTo('.alert'); 
    // T2 comprendre un échec
    L('T2 traiter un échec'); await reset();
    const alertLinks = await p.evaluate(() => [...document.querySelectorAll('.alert a, .alert [data-act=task]')].length); L(`  liens dans les alertes de l'accueil : ${alertLinks}`);
    if (tag === 'm') await tap('#tabbar a[data-p=taches]', 'onglet Tâches'); else await tap('#nav a[data-p=taches]', 'menu Tâches');
    await tap('[role=tab]:has-text("Échouées"), button:has-text("Échouées")', 'filtre Échouées');
    await tap('#view tr.rw >> nth=0', 'ligne de la tâche échouée'); await shot('T2-tiroir');
    await tap('.drawer [role=tab]:has-text("Journal"), .drawer button:has-text("Journal")', 'onglet Journal du tiroir'); await shot('T2-journal');
    const acts = await p.evaluate(() => [...document.querySelectorAll('.drawer footer button, .drawer .foot button')].map(x => x.innerText.trim())); L(`  actions du tiroir : ${JSON.stringify(acts)}`);
    await tap('.drawer button:has-text("Relancer")', 'Relancer sur…'); await shot('T2-relancer'); await p.keyboard.press('Escape'); await sleep(300); await p.keyboard.press('Escape'); await sleep(300);
    // T3 entraînement en cours
    L('T3 entraînement en cours'); await reset();
    if (tag === 'm') await tap('#tabbar a[data-p=entrainements]', 'onglet Entraîn.'); else await tap('#nav a[data-p=entrainements]', 'menu Entraînements');
    L(`  contenu : ${(await p.evaluate(() => document.getElementById('view').innerText.slice(0, 140))).replace(/\n/g, ' / ')}`);
    if (tag === 'm') await tap('#tabbar a[data-p=taches]', 'onglet Tâches'); else await tap('#nav a[data-p=taches]', 'menu Tâches');
    await tap('[role=tab]:has-text("En cours"), button:has-text("En cours")', 'filtre En cours');
    await tap('#view tr.rw >> nth=0', 'ligne de la tâche'); await tap('.drawer [role=tab]:has-text("Métriques"), .drawer button:has-text("Métriques")', 'onglet Métriques'); await shot('T3-metriques'); await p.keyboard.press('Escape'); await sleep(300);
    // T4 pause / reprise d'une machine
    L('T4 pause machine'); await reset();
    if (tag === 'm') await tap('#tabbar a[data-p=machines]', 'onglet Machines'); else await tap('#nav a[data-p=machines]', 'menu Machines');
    const y = await scrollTo('.pc [data-act=pc-menu]');
    const mb = await p.evaluate(() => { const e = document.querySelector('.pc [data-act=pc-menu]'); const r = e.getBoundingClientRect(); return Math.round(r.width) + '×' + Math.round(r.height) }); L(`  bouton ⋯ : ${mb}px`);
    await tap('.pc [data-act=pc-menu] >> nth=0', 'bouton ⋯ de la 1re carte'); await shot('T4-menu');
    const items = await p.evaluate(() => [...document.querySelectorAll('.menu button, [role=menu] [role=menuitem], .menu a')].map(x => x.innerText.trim())); L(`  menu : ${items.length} entrées ${JSON.stringify(items)}`);
    const hasResume = items.some(i => /Reprendre/.test(i));
    await tap(`.menu button:has-text("${hasResume ? 'Reprendre' : 'Mettre en pause'}"), [role=menuitem]:has-text("${hasResume ? 'Reprendre' : 'Mettre en pause'}")`, hasResume ? 'Reprendre' : 'Mettre en pause'); await shot('T4-confirm');
    L(`  dialogue : ${(await p.evaluate(() => (document.querySelector('dialog[open], .modal, .dlg')?.innerText || 'aucun').slice(0, 200))).replace(/\n/g, ' / ')}`);
    await p.keyboard.press('Escape'); await sleep(300);
    // T5 ajouter un ordinateur
    L('T5 ajouter un ordinateur'); await reset('machines');
    if (tag === 'm') { n = 1; L('  tap 1: onglet Machines (compté)') } else { n = 1; L('  clic 1: menu Machines (compté)') }
    await tap('button:has-text("Ajouter un ordinateur")', 'Ajouter un ordinateur'); await shot('T5-dialogue');
    const fs16 = await p.evaluate(() => { const i = document.querySelector('dialog input, .modal input, .dlg input'); return i ? getComputedStyle(i).fontSize : 'n/a' }); L(`  police du champ Nom du jeton : ${fs16}`);
    L('  (arrêt avant « Créer le jeton » : 1 saisie + 1 tap, puis étapes suivantes déduites du code)'); await p.keyboard.press('Escape'); await sleep(300);
    // T6 approuver une version
    L('T6 approuver une version'); await reset();
    if (tag === 'm') { await tap('#tabbar a[data-p=admin]', 'onglet Admin'); await tap('#view button:has-text("Versions"), #view [role=tab]:has-text("Versions")', 'onglet Versions de l’admin') } else await tap('#nav a[data-p=versions]', 'menu Versions');
    const ab = await p.evaluate(() => { const e = [...document.querySelectorAll('#view button')].find(x => x.innerText.trim() === 'Approuver'); if (!e) return 'absent'; const r = e.getBoundingClientRect(); return `x=${Math.round(r.left)} w=${Math.round(r.width)} h=${Math.round(r.height)} visible=${r.right <= innerWidth}` }); L(`  bouton Approuver : ${ab}`); await shot('T6-versions');
    await ctx.close();
  }
  fs.writeFileSync(D + '../parcours-log.json', JSON.stringify(log, null, 1)); console.log(log.join('\n')); await b.close();
})();
