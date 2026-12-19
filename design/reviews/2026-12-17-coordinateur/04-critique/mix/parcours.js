// Critique indépendante du mix 5 × 9 : parcours réels, mesures, captures. Usage : node parcours.js
// Ne modifie rien dans 05-prototype : ouvre index.html en file:// et force seulement une police neutre (le conteneur n'a pas SF Pro).
const { chromium } = require('playwright');
const path = require('path');
const DIR = path.resolve(__dirname, '../../05-prototype/directions/5');
const base = 'file://' + path.join(DIR, 'index.html');
const out = (n) => path.join(__dirname, n);
const FONT = ':root{--font:"Liberation Sans",Arial,sans-serif}';
const log = (...a) => console.log(...a);
const errors = [];
const MOB = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true };
const DESK = { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 };

async function open(b, ctxo, qs) {
  const ctx = await b.newContext(ctxo); const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(qs + ' [' + m.type() + '] ' + m.text()); });
  p.on('pageerror', (e) => errors.push(qs + ' [pageerror] ' + e.message));
  await p.goto(base + '?' + qs); await p.addStyleTag({ content: FONT }); await p.waitForTimeout(400);
  return p;
}
const wait = (p, ms = 500) => p.waitForTimeout(ms);
// surfaces réellement floutées et visibles
const blurCount = (p) => p.evaluate(() => {
  const r = [];
  for (const e of document.querySelectorAll('*')) {
    const cs = getComputedStyle(e); const bf = cs.backdropFilter || cs.webkitBackdropFilter;
    if (!bf || bf === 'none') continue;
    const b = e.getBoundingClientRect();
    let vis = b.width > 0 && b.height > 0 && b.bottom > 0 && b.top < innerHeight && cs.display !== 'none' && cs.visibility !== 'hidden';
    let o = 1, n = e; while (n && n.nodeType === 1) { o *= parseFloat(getComputedStyle(n).opacity); n = n.parentElement; }
    r.push((e.className || e.tagName) + (vis && o > 0.01 ? ' VISIBLE' : ' caché') + ' ' + bf);
  }
  return r;
});
const verdict = (p) => p.evaluate(() => { const v = document.querySelector('.verdict'); return v ? v.textContent.trim().replace(/\s+/g, ' ') : null; });
const overflow = (p) => p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));

// contraste mesuré sur pixels : fond capturé avec le texte rendu transparent, couleur du texte calculée
async function contrast(p, sel, label, idx = 0) {
  const info = await p.evaluate(([s, i]) => {
    const e = document.querySelectorAll(s)[i]; if (!e) return null;
    e.scrollIntoView({ block: 'center' });
    const b = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    let o = 1, n = e; while (n && n.nodeType === 1) { o *= parseFloat(getComputedStyle(n).opacity); n = n.parentElement; }
    return { x: b.x, y: b.y, w: b.width, h: b.height, color: cs.color, op: o, fs: cs.fontSize, fw: cs.fontWeight };
  }, [sel, idx]);
  if (!info) return log('  contraste', label, ': absent');
  await wait(p, 150);
  await p.evaluate(([s, i]) => { const e = document.querySelectorAll(s)[i]; e.dataset.oldc = e.style.color; e.style.setProperty('color', 'transparent', 'important'); e.querySelectorAll('*').forEach((c) => c.style.setProperty('color', 'transparent', 'important')); e.style.setProperty('text-shadow', 'none', 'important'); }, [sel, idx]);
  const clip = { x: Math.max(0, info.x), y: Math.max(0, info.y), width: Math.max(1, info.w), height: Math.max(1, info.h) };
  const buf = await p.screenshot({ clip });
  await p.evaluate(([s, i]) => { const e = document.querySelectorAll(s)[i]; e.style.color = e.dataset.oldc || ''; e.querySelectorAll('*').forEach((c) => c.style.removeProperty('color')); e.style.removeProperty('text-shadow'); }, [sel, idx]);
  const bg = await p.evaluate(async (b64) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height).data; let r = 0, g = 0, bl = 0, n = 0, Lmin = 9, Lmax = -1;
    for (let k = 0; k < d.length; k += 4) { r += d[k]; g += d[k + 1]; bl += d[k + 2]; n++; }
    return [r / n, g / n, bl / n];
  }, buf.toString('base64'));
  const m = info.color.match(/[\d.]+/g).map(Number); const a = (m[3] === undefined ? 1 : m[3]) * info.op;
  const fg = [0, 1, 2].map((k) => m[k] * a + bg[k] * (1 - a));
  const L = (c) => { const v = c.map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  const l1 = L(fg), l2 = L(bg); const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  log('  contraste', label.padEnd(38), ratio.toFixed(2) + ':1', '(' + info.fs + ' ' + info.fw + (info.op < 1 ? ', opacité ' + info.op.toFixed(2) : '') + ')');
}

(async () => {
  const b = await chromium.launch();
  let p;
  // ===================== iPhone sombre =====================
  log('\n=== iPhone 390×844 sombre ===');
  p = await open(b, MOB, 'theme=sombre');
  log('débordement', JSON.stringify(await overflow(p)));
  const geo = await p.evaluate(() => {
    const R = (s, i = 0) => { const e = document.querySelectorAll(s)[i]; if (!e) return null; const b = e.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), h: Math.round(b.height), w: Math.round(b.width) }; };
    return { verdict: R('.verdict'), chips: R('.chips'), todo1: R('.todo', 0), relancer: R('.todo .pill.inv', 0), todo2: R('.todo', 1), voir: R('.todo .pill.inv', 1), todo3: R('.todo', 2), slide: R('.slide'), hero: R('.hero'), dock: R('.dock'), tabl: R('.tab-l', 0), docH: document.documentElement.scrollHeight };
  });
  log('géométrie', JSON.stringify(geo));
  // cibles tactiles < 44 px (visibles, actives)
  const small = await p.evaluate(() => [...document.querySelectorAll('button, [data-a]')].filter((e) => { const b = e.getBoundingClientRect(); return b.width > 0 && (b.width < 44 || b.height < 44); }).map((e) => (e.className || e.tagName) + ' ' + Math.round(e.getBoundingClientRect().width) + '×' + Math.round(e.getBoundingClientRect().height)));
  log('cibles < 44 px', JSON.stringify(small));
  const noname = await p.evaluate(() => [...document.querySelectorAll('button')].filter((e) => !(e.getAttribute('aria-label') || e.textContent.trim())).map((e) => e.className));
  log('boutons sans nom accessible', JSON.stringify(noname));
  const dead = await p.evaluate(() => [...document.querySelectorAll('button')].filter((e) => !e.dataset.a && !e.disabled && e.getAttribute('aria-disabled') !== 'true' && !e.classList.contains('slide-k') && e.offsetParent).map((e) => (e.className + ' « ' + (e.getAttribute('aria-label') || e.textContent.trim()) + ' »')));
  log('boutons visibles sans action', JSON.stringify(dead));
  const tabClip = await p.evaluate(() => [...document.querySelectorAll('.tab')].map((t) => { const l = t.querySelector('.tab-l'); return l.textContent + ' ' + Math.round(l.scrollWidth) + '/' + Math.round(t.clientWidth); }));
  log('libellés du dock (largeur texte/largeur onglet)', JSON.stringify(tabClip));
  log('flou (accueil, haut)', JSON.stringify(await blurCount(p)));
  await p.screenshot({ path: out('m-01-accueil-sombre-ecran.png') });
  await p.screenshot({ path: out('m-02-accueil-sombre-page.png'), fullPage: true });
  log('contrastes sombre (accueil) :');
  for (const [s, l, i] of [['.fresh', 'fraîcheur'], ['.c-time', 'âge « il y a 30 min »'], ['.c-st > span:not(.stw)', 'complément « cloud-ovh-1 · 3 sur 3 »'], ['.w-fail', 'mot « Échouée »'], ['.cause-fail', 'cause (encart corail)'], ['.chip', 'pastille Échec'], ['.pill.glass', 'Autres actions'], ['.slide-l', 'Glisser pour approuver'], ['.hero .k', 'libellé mono dans la vedette'], ['.h-st', 'En cours · MSI'], ['.qa-l', 'Suspendre (vedette)'], ['.qrow .mr-t > span', 'Attendent le moteur réparé'], ['.sec-m', '3 en ligne sur 4'], ['.t-why', 'raison sous tuile'], ['.badge', 'badge 3']]) await contrast(p, s, l, i || 0);
  await p.evaluate(() => scrollTo(0, 0)); await wait(p, 300);
  await contrast(p, '.tab-l', 'libellé dock actif (Accueil)', 0);
  await contrast(p, '.tab-l', 'libellé dock « Machines »', 3);
  await contrast(p, '.tab-l', 'libellé dock inactif « Tâches » (désactivé)', 1);
  // défilement : en-tête condensé
  await p.evaluate(() => scrollTo(0, 700)); await wait(p, 600);
  log('flou (défilé à 700)', JSON.stringify(await blurCount(p)));
  await p.screenshot({ path: out('m-03-accueil-sombre-defile.png') });
  await p.evaluate(() => scrollTo(0, 0)); await wait(p, 300);

  // T2 lire la cause + relancer depuis le détail
  log('\nT2 : ouvrir l\'échec');
  let taps = 0;
  await p.tap('button.c-title[data-id="eval"]'); taps++; await wait(p, 700);
  const sheet = await p.evaluate(() => { const s = document.querySelector('.sheet'); const c = s && s.querySelector('.cause'); return { label: s && s.getAttribute('aria-label'), cause: c && c.textContent, causeBottom: c && Math.round(c.getBoundingClientRect().bottom), relBottom: Math.round(document.querySelector('.d-foot .pill').getBoundingClientRect().bottom), focus: document.activeElement && (document.activeElement.getAttribute('aria-label') || document.activeElement.textContent.trim()) }; });
  log('  après', taps, 'tap :', JSON.stringify(sheet));
  log('  flou (feuille ouverte)', JSON.stringify(await blurCount(p)));
  await p.screenshot({ path: out('m-04-echec-feuille-sombre.png') });
  await p.tap('.d-foot .pill'); taps++; await wait(p, 700);
  log('  après Relancer (' + taps + ' taps) : feuille ouverte ?', await p.evaluate(() => !!document.querySelector('.sheet')), '; état :', await p.evaluate(() => document.querySelector('.fail-w') && document.querySelector('.fail-w').textContent), '; toast :', await p.evaluate(() => document.querySelector('#toast').textContent));
  await p.screenshot({ path: out('m-05-apres-relance-sombre.png') });
  await p.tap('.sheet .rbtn[data-a="close"]'); await wait(p, 600);
  log('  verdict après fermeture :', await verdict(p), '; badge :', await p.evaluate(() => { const x = document.querySelector('.dock .badge'); return x && x.textContent; }));
  await p.context().close();

  // T2 relancer depuis l'accueil (1 tap)
  p = await open(b, MOB, 'theme=sombre');
  await p.tap('.todo .pill.inv[data-a="retry"]'); await wait(p, 500);
  log('T2 Relancer depuis l\'accueil, 1 tap -> verdict :', await verdict(p));
  await p.context().close();

  // T2 relancer ailleurs
  log('\nT2 relancer ailleurs');
  p = await open(b, MOB, 'theme=sombre'); taps = 0;
  await p.tap('button.c-title[data-id="eval"]'); taps++; await wait(p, 700);
  await p.tap('.qa[data-k="ailleurs"]'); taps++; await wait(p, 700);
  const opts = await p.evaluate(() => [...document.querySelectorAll('.sheet .cr-row')].map((r) => r.textContent.trim().replace(/\s+/g, ' ') + (r.disabled ? ' [grisé]' : ' [choisissable]') + (r.getAttribute('aria-checked') ? ' coché' : '')));
  log('  options', JSON.stringify(opts));
  log('  détail fermé derrière ? feuille courante :', await p.evaluate(() => document.querySelector('.sheet').getAttribute('aria-label')));
  await p.screenshot({ path: out('m-06-relancer-ailleurs-sombre.png') });
  await p.tap('.sheet .cr-row:nth-child(3)'); taps++; await wait(p, 700);
  log('  choix cloud-ovh-1 (' + taps + ' taps) -> toast :', await p.evaluate(() => document.querySelector('#toast').textContent), '; verdict :', await verdict(p));
  await p.context().close();

  // T2 via Autres actions
  p = await open(b, MOB, 'theme=sombre');
  await p.tap('.todo .pill.glass[data-id="eval"]'); await wait(p, 700);
  log('Autres actions de l\'échec :', JSON.stringify(await p.evaluate(() => [...document.querySelectorAll('.sheet .cr-row')].map((r) => r.textContent.trim()))));
  await p.screenshot({ path: out('m-07-autres-actions-sombre.png') });
  await p.context().close();

  // T3 entraînement
  log('\nT3 entraînement');
  p = await open(b, MOB, 'theme=sombre'); taps = 0;
  await p.evaluate(() => document.querySelector('.hero').scrollIntoView({ block: 'center' })); await wait(p, 300);
  await p.tap('.hero .qa[aria-label], .hero .qa:nth-child(4)'); taps++; await wait(p, 700);
  const t3 = await p.evaluate(() => { const s = document.querySelector('.sheet'); const q = (x) => s.querySelector(x); const r = (e) => e && Math.round(e.getBoundingClientRect().bottom); return { titre: q('.d-title').textContent, fin: q('.big') && q('.big').textContent, finBottom: r(q('.big')), courbeBottom: r(q('.curve')), foot: q('.d-foot') && q('.d-foot').textContent.trim().replace(/\s+/g, ' ') }; });
  log('  après', taps, 'tap :', JSON.stringify(t3));
  await p.screenshot({ path: out('m-08-entrainement-resume-sombre.png') });
  for (const t of ['metriques', 'journal', 'config']) { await p.tap(`.sheet .seg button[data-t="${t}"]`); await wait(p, 400); await p.screenshot({ path: out(`m-09-entrainement-${t}-sombre.png`) }); }
  // Suspendre depuis la vedette de l'accueil : confirmation ?
  await p.tap('.sheet .rbtn[data-a="close"]'); await wait(p, 600);
  await p.evaluate(() => document.querySelector('.hero').scrollIntoView({ block: 'center' })); await wait(p, 300);
  await p.tap('.hero .qa[data-a="ppo-toggle"]'); await wait(p, 500);
  log('  Suspendre (vedette, 1 tap) : confirmation ?', await p.evaluate(() => !!document.querySelector('.sheet')), '; toast :', await p.evaluate(() => document.querySelector('#toast').textContent), '; mot :', await p.evaluate(() => document.querySelector('.h-st').textContent.trim()), '; MSI :', await p.evaluate(() => [...document.querySelectorAll('.tile')][2].querySelector('.stw').textContent));
  await p.context().close();

  // T4 MSI en pause et reprendre Portable
  log('\nT4 machines');
  p = await open(b, MOB, 'theme=sombre'); taps = 0;
  await p.evaluate(() => document.querySelector('.tiles').scrollIntoView({ block: 'center' })); await wait(p, 300);
  log('  interrupteurs avant :', JSON.stringify(await p.evaluate(() => [...document.querySelectorAll('.tiles .sw')].map((s) => s.getAttribute('aria-label') + ' aria-checked=' + s.getAttribute('aria-checked') + ' ' + Math.round(s.getBoundingClientRect().width) + '×' + Math.round(s.getBoundingClientRect().height)))));
  await p.tap('.sw[data-id="msi"]'); taps++; await wait(p, 700);
  log('  confirmation :', JSON.stringify(await p.evaluate(() => { const s = document.querySelector('.sheet'); return { label: s.getAttribute('aria-label'), txt: s.textContent.trim().replace(/\s+/g, ' ') }; })));
  await p.screenshot({ path: out('m-10-confirmer-pause-msi-sombre.png') });
  await p.tap('.sheet [data-a="do-pause-msi"]'); taps++; await wait(p, 700);
  log('  MSI en pause en', taps, 'taps ; tuile :', await p.evaluate(() => [...document.querySelectorAll('.tile')][2].textContent.trim().replace(/\s+/g, ' ')), '; vedette :', await p.evaluate(() => document.querySelector('.h-st').textContent.trim()));
  taps = 0; await p.tap('.sw[data-id="portable"]'); taps++; await wait(p, 600);
  log('  Portable repris en', taps, 'tap ; tuile :', await p.evaluate(() => [...document.querySelectorAll('.tile')][1].textContent.trim().replace(/\s+/g, ' ')), '; en ligne :', await p.evaluate(() => document.querySelector('.sec-h .sec-m').textContent));
  await p.evaluate(() => document.querySelector('.tiles').scrollIntoView({ block: 'center' })); await wait(p, 300);
  await p.screenshot({ path: out('m-11-machines-apres-sombre.png') });
  await p.context().close();

  // T6 glisser pour approuver
  log('\nT6 version');
  p = await open(b, MOB, 'theme=sombre');
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await wait(p, 300);
  // toucher simple sur le pouce (sans glisser)
  await p.tap('.slide-k'); await wait(p, 600);
  log('  simple toucher du pouce -> confirmation ouverte ?', await p.evaluate(() => document.querySelector('.sheet') && document.querySelector('.sheet').getAttribute('aria-label')));
  await p.tap('.sheet .pill.glass'); await wait(p, 600);
  // glissé à mi-course puis lâché
  let k = await p.evaluate(() => { const r = document.querySelector('.slide-k').getBoundingClientRect(); const s = document.querySelector('.slide').getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2, sw: s.width }; });
  await p.mouse.move(k.x, k.y); await p.mouse.down(); await p.mouse.move(k.x + k.sw * 0.4, k.y, { steps: 8 }); await p.mouse.up(); await wait(p, 600);
  log('  glissé à 40 % puis lâché -> confirmation ?', await p.evaluate(() => !!document.querySelector('.sheet')));
  // glissé complet
  k = await p.evaluate(() => { const r = document.querySelector('.slide-k').getBoundingClientRect(); const s = document.querySelector('.slide').getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2, sw: s.width }; });
  await p.mouse.move(k.x, k.y); await p.mouse.down(); await p.mouse.move(k.x + k.sw * 0.6, k.y, { steps: 6 }); await wait(p, 50);
  await p.screenshot({ path: out('m-12-glissiere-en-cours-sombre.png') });
  await p.mouse.move(k.x + k.sw, k.y, { steps: 6 }); await p.mouse.up(); await wait(p, 800);
  const conf = await p.evaluate(() => { const s = document.querySelector('.sheet'); return s && { label: s.getAttribute('aria-label'), txt: s.textContent.trim().replace(/\s+/g, ' ') }; });
  log('  glissé complet -> confirmation :', JSON.stringify(conf));
  await p.screenshot({ path: out('m-13-confirmer-approbation-sombre.png') });
  await p.tap('.sheet [data-a="do-approve"]'); await wait(p, 600);
  log('  approuvée en 2 gestes (glisser + Approuver) ; verdict :', await verdict(p));
  await p.context().close();

  // Créer, thème, Machines
  log('\nCréer / thème / Machines');
  p = await open(b, MOB, 'theme=sombre');
  await p.tap('.fab'); await wait(p, 700);
  log('  Créer :', JSON.stringify(await p.evaluate(() => [...document.querySelectorAll('.sheet .cr-row')].map((r) => r.textContent.trim()))));
  log('  flou (Créer ouvert)', JSON.stringify(await blurCount(p)));
  await p.screenshot({ path: out('m-14-creer-sombre.png') });
  await p.tap('.sheet .cr-row'); await wait(p, 500);
  log('  Créer une tâche -> toast :', await p.evaluate(() => document.querySelector('#toast').textContent));
  const th = [];
  for (let i = 0; i < 3; i++) { await p.tap('.m-top [data-a="theme"]'); await wait(p, 300); th.push(await p.evaluate(() => document.documentElement.dataset.theme + ' / ' + document.querySelector('#toast').textContent)); }
  log('  thème, 3 taps successifs :', JSON.stringify(th));
  await p.tap('.tab[data-t="machines"]'); await wait(p, 500);
  log('  Machines : ', JSON.stringify(await p.evaluate(() => ({ add: document.querySelector('.add').dataset.k, upd: [...document.querySelectorAll('.upd-r')].map((r) => r.textContent.trim().replace(/\s+/g, ' ')) }))));
  await p.screenshot({ path: out('m-15-machines-sombre.png'), fullPage: true });
  await p.tap('.add'); await wait(p, 600);
  log('  Ajouter un ordinateur ouvre :', await p.evaluate(() => document.querySelector('.sheet .s-title').textContent));
  await p.context().close();

  // ===================== iPhone clair =====================
  log('\n=== iPhone clair ===');
  p = await open(b, MOB, 'theme=clair');
  await p.screenshot({ path: out('m-20-accueil-clair-ecran.png') });
  await p.screenshot({ path: out('m-21-accueil-clair-page.png'), fullPage: true });
  log('contrastes clair :');
  for (const [s, l, i] of [['.fresh', 'fraîcheur'], ['.c-time', 'âge'], ['.c-st > span:not(.stw)', 'complément'], ['.w-fail', 'mot « Échouée »'], ['.cause-fail', 'cause'], ['.pill.glass', 'Autres actions'], ['.slide-l', 'Glisser pour approuver'], ['.hero .k', 'libellé mono vedette'], ['.sec-m', '3 en ligne sur 4'], ['.t-why', 'raison sous tuile'], ['.badge', 'badge 3']]) await contrast(p, s, l, i || 0);
  await p.evaluate(() => scrollTo(0, 0)); await wait(p, 300);
  await contrast(p, '.tab-l', 'dock « Machines »', 3);
  await contrast(p, '.tab-l', 'dock inactif « Tâches »', 1);
  await p.tap('button.c-title[data-id="eval"]'); await wait(p, 700);
  await p.screenshot({ path: out('m-22-echec-feuille-clair.png') });
  await p.tap('.sheet .rbtn[data-a="close"]'); await wait(p, 600);
  await p.evaluate(() => document.getElementById('todo-version').scrollIntoView({ block: 'center' })); await wait(p, 300);
  await p.tap('.slide-k'); await wait(p, 700);
  await p.screenshot({ path: out('m-23-confirmer-approbation-clair.png') });
  await p.context().close();
  p = await open(b, MOB, 'theme=clair&etat=calme');
  await p.screenshot({ path: out('m-24-calme-clair.png') });
  await p.context().close();

  // ===================== PC =====================
  for (const t of ['sombre', 'clair']) {
    log('\n=== PC 1280×800 ' + t + ' ===');
    p = await open(b, DESK, 'theme=' + t);
    log('flou', JSON.stringify(await blurCount(p)));
    const cols = await p.evaluate(() => ['.rail', '.mid', '.det'].map((s) => { const b = document.querySelector(s).getBoundingClientRect(); return s + ' x=' + Math.round(b.x) + ' w=' + Math.round(b.width); }));
    log('volets', JSON.stringify(cols));
    log('vide sous le détail', await p.evaluate(() => { const body = document.querySelector('.det .d-body'); const last = body.lastElementChild.getBoundingClientRect(); const foot = document.querySelector('.det .d-foot').getBoundingClientRect(); return Math.round(foot.top - last.bottom) + ' px'; }));
    await p.screenshot({ path: out(`d-01-accueil-${t}.png`) });
    if (t === 'sombre') {
      let c = 0;
      await p.click('button.c-title[data-id="eval"]'); c++; await wait(p, 400);
      log('T2 PC : 1 clic -> détail', await p.evaluate(() => document.querySelector('.det .d-title').textContent));
      await p.screenshot({ path: out('d-02-echec-sombre.png') });
      await p.click('.det .d-foot .pill'); c++; await wait(p, 400);
      log('  Relancer (' + c + ' clics) -> verdict', await verdict(p), '; volet droit :', await p.evaluate(() => document.querySelector('.det .d-title').textContent + ' / ' + (document.querySelector('.det .fail-w') || {}).textContent));
      await p.click('.sw[data-id="msi"]'); await wait(p, 500);
      await p.screenshot({ path: out('d-03-confirmer-pause-sombre.png') });
      await p.keyboard.press('Escape'); await wait(p, 400);
      log('  Échap ferme la confirmation ?', await p.evaluate(() => !document.querySelector('.sheet')), '; focus après fermeture :', await p.evaluate(() => document.activeElement.tagName + '.' + document.activeElement.className));
    }
    await p.context().close();
  }

  // Clavier seul sur PC
  log('\n=== Clavier PC ===');
  p = await open(b, DESK, 'theme=sombre');
  const seq = [];
  for (let i = 0; i < 40; i++) {
    await p.keyboard.press('Tab');
    seq.push(await p.evaluate(() => { const e = document.activeElement; const cs = getComputedStyle(e); return (e.getAttribute('aria-label') || e.textContent.trim().replace(/\s+/g, ' ').slice(0, 28) || e.className) + (cs.outlineStyle !== 'none' ? '' : ' [PAS DE CONTOUR]'); }));
  }
  log('ordre Tab (40) :', seq.join(' | '));
  // atteindre la glissière au clavier
  await p.focus('.slide-k'); await wait(p, 200);
  await p.screenshot({ path: out('d-04-focus-glissiere.png') });
  await p.keyboard.press('Enter'); await wait(p, 500);
  log('Entrée sur la glissière -> ', await p.evaluate(() => document.querySelector('.sheet') && document.querySelector('.sheet').getAttribute('aria-label')), '; focus dans la feuille :', await p.evaluate(() => document.activeElement.textContent.trim()));
  const trap = [];
  for (let i = 0; i < 4; i++) { await p.keyboard.press('Tab'); trap.push(await p.evaluate(() => (document.activeElement.closest('.sheet') ? 'feuille:' : 'HORS FEUILLE:') + (document.activeElement.getAttribute('aria-label') || document.activeElement.textContent.trim().slice(0, 24)))); }
  log('Tab dans la confirmation :', trap.join(' | '));
  await p.screenshot({ path: out('d-05-confirmation-clavier.png') });
  await p.keyboard.press('Escape'); await wait(p, 400);
  log('Échap -> feuille fermée', await p.evaluate(() => !document.querySelector('.sheet')), '; focus :', await p.evaluate(() => document.activeElement.tagName));
  // ouvrir l'échec au clavier, onglets
  await p.focus('button.c-title[data-id="eval"]'); await p.keyboard.press('Enter'); await wait(p, 400);
  log('Entrée sur le titre -> détail', await p.evaluate(() => document.querySelector('.det .d-title').textContent), '; focus :', await p.evaluate(() => document.activeElement.tagName + ' ' + document.activeElement.textContent.trim().slice(0, 20)));
  await p.context().close();

  log('\n=== Erreurs et avertissements console ===');
  log(errors.length ? errors.join('\n') : 'aucun');
  await b.close();
})();
