/* Coque, routage par hash, rendu, focus, actions et gestes. */
(function (NC) {
'use strict';
const { $, $$, I, G, S, MACH, q } = NC;
const reduce = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Thème ---------- */
NC.THEMES = { systeme: ['auto', 'Système'], clair: ['sun', 'Clair'], sombre: ['moon', 'Sombre'] };
let pref = q.get('theme') === 'clair' || q.get('theme') === 'sombre' ? q.get('theme') : (NC.store.get('nc-theme') || 'systeme');
NC.pref = () => pref;
const mqDark = matchMedia('(prefers-color-scheme: dark)');
function applyTheme() {
  const t = pref === 'systeme' ? (mqDark.matches ? 'sombre' : 'clair') : pref;
  document.documentElement.dataset.theme = t;
  const m = $('meta[name="theme-color"]'); if (m) m.content = t === 'sombre' ? '#0A0A0A' : '#E6E3DB';
}

/* ---------- Routage ---------- */
function readHash() {
  let h = location.hash.replace(/^#\/?/, '');
  if (NC.OLD[h]) { /* anciennes routes §4.2 */
    if (h === 'entrainements') { S.sel = 'ppo'; if (!NC.isDesk()) setTimeout(() => openDetail('ppo'), 0); }
    if (h === 'arene') S.rtab = 'parties';
    if (h === 'modeles' || h === 'donnees') S.rtab = 'modeles';
    h = NC.OLD[h]; history.replaceState(null, '', '#' + h);
  }
  if (!NC.VIEWS.includes(h)) h = 'accueil';
  if (h === 'connexion') { S.logged = false; h = 'accueil'; }
  S.view = h;
  const def = { accueil: 'ppo', taches: 'ppo', machines: 'm:msi', resultats: 'r:prof' }[h];
  if (def && !fitsView(S.sel, h)) S.sel = def;
}
function fitsView(sel, v) {
  if (v === 'machines') return sel.startsWith('m:');
  if (v === 'resultats') return sel.startsWith('r:');
  if (v === 'taches') return !!NC.task(sel) || sel.startsWith('x:');
  return !sel.startsWith('r:');
}
NC.go = (v) => { if (location.hash === '#' + v) { readHash(); render(); } else location.hash = v; };
addEventListener('hashchange', () => { S.layer = null; readHash(); render(); scrollTo(0, 0); const m = $('.mid'); if (m) m.scrollTop = 0; const h = $('#app h1'); if (h) h.focus({ preventScroll: true }); });

/* ---------- Coques ---------- */
function dock() {
  const sec = NC.SECTION(S.view), n = S.loadingUntil > Date.now() ? 0 : NC.todos().length, open = S.layer && S.layer.k === 'creer';
  const t = (id, icon, label, extra = '') => `<button class="tab ${sec === id ? 'is-on' : ''}" data-a="go" data-v="${id}" ${sec === id ? 'aria-current="page"' : ''}><span class="tab-i">${I(icon)}${extra}</span><span class="tab-l">${label}</span></button>`;
  return `<nav class="dock" id="tabbar" aria-label="Navigation">
    ${t('accueil', 'home', 'Accueil', n ? `<span class="badge" aria-label="${n} à traiter">${n}</span>` : '')}${t('taches', 'tasks', 'Tâches')}
    <button class="fab ${open ? 'is-open' : ''}" data-a="${open ? 'close' : 'layer'}" data-k="creer" data-w="1" aria-label="${open ? 'Fermer' : 'Créer'}">${I('plus')}</button>
    ${t('machines', 'machines', 'Machines')}${t('resultats', 'results', 'Résultats')}${t('plus', 'more', 'Plus')}</nav>`;
}
const roTag = () => S.mode === 'lecture' ? `<span class="ro-tag">${G('paused')}Lecture seule</span>` : '';
function content(desk) {
  const v = NC.V[S.view] || NC.V.accueil;
  if (S.loadingUntil > Date.now() && S.view !== 'accueil') return NC.skeleton();
  return v(desk);
}
function mobile() {
  const n = NC.todos().length;
  const cb = S.view === 'accueil' ? (n ? `<span class="v-n">${n}</span> à traiter` : 'Tout tourne') : (NC.TITLES[S.view] || ({ taches: 'Tâches', machines: 'Machines', resultats: 'Résultats', plus: 'Plus' })[S.view]);
  return `<header class="cbar"><span class="cb-v">${cb}</span><button class="rbtn" data-a="layer" data-k="search" aria-label="Rechercher">${I('search')}</button></header>
    <main class="m-main">
      <div class="m-top"><button class="search" data-a="layer" data-k="search">${I('search')}<span>Rechercher</span></button>${roTag()}<button class="rbtn avatar" data-a="layer" data-k="compte" aria-label="Compte d'Aubin">A</button></div>
      ${S.mode === 'horsligne' && S.view !== 'accueil' ? `<p class="banner" role="status">${G('offline')}Hors ligne · dernier état connu à <span class="mono">18:02</span></p>` : ''}
      ${content(false)}
    </main>${dock()}`;
}
function desktop() {
  const sec = S.view, n = NC.todos().length;
  const r = (icon, l, id, extra = '') => `<button class="rl ${sec === id || (id === 'plus' && NC.SECTION(sec) === 'plus' && !NC.TITLES[sec]) || (id === 'atelier' && NC.PARENT[sec]) ? 'is-on' : ''}" data-a="go" data-v="${id}" ${sec === id ? 'aria-current="page"' : ''}>${I(icon)}<span>${l}</span>${extra}</button>`;
  const hasDet = ['accueil', 'taches', 'machines', 'resultats'].includes(sec) && !(sec === 'resultats' && (S.rtab === 'parties' || S.rview));
  return `<div class="desk ${hasDet ? '' : 'wide'} ${S.dense ? 'dense' : ''}">
    <nav class="rail" aria-label="Navigation">
      <div class="brand"><span class="brand-m"></span>OpenFront SI</div>
      <button class="pill ac create" data-a="layer" data-k="creer" data-w="1">${I('plus')}Créer</button>
      ${r('home', 'Accueil', 'accueil', n ? `<span class="badge in">${n}</span>` : '')}${r('tasks', 'Tâches', 'taches')}${r('machines', 'Machines', 'machines')}${r('results', 'Résultats', 'resultats')}
      <p class="rail-k">Plus</p>
      ${r('branch', 'Versions du code', 'versions')}${r('pilot', 'Pilotage automatique', 'pilotage')}${r('journal', 'Journaux', 'journaux')}${r('storage', 'Stockage et publication', 'stockage')}${r('key', 'Accès et jetons', 'acces')}${r('pulse', 'Diagnostics', 'diagnostics')}${r('tool', 'Atelier', 'atelier')}${r('sliders', 'Préférences', 'preferences')}
      <div class="rail-f">${roTag()}<button class="rbtn" data-a="layer" data-k="logout" aria-label="Se déconnecter">${I('logout')}</button><button class="rbtn avatar sm" data-a="layer" data-k="compte" aria-label="Compte d'Aubin">A</button></div>
    </nav>
    <section class="mid"><button class="search" data-a="layer" data-k="search">${I('search')}<span>Rechercher ou lancer une action</span><kbd>/</kbd></button>
      ${S.mode === 'horsligne' && sec !== 'accueil' ? `<p class="banner" role="status">${G('offline')}Hors ligne · dernier état connu à <span class="mono">18:02</span></p>` : ''}
      ${content(true)}</section>
    ${hasDet ? `<aside class="det card" aria-labelledby="d-title">${S.loadingUntil > Date.now() ? '<div class="skel" style="height:100%;margin-bottom:20px"></div>' : NC.detailHtml(S.sel, 'panel')}</aside>` : ''}
  </div>`;
}

/* ---------- Rendu et focus ---------- */
const ATTRS = ['a', 'id', 'k', 't', 'v'];
function keyOf(el) {
  if (!el || el === document.body || !el.closest) return null;
  if (el.id) return '#' + el.id;
  const b = el.closest('[data-a]'); if (!b) return null;
  return (b.tagName === 'BUTTON' ? 'button' : '') + ATTRS.filter((x) => b.dataset[x]).map((x) => `[data-${x}="${b.dataset[x]}"]`).join('');
}
function focusKey(k, scope = document) {
  let el = null; try { el = k ? $(k, scope) : null; } catch (e) { el = null; }
  if (el && !el.disabled) { el.focus({ preventScroll: true }); return true; }
  return false;
}
/* écriture interdite hors ligne et en lecture seule : grisée, jamais masquée (§7) */
function lockWrites(root) {
  if (!NC.ro()) return;
  $$('[data-w]', root).forEach((b) => { b.disabled = true; b.setAttribute('aria-disabled', 'true'); });
  $$('.slide', root).forEach((s) => s.setAttribute('aria-disabled', 'true'));
}
function render() {
  if (!S.logged) {
    document.body.className = 'is-phone';
    $('#app').innerHTML = NC.V.connexion(); $('#layer').innerHTML = ''; S.layer = null;
    const f = $('#login-f'); if (f) f.addEventListener('submit', login);
    return;
  }
  const desk = NC.isDesk(), fk = keyOf(document.activeElement);
  document.body.classList.toggle('is-desk', desk);
  document.body.classList.toggle('is-phone', !desk);
  document.body.classList.toggle('amb-alert', NC.todos().includes('eval') && S.loadingUntil <= Date.now());
  const keep = ['.mid', '.det .d-body', '.sheet-full .d-body', '.form-scroll'].map((s) => { const e = $(s); return e ? e.scrollTop : 0; });
  $('#app').innerHTML = desk ? desktop() : mobile();
  ['.mid', '.det .d-body'].forEach((s, i) => { const e = $(s); if (e) e.scrollTop = keep[i]; });
  lockWrites($('#app'));
  const seg = $('.seg-scroll [aria-selected="true"]'); if (seg) seg.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  renderLayer(false, keep[2]);
  syncBar(); wireView();
  if (fk) focusKey(fk, S.layer ? $('#layer') : document);
}
NC.render = render;
function wireView() {
  const lq = $('#log-q');
  [['#lf-per', 'lper'], ['#lf-type', 'ltype'], ['#lf-mach', 'lmach']].forEach(([sel, k]) => { const e = $(sel); if (e) e.addEventListener('change', () => { S[k] = e.value; render(); focusKey(sel); }); });
  if (lq) lq.addEventListener('input', () => { S.lq = lq.value; const tmp = document.createElement('div'); tmp.innerHTML = NC.V.journaux(); $('#log-list').innerHTML = $('#log-list', tmp).innerHTML; });
}
function renderLayer(animate, keepScroll) {
  const box = $('#layer');
  const sm = !!S.layer && !['detail', 'search', 'newtask'].includes(S.layer.k);
  document.body.classList.toggle('has-layer', !!S.layer);
  document.body.classList.toggle('layer-sm', sm);
  /* sous une feuille, tout est inerte ; sous une petite feuille, le dock reste actif (bouton ×) */
  $$('#app > *, #app .desk > *').forEach((el) => { el.inert = !!S.layer && !(sm && el.classList.contains('dock')) && !el.classList.contains('desk'); });
  if (!S.layer) { box.innerHTML = ''; return; }
  const formVals = S.layer.k === 'newtask' && !animate && !S.layer.fresh ? $$('.nt-f, #nt-name', box).map((x) => [x.id || x.dataset.i, x.value, x.classList.contains('dflt')]) : null;
  box.innerHTML = NC.layerHtml(); delete S.layer.fresh;
  if (formVals) formVals.forEach(([k, v, d]) => { const el = k === 'nt-name' ? $('#nt-name', box) : $(`.nt-f[data-i="${k}"]`, box); if (el) { el.value = v; if (el.tagName === 'SELECT') el.classList.toggle('dflt', d); } });
  const b = $('.sheet-full .d-body', box); if (b && keepScroll) b.scrollTop = keepScroll;
  if (animate) { box.classList.remove('open'); void box.offsetWidth; requestAnimationFrame(() => box.classList.add('open')); } else box.classList.add('open');
  lockWrites(box);
  wireLayer(box);
}
function wireLayer(box) {
  const sr = $('#sr-in', box); if (sr) sr.addEventListener('input', () => { S.layer.q = sr.value; $('.sr-list', box).innerHTML = NC.searchResults(sr.value); lockWrites(box); });
  const an = $('#add-name', box); if (an) an.addEventListener('input', () => { S.addName = an.value; });
  $$('select.nt-f', box).forEach((s) => s.addEventListener('change', () => s.classList.remove('dflt')));
  const rp = $('#rp-pos', box); if (rp) rp.addEventListener('input', () => { S.replay.pos = +rp.value; renderLayer(false); focusKey('#rp-pos', box); });
}
function openLayer(L, opener) {
  if (!S.layer) S.opener = keyOf(opener || lastTarget || document.activeElement);
  if (L.k === 'add' && (!S.layer || S.layer.k !== 'add')) { S.addStep = 1; S.addName = ''; }
  if (L.k === 'ailleurs') S.where = 'first';
  if (L.k === 'newtask') {
    S.form.machine = L.id && L.id.startsWith('m:') ? MACH[L.id.slice(2)].name : null;
    S.form.sc = L.id === 'eval' ? 'eval' : (S.form.sc && S.layer && S.layer.k === 'newtask' ? S.form.sc : 'ppo');
  }
  if (L.k === 'replay') S.replay = { pair: L.id, pos: 0, playing: false };
  stopReplay();
  S.layer = L; render(); renderLayer(true);
  const box = $('#layer');
  const f = $('#sr-in, #add-name', box) || $('.sheet [role="radio"][aria-checked="true"]:not([aria-disabled="true"])', box) || $('.sheet .s-title, .sheet .d-title', box);
  if (f) { if (/H2/.test(f.tagName)) f.tabIndex = -1; f.focus({ preventScroll: true }); }
}
NC.openLayer = openLayer;
function restoreFocus() {
  /* si l'élément d'origine a disparu (carte traitée), focus sur la carte à traiter suivante, sinon sur le titre */
  if (!focusKey(S.opener)) { const c = $('#app .todo .c-title') || $('#app h1'); if (c) c.focus({ preventScroll: true }); }
  S.opener = null;
}
function closeLayer() {
  const box = $('#layer'); if (!S.layer) return;
  stopReplay();
  box.classList.remove('open'); box.classList.add('closing');
  const done = () => { box.classList.remove('closing'); S.layer = null; render(); restoreFocus(); };
  if (reduce()) done(); else setTimeout(done, 200);
}
function finish(msg, undo) { S.layer = null; render(); restoreFocus(); if (msg) toast(msg, undo); }
let toastT;
function toast(msg, undo) {
  const t = $('#toast'), u = $('#toast-u');
  $('#toast-m').textContent = msg; u.hidden = !undo; u.onclick = undo ? () => { undo(); t.classList.remove('on'); } : null;
  t.classList.add('on'); t.classList.toggle('has-undo', !!undo);
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), undo ? 5000 : 2600);
}
let rpT = null;
function stopReplay() { if (rpT) { clearInterval(rpT); rpT = null; } S.replay.playing = false; }

/* ---------- Connexion ---------- */
function login(e) {
  e.preventDefault();
  const v = $('#tok').value.trim();
  if (!v) { S.loginErr = true; render(); $('#tok').focus(); return; }
  S.loginErr = false; S.logged = true; S.mode = v === 'lecture' ? 'lecture' : 'normal';
  history.replaceState(null, '', '#accueil'); readHash(); render(); const h = $('#app h1'); if (h) h.focus({ preventScroll: true });
}

/* ---------- États de démonstration ---------- */
function setDemo(k) {
  S.mode = ['chargement', 'erreur', 'horsligne', 'lecture', 'ancien'].includes(k) ? k : 'normal';
  const calm = k === 'calme';
  S.evalState = calm ? 'queued' : 'failed'; S.version = calm ? 'approved' : 'pending'; S.pcLater = calm;
  S.retryFails = k === 'erreur' ? 1 : 0; S.retryErr = false;
  S.loadingUntil = k === 'chargement' ? Date.now() + 2500 : 0;
  if (k === 'chargement') setTimeout(render, 2600);
}

/* ---------- Actions ---------- */
function openDetail(id, tab, el) {
  S.dtab = tab || 'resume';
  if (id === 'version') return openLayer({ k: 'approve' }, el);
  if (NC.isDesk()) {
    const v = id.startsWith('x:') ? 'taches' : id.startsWith('m:') ? (S.view === 'accueil' ? 'accueil' : 'machines') : id.startsWith('r:') ? 'resultats' : (S.view === 'accueil' ? 'accueil' : 'taches');
    S.sel = id; S.layer = null;
    if (v !== S.view) { location.hash = v; return; }
    render(); const t = $('.det .seg [aria-selected="true"]') || $('.det .d-title'); if (t) { t.tabIndex = t.tabIndex < 0 ? -1 : t.tabIndex; t.focus({ preventScroll: true }); }
  } else if (S.layer && S.layer.k === 'detail') { S.layer = { k: 'detail', id }; render(); }
  else { const keep = S.layer ? S.opener : null; S.layer = null; openLayer({ k: 'detail', id }, el); if (keep) S.opener = keep; }
}
NC.openDetail = openDetail;
const A = {
  go: (el) => { if (el.dataset.t) { if (el.dataset.v === 'taches') S.group = el.dataset.t; if (el.dataset.v === 'resultats') { S.rtab = el.dataset.t; S.rview = ''; } } S.layer = null; NC.go(el.dataset.v); },
  open: (el) => openDetail(el.dataset.id, el.dataset.t, el),
  dtab: (el) => { S.dtab = el.dataset.t; render(); const b = $('.sheet-full .d-body') || $('.det .d-body'); if (b) b.scrollTop = 0; },
  layer: (el) => { const keep = S.layer ? S.opener : null; openLayer({ k: el.dataset.k, id: el.dataset.id }, el); if (keep) S.opener = keep; },
  more: (el) => openLayer({ k: 'more', id: el.dataset.id }, el),
  close: () => closeLayer(),
  group: (el) => { S.group = el.dataset.t; render(); },
  rtab: (el) => { S.rtab = el.dataset.t; S.rview = ''; const d = { evals: 'r:prof', duels: 'r:duel', modeles: NC.ARTEFACTS.find((a) => a.kind === S.mfilter).id }[S.rtab]; if (d) S.sel = d; render(); },
  rview: (el) => { S.rview = el.dataset.t; S.layer = null; render(); },
  mfilter: (el) => { S.mfilter = el.dataset.t; S.sel = NC.ARTEFACTS.find((a) => a.kind === S.mfilter).id; render(); },
  mview: (el) => { S.mview = el.dataset.t; render(); },
  mfav: (el) => { const id = el.dataset.id; S.mfav[id] = !S.mfav[id]; render(); toast(S.mfav[id] ? 'Machine ajoutée aux favoris' : 'Machine retirée des favoris'); },
  'do-classall': () => { const prev = [S.evalState, S.pcLater, S.version]; S.evalState = S.evalState === 'failed' ? 'archived' : S.evalState; S.pcLater = true; if (S.version === 'pending') S.version = 'later'; finish('Tout est classé', () => { [S.evalState, S.pcLater, S.version] = prev; render(); }); },
  lfilter: (el) => { S.lfilter = el.dataset.t; render(); },
  lotf: (el) => { S.lotf = el.dataset.t === 'valid' ? 'valid' : el.dataset.t; render(); },
  fav: (el) => { const id = el.dataset.id; S.fav[id] = !S.fav[id]; render(); toast(S.fav[id] ? 'Ajoutée aux favoris' : 'Retirée des favoris'); },
  pin: (el) => { const id = el.dataset.id; S.pins[id] = !S.pins[id]; render(); toast(S.pins[id] ? 'Épinglé : protégé du ménage' : 'Désépinglé'); },
  retry: () => {
    if (S.retryFails > 0) { S.retryFails--; S.retryErr = true; render(); const r = $('.err'); if (r) r.scrollIntoView({ block: 'nearest' }); return; }
    S.retryErr = false; S.evalState = 'queued'; S.evalOn = null;
    if (S.layer && S.layer.k !== 'detail') finish('Éval it5 carte Monde relancée : en file'); else { render(); toast('Éval it5 carte Monde relancée : en file'); }
  },
  where: (el) => { S.where = el.dataset.t; render(); focusKey(`[data-a="where"][data-t="${S.where}"]`, $('#layer')); },
  'retry-where': () => { S.evalState = 'queued'; S.retryErr = false; S.evalOn = S.where === 'first' ? null : S.where; finish('Éval it5 carte Monde relancée sur ' + (S.evalOn || 'la première machine disponible') + ' : en file'); },
  archive: () => { S.evalState = 'archived'; finish('Éval it5 carte Monde classée', () => { S.evalState = 'failed'; render(); }); },
  later: (el) => {
    const id = el.dataset.id, d = el.dataset.t, until = d === '1 h' ? '19:10' : 'demain 18:10';
    const name = { eval: 'Éval it5 carte Monde', pcsalon: 'PC salon', version: 'Version ea67dc90' }[id];
    const set = (v) => { if (id === 'eval') S.evalLater = v; if (id === 'pcsalon') S.pcLater = v; if (id === 'version') S.version = v ? 'later' : 'pending'; };
    set(until); finish(`${name} reporté jusqu'à ${until}`, () => { set(false); render(); });
  },
  'pc-later': () => { S.pcLater = true; finish('PC salon reporté de 24 h', () => { S.pcLater = false; render(); }); },
  'v-later': () => { S.version = 'later'; finish('Version ea67dc90 reportée', () => { S.version = 'pending'; render(); }); },
  'do-approve': () => { S.version = 'approved'; finish('Version ea67dc90 approuvée'); },
  'do-pause-msi': () => { S.m.msi = 'paused'; S.since.msi = '18:10'; S.ppo = 'suspended'; finish('MSI en pause, PPO it5 suspendu à 212/300'); },
  'do-suspend': () => { S.ppo = 'suspended'; if (S.m.msi === 'busy') S.m.msi = 'free'; finish('PPO it5 suspendu à 212/300, MSI libre'); },
  'do-cancel': () => { S.ppo = 'cancelled'; if (S.m.msi === 'busy') S.m.msi = 'free'; finish('Entraînement PPO it5 annulé'); },
  'do-cancel-task': (el) => { const t = NC.task(el.dataset.id); t.state = 'cancelled'; finish(t.name + ' annulée'); },
  'ppo-toggle': (el) => {
    if (S.ppo === 'running') { const keep = S.layer ? S.opener : null; openLayer({ k: 'suspend' }, el); if (keep) S.opener = keep; return; }
    if (S.ppo === 'suspended') { S.ppo = 'running'; S.m.msi = 'busy'; render(); toast('PPO it5 repris sur MSI'); }
  },
  sw: (el) => {
    const id = el.dataset.id, st = S.m[id], name = MACH[id].name;
    if (st === 'busy') return openLayer({ k: 'pause-msi' }, el);
    if (st === 'free') { S.m[id] = 'paused'; S.since[id] = '18:10'; render(); toast(name + ' en pause', () => { S.m[id] = 'free'; render(); }); }
    else if (st === 'paused') {
      if (id === 'msi' && S.ppo === 'suspended') { S.m.msi = 'busy'; S.ppo = 'running'; } else S.m[id] = 'free';
      render(); toast(name + ' reprend', () => { S.m[id] = 'paused'; render(); });
    }
  },
  upd: (el) => { const id = el.dataset.id; S.updating[id] = true; render(); toast(id === 'pcsalon' ? 'PC salon se mettra à jour à sa reconnexion' : 'Mise à jour 3.3 demandée pour ' + MACH[id].name); },
  'do-revoke-m': (el) => { const id = el.dataset.id; S.revoked.push(id); S.sel = 'm:' + NC.machines()[0]; finish(MACH[id].name + ' révoquée'); },
  reauth: (el) => { const id = el.dataset.id; S.revoked = S.revoked.filter((x) => x !== id); render(); toast(MACH[id].name + ' réautorisée'); },
  'do-stop-m': (el) => { const id = el.dataset.id; if (S.m[id] === 'busy') S.ppo = 'suspended'; S.m[id] = 'stopping'; finish('Arrêt demandé pour ' + MACH[id].name); },
  'do-restart-m': (el) => finish('Redémarrage demandé pour ' + MACH[el.dataset.id].name),
  'do-revoke-v': (el) => { const v = el.dataset.id; S.revokedVersions.push(v); if (v === 'ea67dc90') S.version = 'revoked'; finish('Version ' + v + ' révoquée'); },
  pilot: (el) => { const v = el.dataset.t; if (v === 'auto') return openLayer({ k: 'pilot-auto' }, el); S.pilot = v; render(); toast('Pilotage : ' + NC.PILOT[v].toLowerCase()); },
  'do-pilot-auto': () => { S.pilot = 'auto'; finish('Pilotage : automatique'); },
  'pilot-pause': () => { S.pilotPaused = !S.pilotPaused; render(); toast(S.pilotPaused ? 'Pilotage en pause' : 'Pilotage repris'); },
  'do-purge': () => finish('Ménage lancé : artefacts épinglés conservés'),
  'do-revoke-token': (el) => {
    const t = S.tokens.find((x) => x.code === el.dataset.id);
    if (el.dataset.t === 'all') { t.state = 'revoked'; t.used.forEach((n) => { const id = NC.ORDER.find((k) => MACH[k].name === n); if (id && !S.revoked.includes(id)) S.revoked.push(id); }); finish('Jeton et machines révoqués'); return; }
    if (el.dataset.t === 'only') { t.state = 'revoked'; finish('Jeton révoqué, machines gardées'); return; }
    if (t.used.length && S.layer.step !== 2) { S.layer = { k: 'revoke-token', id: t.code, step: 2 }; render(); focusKey('#lt', $('#layer')); return; }
    t.state = 'revoked'; finish('Jeton révoqué');
  },
  'tok-show': (el) => { S.shown[el.dataset.id] = !S.shown[el.dataset.id]; render(); },
  'tok-reauth': (el) => { S.tokens.find((x) => x.code === el.dataset.id).state = 'active'; render(); toast('Jeton réautorisé'); },
  'do-logout': () => { S.layer = null; S.logged = false; S.loginErr = false; history.replaceState(null, '', '#connexion'); render(); const h = $('h1'); if (h) h.focus(); },
  'theme-set': (el) => { pref = el.dataset.t; NC.store.set('nc-theme', pref); applyTheme(); render(); },
  notif: () => { S.notif = !S.notif; render(); toast(S.notif ? 'Notifications activées' : 'Notifications coupées'); },
  dense: (el) => { S.dense = el.dataset.t === 'dense'; render(); },
  'demo-state': (el) => { setDemo(el.dataset.t); render(); toast('État de démonstration : ' + NC.STATES.find((x) => x[0] === el.dataset.t)[1].toLowerCase()); },
  scen: (el) => { S.form.sc = el.dataset.t; S.layer.fresh = true; renderLayer(false); const f = NC.$('#layer .scen [aria-checked="true"]'); if (f) f.focus(); NC.$$('#layer select.nt-f').forEach((s) => s.classList.add('dflt')); NC.$$('#layer input.nt-f').forEach((i) => { i.value = ''; }); },
  'nt-create': () => {
    const sc = NC.SCEN[S.form.sc], box = $('#layer');
    const name = ($('#nt-name', box).value.trim()) || sc.name;
    const params = sc.fields.map((f, i) => { const el = $(`.nt-f[data-i="${i}"]`, box); return [f[1], `<span class="mono">${(el.value || '').trim() || (f[0] === 'n' ? f[2] : f[2][0])}</span>`]; });
    const id = 'n' + (++S.seq);
    S.extra.unshift({ id, name, type: sc.type, state: S.form.paused ? 'held' : 'ready', machine: '', why: 'Attend une machine libre', params: [['Scénario', sc.label], ...params], at: '18:10' });
    S.form.checked = false;
    S.prio[id] = 'Normale'; S.group = 'follow';
    S.layer = null; if (S.view !== 'taches') { location.hash = 'taches'; } else render();
    toast(name + (S.form.paused ? ' créée en pause' : ' créée : en file')); S.form.paused = false;
  },
  'prio-pick': (el) => { S.layer.v = el.dataset.t; renderLayer(false); focusKey(`[data-a="prio-pick"][data-t="${el.dataset.t}"]`, $('#layer')); },
  'prio-set': (el) => { const id = el.dataset.id; if (id === 'x:it5') { S.expPrio = S.layer.v || S.expPrio || 'Normale'; finish('Priorité de l\'expérience : ' + S.expPrio.toLowerCase()); return; } S.prio[id] = S.layer.v || S.prio[id] || 'Normale'; finish('Priorité : ' + S.prio[id].toLowerCase()); },
  'exp-toggle': () => { S.expState = S.expState === 'paused' ? 'running' : 'paused'; render(); toast(S.expState === 'paused' ? 'Expérience it5 en pause' : 'Expérience it5 reprise'); },
  'do-cancel-exp': () => { S.expState = 'cancelled'; finish('Expérience it5 annulée'); },
  'copy-task': (el) => { const t = NC.task(el.dataset.id), id = 'n' + (++S.seq); S.extra.unshift({ id, name: t.name + ' (copie)', type: t.type, state: 'ready', machine: '', why: 'Attend une machine libre', at: '18:10' }); S.prio[id] = 'Normale'; finish(t.name + ' : copie en file'); },
  play: () => {
    const p = S.replay;
    if (p.playing) { stopReplay(); renderLayer(false); focusKey('.p-play', $('#layer')); return; }
    if (p.pos >= 100) p.pos = 0;
    p.playing = true; renderLayer(false); focusKey('.p-play', $('#layer'));
    rpT = setInterval(() => { p.pos = Math.min(100, p.pos + 2); if (p.pos >= 100) stopReplay(); renderLayer(false); }, 120);
  },
  'add-next': () => { const i = $('#add-name'); S.addName = (i && i.value.trim()) || 'Ordinateur 5'; S.addStep = 2; render(); focusKey('[data-a="add-copy"]'); },
  'add-copy': () => { const ko = () => toast('Copie impossible ici : sélectionne le code'); try { navigator.clipboard.writeText('DEMO-7K4P-2QX9').then(() => toast('Code copié'), ko); } catch (e) { ko(); } },
  'add-done': () => finish('Ajout de ' + (S.addName || 'Ordinateur 5') + ' en attente du code'),
  toast: (el) => { if (S.layer && S.layer.k === 'creer') finish(el.dataset.msg); else toast(el.dataset.msg); },
  /* ---- moteur ---- */
  'do-engine': (el) => {
    const id = el.dataset.id, name = MACH[id].name;
    if (S.m[id] === 'offline') { S.install.prev = S.engine[id]; S.engine[id] = 'requested'; finish(`Installation du moteur de ${name} demandée : à la reconnexion`); return; }
    startInstall(id); S.layer = { k: 'install', id }; render(); focusKey('#lt', $('#layer'));
  },
  'eng-cancel': (el) => {
    const id = el.dataset.id; stopInstall();
    S.engine[id] = S.install.prev || (id === 'pcsalon' ? 'absent' : 'broken'); S.install = { id: null, step: 0 };
    if (S.layer && S.layer.k === 'install') finish('Demande annulée'); else { render(); toast('Demande annulée'); }
  },
  /* ---- fiche machine ---- */
  'do-rename': (el) => { const id = el.dataset.id, v = ($('#rn-name').value || '').trim(); if (!v) { $('#rn-name').focus(); return; } MACH[id].name = v; finish('Machine renommée : ' + v); },
  'perf-apply': (el) => { S.perfReq[el.dataset.id] = true; finish('Mode et performances : demande envoyée à ' + MACH[el.dataset.id].name); },
  'perf-cancel': (el) => { S.perfReq[el.dataset.id] = false; finish('Demande annulée'); },
  'cs-run': () => { const c = ($('#cs-cmd').value || '').trim() || 'nvidia-smi'; S.consoleOut = `$ ${c}\n(sortie de démonstration)\nGPU 0 · RTX 4070 · 88 % · 7,9/12 Go`; renderLayer(false); focusKey('[data-a="cs-run"]', $('#layer')); },
  autostart: (el) => openLayer({ k: 'autostart', id: el.dataset.id }, el),
  canary: (el) => openLayer({ k: 'canary', id: el.dataset.id }, el),
  'do-autostart': (el) => { const id = el.dataset.id; S.autostart[id] = !S.autostart[id]; finish(`Démarrage automatique ${S.autostart[id] ? 'activé' : 'désactivé'} sur ${MACH[id].name}`); },
  'do-canary': (el) => { const id = el.dataset.id; S.canary[id] = !S.canary[id]; finish(`${MACH[id].name} ${S.canary[id] ? 'reçoit' : 'ne reçoit plus'} les versions en essai`); },
  pick: (el) => { S.layer.v = el.dataset.t; renderLayer(false); focusKey(`[data-a="pick"][data-t="${el.dataset.t}"]`, $('#layer')); },
  'do-codever': (el) => { const id = el.dataset.id; S.codever[id] = S.layer.v || S.codever[id] || 'd4865a22'; finish(NC.task(id).name + ' : version ' + S.codever[id]); },
  preset: (el) => { S.form.preset = el.dataset.t; renderLayer(false); focusKey(`[data-a="preset"][data-t="${el.dataset.t}"]`, $('#layer')); },
  'nt-paused': () => { S.form.paused = !S.form.paused; renderLayer(false); focusKey('[data-a="nt-paused"]', $('#layer')); },
  'nt-check': () => { S.form.checked = true; renderLayer(false); focusKey('[data-a="nt-check"]', $('#layer')); },
  'task-resume': (el) => { NC.task(el.dataset.id).state = 'ready'; render(); toast(NC.task(el.dataset.id).name + ' : en file'); },
  refresh: () => { S.layer = null; render(); toast('Données actualisées à 18:10'); },
  'copy-view': () => { const ko = () => toast('Copie impossible ici'); try { navigator.clipboard.writeText(location.href).then(() => finish('Lien de la vue copié'), ko); } catch (e) { ko(); } },
  'save-view': () => { const v = NC.views(); const n = (NC.TITLES[S.view] || ({ accueil: 'Accueil', taches: 'Tâches', machines: 'Machines', resultats: 'Résultats', plus: 'Plus' })[S.view]) + (S.view === 'taches' ? ' · ' + NC.GROUPS.find((g) => g[0] === S.group)[1] : '');
    v.push({ n, h: S.view, g: S.group }); NC.saveViews(v); finish('Vue enregistrée : ' + n); },
  'open-view': (el) => { const v = NC.views()[+el.dataset.t]; if (!v) return; if (v.g) S.group = v.g; S.layer = null; NC.go(v.h); },
  'del-view': (el) => { const v = NC.views(); v.splice(+el.dataset.t, 1); NC.saveViews(v); render(); toast('Vue supprimée'); },
  ptab: (el) => { S.ptab = el.dataset.t; render(); },
  ctab: (el) => { S.ctab = el.dataset.t; render(); },
  itab: (el) => { S.itab = el.dataset.t; renderLayer(false); focusKey(`[data-a="itab"][data-t="${el.dataset.t}"]`, $('#layer')); },
  'do-tournoi': () => finish('Tournoi créé (maquette)'),
  'log-live': () => { S.lpause = !S.lpause; render(); },
  'log-export': () => { const txt = NC.LOGS.map((l) => l.join(' · ')).join('\n'); const ko = () => toast('Copie impossible ici'); try { navigator.clipboard.writeText(txt).then(() => toast('Journaux copiés dans le presse-papiers'), ko); } catch (e) { ko(); } },
  stab: (el) => { S.stab = el.dataset.t; render(); },
  'do-atelier': (el) => finish(el.dataset.msg),
  'sim-run': () => { S.layer.v = 1; renderLayer(false); focusKey('[data-a="sim-run"]', $('#layer')); },
  'do-trial': () => finish('ea67dc90 mise en essai sur ' + (S.layer.v || 'cloud-ovh-1')),
  autoupd: () => { S.autoUpdate = !S.autoUpdate; render(); toast(`Mise à jour automatique ${S.autoUpdate ? 'activée' : 'désactivée'}`); }
};
/* Installation du moteur : simulation en 3 étapes (maquette, pas de serveur) */
let instT = null;
function stopInstall() { if (instT) { clearInterval(instT); instT = null; } }
function startInstall(id) {
  stopInstall(); S.install = { id, step: 0, prev: S.engine[id] }; S.engine[id] = 'installing';
  instT = setInterval(() => {
    S.install.step++;
    if (S.install.step > 2) { stopInstall(); S.engine[id] = 'ok'; S.install.step = 2; render(); toast('Moteur de ' + MACH[id].name + ' prêt'); return; }
    render();
  }, 1600);
}
NC.startInstall = startInstall;
let lastTarget = null, gPending = false, gT = null;
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-a]');
  if (!el || el.disabled || el.getAttribute('aria-disabled') === 'true') return;
  if (el.closest('[data-slide]')) return;
  if (NC.ro() && el.closest('[data-w]')) return;
  lastTarget = el;
  const f = A[el.dataset.a]; if (f) { e.preventDefault(); f(el); }
});
/* flèches gauche et droite dans les onglets (role=tablist) et groupes de choix */
document.addEventListener('keydown', (e) => {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
  const g = e.target.closest && e.target.closest('[role=tablist], [role=radiogroup]'); if (!g) return;
  const items = $$('[role=tab], [role=radio]', g).filter((x) => !x.disabled && x.getAttribute('aria-disabled') !== 'true');
  const i = items.indexOf(e.target); if (i < 0) return;
  e.preventDefault(); const n = items[(i + (e.key === 'ArrowRight' ? 1 : -1) + items.length) % items.length]; n.focus(); n.click();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && S.layer) { e.preventDefault(); closeLayer(); return; }
  if (e.key === 'Tab' && S.layer) { /* focus piégé dans la feuille ouverte */
    const sh = $('#layer .sheet'); if (!sh) return;
    const f = $$('button:not([disabled]):not([aria-disabled="true"]), input, select', sh).filter((x) => x.offsetParent !== null);
    if (!f.length) return;
    const i = f.indexOf(document.activeElement);
    if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && (i === -1 || i === f.length - 1)) { e.preventDefault(); f[0].focus(); }
    return;
  }
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K') && S.logged && !S.layer) { e.preventDefault(); openLayer({ k: 'search' }, $('.search')); return; }
  if (!S.logged || S.layer || typing || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === '/') { e.preventDefault(); openLayer({ k: 'search' }, $('.search')); return; }
  if (e.key === '?') { e.preventDefault(); openLayer({ k: 'keys' }); return; }
  /* g puis une lettre (architecture §4.1) */
  if (gPending) {
    const map = { a: 'accueil', t: 'taches', m: 'machines', r: 'resultats', j: 'journaux', v: 'versions', i: 'pilotage', d: 'diagnostics', x: 'acces', p: 'parties', o: 'modeles', e: 'ppo' };
    const v = map[e.key]; gPending = false; clearTimeout(gT);
    if (v === 'parties' || v === 'modeles') { S.rtab = v; S.rview = ''; NC.go('resultats'); }
    else if (v === 'ppo') openDetail('ppo');
    else if (v) NC.go(v);
    return;
  }
  if (e.key === 'g') { gPending = true; clearTimeout(gT); gT = setTimeout(() => { gPending = false; }, 1000); }
  if (e.key === 'Enter' && e.target.id === 'sr-in') { const b = $('.sr-list .cr-row:not([disabled])'); if (b) b.click(); }
  if (e.key === 'Enter' && e.target.id === 'add-name') A['add-next']();
});

/* ---------- Glisser pour approuver (doigt, souris, clavier) ----------
   Le geste n'est capté que s'il part à l'horizontale : un défilement vertical reste au navigateur. */
let drag = null;
document.addEventListener('pointerdown', (e) => {
  const k = e.target.closest('.slide-k'); if (!k || k.disabled) return;
  const s = k.closest('[data-slide]');
  drag = { s, k, x0: e.clientX, y0: e.clientY, id: e.pointerId, max: s.clientWidth - k.offsetWidth - 8, p: 0, moved: false, axis: null };
});
document.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0;
  if (!drag.axis && Math.hypot(dx, dy) > 6) {
    drag.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
    if (drag.axis === 'y') { drag = null; return; }
    try { drag.k.setPointerCapture(drag.id); } catch (er) { /* déjà relâché */ }
    drag.s.classList.add('dragging'); drag.moved = true;
  }
  if (drag.axis !== 'x') return;
  e.preventDefault();
  drag.p = Math.max(0, Math.min(drag.max, dx)) / drag.max; setSlide(drag.s, drag.p);
});
function setSlide(s, p) {
  const k = $('.slide-k', s), max = s.clientWidth - k.offsetWidth - 8;
  k.style.transform = `translateX(${p * max}px)`;
  $('.slide-fill', s).style.transform = `scaleX(${(k.offsetWidth + 8 + p * max) / s.clientWidth})`;
  s.style.setProperty('--p', p);
}
NC.setSlide = setSlide;
function endDrag() {
  if (!drag) return;
  const { s, k, p, moved } = drag; drag = null; s.classList.remove('dragging');
  if (!moved) return; /* simple toucher : c'est le « click » qui ouvre (jamais au pointerup, sinon le clic retombe sur le voile) */
  slideDragged = true; setTimeout(() => { slideDragged = false; }, 400);
  if (p > .86) { setSlide(s, 1); setTimeout(() => openLayer({ k: 'approve' }, k), 120); } else setSlide(s, 0);
}
document.addEventListener('pointerup', endDrag);
document.addEventListener('pointercancel', () => { if (drag) { setSlide(drag.s, 0); drag.s.classList.remove('dragging'); drag = null; } });
/* toucher, clic ou Entrée / Espace sur le pouce : ouverture au « click » */
let slideDragged = false;
document.addEventListener('click', (e) => {
  const k = e.target.closest('.slide-k'); if (!k || k.disabled || slideDragged) return;
  e.preventDefault(); openLayer({ k: 'approve' }, k);
});

/* ---------- En-tête condensé, changement de format ---------- */
function syncBar() {
  const on = scrollY > 150 && !NC.isDesk();
  document.body.classList.toggle('scrolled', on);
  const b = $('.cbar'); if (b) { b.inert = !on; if (on) b.removeAttribute('aria-hidden'); else b.setAttribute('aria-hidden', 'true'); }
}
addEventListener('scroll', syncBar, { passive: true });
matchMedia('(min-width: 900px)').addEventListener('change', () => { if (S.layer && S.layer.k === 'detail') S.layer = null; render(); });
mqDark.addEventListener('change', () => { if (pref === 'systeme') { applyTheme(); render(); } });
if (S.loadingUntil) setTimeout(render, 2600);

applyTheme();
readHash();
render();
})(window.NC);
