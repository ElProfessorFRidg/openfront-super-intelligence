/* Console OpenFront SI : coque (rail PC, dock iPhone, en-tete), navigation par intention (Accueil, Taches, Machines, Resultats, Plus), routeur par hash (#/page[/id][?filtres]),
   sous-navigation de section, connexion, recherche et commandes, raccourcis, themes, PWA. */
import { api, session, setToken, state, subscribe, emit, onAuthLost } from './api.js';
import { $, $$, h, raw, esc, icon, LS, toast, copy, toggleFav, favs, plural, themePref, taskTitle } from './util.js';
import * as live from './live.js';
import { todoItems, subscribeTodo, todoReady } from './todo.js';
import { closeAll, menu, dialog } from './ui.js';
import { STATUS } from './labels.js';
import * as home from './pages/home.js';
import * as tasks from './pages/tasks.js';
import * as machines from './pages/machines.js';
import * as logs from './pages/logs.js';
import * as diag from './pages/diag.js';
import * as admin from './pages/admin.js';
import * as compare from './pages/compare.js';
import * as models from './pages/models.js';
import * as dataPage from './pages/data.js';
import * as versionsPage from './pages/versions.js';
import * as pilotPage from './pages/pilot.js';
import * as arena from './pages/arena.js';
import * as training from './pages/training.js';
import * as experimentsPage from './pages/experiments.js';
import * as plus from './pages/plus.js';
import * as atelier from './pages/atelier.js';
import { createTask, addMachine } from './operator.js';
import { pcMenu, openMachine } from './pages/machines.js';
import { workerControl, taskControl } from './operator.js';

let PAGES = { accueil: ['Accueil', 'home', home], entrainements: ['Entraînements', 'pulse', training], taches: ['Tâches', 'tasks', tasks], experiences: ['Expériences', 'flask', experimentsPage], comparateur: ['Comparateur', 'results', compare], arene: ['Parties', 'play', arena], modeles: ['Modèles', 'box', models], donnees: ['Données', 'storage', dataPage], machines: ['Machines', 'server', machines], journaux: ['Journaux', 'logs', logs], versions: ['Versions du code', 'branch', versionsPage], pilotage: ['Pilotage automatique', 'pilot', pilotPage], diagnostics: ['Diagnostics', 'pulse', diag], admin: ['Accès et jetons', 'key', admin], plus: ['Plus', 'grid', plus], atelier: ['Atelier', 'tool', atelier], preferences: ['Préférences', 'sliders', plus.preferences] };
/* section de premier niveau de chaque page ; toute cle absente (page d'extension, y compris inconnue) va dans Plus */
const SECTION_OF = { accueil: 'accueil', taches: 'taches', entrainements: 'taches', experiences: 'taches', machines: 'machines', comparateur: 'resultats', arene: 'resultats', modeles: 'resultats', donnees: 'resultats' };
const section = p => SECTION_OF[p] || 'plus';
const SECTIONS = [['accueil', 'Accueil', 'home'], ['taches', 'Tâches', 'tasks'], ['machines', 'Machines', 'server'], ['resultats', 'Résultats', 'results'], ['plus', 'Plus', 'grid']];
const SECTION_HOME = { accueil: '#/accueil', taches: '#/taches', machines: '#/machines', resultats: '#/comparateur?t=evals', plus: '#/plus' };
const RAIL_PLUS = [['versions', 'Versions du code', 'branch'], ['pilotage', 'Pilotage automatique', 'pilot'], ['journaux', 'Journaux', 'logs'], ['admin?s=storage', 'Stockage et publication', 'storage'], ['admin', 'Accès et jetons', 'key'], ['diagnostics', 'Diagnostics', 'pulse'], ['atelier', 'Atelier', 'tool'], ['preferences', 'Préférences', 'sliders']];
let page = null, pageKey = '', root = $('#view');
const desk = () => matchMedia('(min-width: 900px)').matches;
/* ---------- theme ---------- */
const mqLight = matchMedia('(prefers-color-scheme: light)');
const themeEff = () => { const t = document.documentElement.dataset.theme; return t === 'light' || (t === 'system' && mqLight.matches) ? 'light' : 'dark' };
function applyTheme() { const p = themePref(); document.documentElement.dataset.theme = p; $('meta[name=theme-color]').content = themeEff() === 'light' ? '#E6E3DB' : '#0A0A0A'; themeIcon() }
const themeIcon = () => { $('#th').innerHTML = (themeEff() === 'light' ? icon('sun') : icon('moon')).s; $('#th').title = themeEff() === 'light' ? 'Thème clair : passer au sombre' : 'Thème sombre : passer au clair' };
function setTheme(t) { LS.set('ofsi-theme', t); applyTheme() }
const toggleTheme = () => setTheme(themeEff() === 'light' ? 'dark' : 'light');
mqLight.addEventListener?.('change', () => { if (themePref() === 'system') applyTheme() });
/* ---------- coque ---------- */
function shell() {
  const w = session.write;
  $('#nav').innerHTML = SECTIONS.filter(([k]) => k !== 'plus').map(([k, l, ic]) => `<a href="${SECTION_HOME[k]}" data-s="${k}">${icon(ic).s}<span>${esc(l)}</span><b class="n" data-n="${k === 'accueil' ? 'accueil' : k === 'taches' ? 'taches' : k === 'machines' ? 'machines' : ''}" hidden></b></a>`).join('')
    + `<div class="grp">Plus</div>` + RAIL_PLUS.map(([k, l, ic]) => `<a href="#/${k}" data-p="${k}">${icon(ic).s}<span>${esc(l)}</span></a>`).join('');
  $('#create').innerHTML = icon('plus').s + '<span>Créer</span>';
  $('#tabbar').innerHTML = SECTIONS.map(([k, l, ic]) => (k === 'machines' ? `<button class="fab admin-only" id="fab" type="button" aria-label="Créer" aria-haspopup="dialog">${icon('plus').s}</button>` : '') + `<a href="${SECTION_HOME[k]}" data-s="${k}">${icon(ic).s}<span class="l">${esc(l)}</span>${k === 'accueil' ? '<b class="n" data-n="accueil" hidden></b>' : ''}</a>`).join('');
  $('#pal').innerHTML = `${icon('search').s}<span>Rechercher</span><kbd>Ctrl K</kbd>`; $('#bell').innerHTML = icon('bell').s; $('#out').innerHTML = icon('logout').s; $('#acct').innerHTML = icon('user').s; $('#back').innerHTML = icon('back').s + '<span>Plus</span>'; themeIcon();
}
function badges() {
  const S = state.status, a = todoItems(), T = S?.tasks || {};
  const set = (k, n, hot) => $$(`[data-n="${k}"]`).forEach(b => { b.hidden = !n; b.textContent = n; b.classList.toggle('hot', !!hot) });
  set('taches', (T.running || 0) + (T.leased || 0) || '', false); set('machines', S ? S.workers.filter(w => w.online).length + '/' + S.workers.length : '', false); set('accueil', todoReady() ? a.length || '' : '', true);
  $('#bell').classList.toggle('dng', a.some(x => x.sev === 'err' || x.severity === 'error')); $('#bell').setAttribute('aria-label', 'À traiter : ' + a.length);
  $('#ver').textContent = 'Protocole 1';
}
const hhmm = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
function freshness() {
  const el = $('#fresh'), f = state.fresh, off = !navigator.onLine, s = Math.round((Date.now() - f.lastMsg) / 1000);
  let cls = 'badge', txt;
  if (off) { cls += ' err'; txt = 'Hors ligne' } else if (f.live) { if (s > 25) { cls += ' warn'; txt = 'Données de ' + hhmm(f.lastMsg) } else { cls += ' ok'; txt = '● En direct' } } else { cls += ' warn'; txt = 'Mise à jour toutes les 5 s' }
  el.className = cls; if (el.textContent !== txt) el.textContent = txt; el.title = f.live ? `Connexion directe active · dernier message il y a ${s} s${f.rtt != null ? ' · ' + f.rtt + ' ms' : ''}` : 'Connexion directe indisponible : actualisation toutes les 5 s';
  const b = $('#banner'); b.hidden = !off; if (off) { const l = LS.get('ofsi-last', null); b.textContent = 'Hors ligne' + (l ? ` · dernier état connu ${(m => m < 1 ? 'à l’instant' : m < 60 ? 'il y a ' + m + ' min' : 'il y a ' + Math.round(m / 60) + ' h')(Math.round((Date.now() / 1000 - l.t) / 60))} : ${l.summary}` : '') + '. Consultation seule.' }
}
setInterval(freshness, 1000); addEventListener('online', freshness); addEventListener('offline', freshness);
$('#fresh').onclick = () => go('diagnostics'); $('#fresh').onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go('diagnostics') } };
function remember() { const S = state.status; if (!S) return; const on = S.workers.filter(w => w.online).length, T = S.tasks || {}; LS.set('ofsi-last', { t: Date.now() / 1000, summary: `${on}/${S.workers.length} machines en ligne · ${(T.running || 0) + (T.leased || 0)} en cours · ${plural(T.failed || 0, 'échouée')}` }) }
/* ---------- routeur ---------- */
const REDIRECT = { resultats: '#/comparateur?t=evals' }, ADMIN_MOVED = { attention: '#/accueil', experiments: '#/experiences' };   // anciens segments d'Accès et jetons, devenus l'Accueil et la page Expériences
function parse() { const [path, qs] = location.hash.replace(/^#\/?/, '').split('?'); const [p, id] = path.split('/'); return { raw: p, p: PAGES[p] ? p : 'accueil', id: id ? decodeURIComponent(id) : '', params: new URLSearchParams(qs || '') } }
export const go = (p, params) => { location.hash = '#/' + p + (params && [...params].length ? '?' + params : '') };
const SEC_TITLE = { accueil: 'Accueil', taches: 'Tâches', machines: 'Machines', resultats: 'Résultats' };
const CMP = [['evals', 'Évaluations'], ['paired', 'Duels']], CMP_MORE = [['league', 'Classement', 'results'], ['curves', 'Courbes', 'chart'], ['notes', 'Carnet', 'logs'], ['pareto', 'Qualité et coût', 'bolt'], ['games', 'Parties évaluées', 'play']];
const cmpTab = () => $('#ct [aria-pressed=true]')?.dataset.t || '';
function subnav(p, params) {
  const el = $('#subnav'), sec = section(p); let html = '';
  if (sec === 'taches') html = [['taches', 'Tâches'], ['entrainements', 'Entraînements'], ['experiences', 'Expériences']].map(([k, l]) => `<a href="#/${k}" ${k === p ? 'aria-current="page"' : ''}>${l}</a>`).join('');
  else if (sec === 'resultats') {
    const t = p === 'comparateur' ? (params.get('t') || cmpTab() || 'curves') : '', more = CMP_MORE.find(x => x[0] === t);
    html = CMP.map(([k, l]) => `<a href="#/comparateur?t=${k}" ${t === k ? 'aria-current="page"' : ''}>${l}</a>`).join('') + [['arene', 'Parties'], ['modeles', 'Modèles'], ['donnees', 'Données']].map(([k, l]) => `<a href="#/${k}" ${k === p ? 'aria-current="page"' : ''}>${l}</a>`).join('')
      + `<button type="button" id="more-views" aria-haspopup="menu" ${more ? 'aria-selected="true"' : ''}>${more ? esc(more[1]) : 'Autres vues'}</button>`;
  }
  const seg = html ? `<div class="seg" role="navigation" aria-label="${esc(SEC_TITLE[sec] || 'Section')}">${html}</div>` : ''; if (el.innerHTML !== seg) el.innerHTML = seg;
  const mv = $('#more-views'); if (mv) mv.onclick = () => menu(mv, CMP_MORE.map(([k, l, ic]) => ({ label: l, icon: ic, run: () => { location.hash = '#/comparateur?t=' + k } })));
}
function markNav(p) {
  const full = location.hash.replace(/^#\/?/, ''), railKey = RAIL_PLUS.some(x => x[0] === full) ? full : p;
  const sec = section(p), inRail = RAIL_PLUS.some(x => x[0] === railKey);
  $$('#tabbar [data-s]').forEach(a => a.dataset.s === sec ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  $$('#nav [data-s]').forEach(a => a.dataset.s === sec && !inRail ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  $$('#nav [data-p]').forEach(a => a.dataset.p === railKey && inRail ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
}
let lastAdminTab = null;
function route() {
  if (!session.tok || $('#app').hidden) return;
  const { raw: rawKey, p, id, params } = parse(); if (REDIRECT[rawKey]) { location.replace(REDIRECT[rawKey]); return }
  if (rawKey === 'admin' && ADMIN_MOVED[params.get('s')]) { location.replace(ADMIN_MOVED[params.get('s')]); return }
  const key = p, sec = section(p), label = PAGES[p][0], title = SEC_TITLE[sec] && p !== 'plus' ? SEC_TITLE[sec] : label;
  markNav(p); document.querySelector('.main')?.classList.toggle('on-home', p === 'accueil'); $('#ttl').textContent = title; $('#cbar').textContent = title; document.title = 'OpenFront SI · ' + label;
  const back = $('#back'); back.hidden = !(sec === 'plus' && p !== 'plus');
  const fresh = key !== pageKey || p === 'journaux' || (p === 'admin' && params.get('s') !== lastAdminTab); if (p === 'admin') lastAdminTab = params.get('s');
  if (fresh) { page?.destroy?.(); dropPageListeners(); root.replaceChildren(); page = PAGES[p][2].mount(root, params); pageKey = key; window.scrollTo(0, 0) }
  if (p === 'comparateur') { const t = params.get('t'); if (t && cmpTab() !== t) root.querySelector(`#ct [data-t="${CSS.escape(t)}"]`)?.click() }
  subnav(p, params);
  if (p === 'taches' && id) tasks.openTask(id);
}
addEventListener('hashchange', route);
root.addEventListener('click', e => { const b = e.target.closest('#ct [data-t]'); if (b && parse().p === 'comparateur') setTimeout(() => { history.replaceState(null, '', '#/comparateur?t=' + b.dataset.t); subnav('comparateur', new URLSearchParams('t=' + b.dataset.t)) }, 0) });
/* PC (≥ 900 px) : dans Résultats, un lien vers une tâche ouvre sa fiche dans le volet de droite sans quitter la liste ; sur téléphone, la navigation reste une page. */
const SEES_TASKS = new Set(['comparateur', 'arene', 'modeles', 'donnees']);
document.addEventListener('click', e => {
  const a = e.target.closest('#view a[href^="#/taches/"]'); if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.button || !desk() || !SEES_TASKS.has(parse().p)) return;
  e.preventDefault(); tasks.openTask(decodeURIComponent(a.getAttribute('href').slice('#/taches/'.length)));
});
/* #view est partagé entre les pages : les écouteurs qu'une page y ajoute (`root.addEventListener`, `root.onclick`…) sont retirés à la sortie de la page, sinon chaque retour sur la page double les actions (deux confirmations, deux appels). */
const pageListeners = []; { const add = root.addEventListener.bind(root); root.addEventListener = (t, f, o) => { pageListeners.push([t, f, o]); add(t, f, o) } }
const dropPageListeners = () => { for (const [t, f, o] of pageListeners.splice(0)) root.removeEventListener(t, f, o); for (const k of ['onclick', 'onchange', 'oninput', 'onsubmit', 'onkeydown', 'onpointerdown']) root[k] = null };
/* ---------- creer ---------- */
function openCreate() {
  if (!session.write) return;
  const evalOk = !!state.console?.presets?.eval, d = dialog({ title: 'Créer', body: `<div class="card cr-list u-pad12"><button class="cr-row" type="button" data-c="task"><span class="cr-i ac">${icon('newtask').s}</span><span>Créer une tâche</span>${icon('chev', 'chev').s}</button><button class="cr-row" type="button" data-c="machine"><span class="cr-i">${icon('laptop').s}</span><span>Ajouter un ordinateur</span>${icon('chev', 'chev').s}</button><button class="cr-row" type="button" data-c="eval"><span class="cr-i">${icon('flask').s}</span><span>Créer une évaluation</span>${icon('chev', 'chev').s}</button></div>` });
  d.el.addEventListener('click', e => { const b = e.target.closest('[data-c]'); if (!b) return; d.close(); const c = b.dataset.c; setTimeout(() => { if (c === 'machine') addMachine(); else createTask('', c === 'eval' && evalOk ? { preset: 'eval' } : {}).catch(err => toast(err.message, 'err')) }, 0) });
}
$('#create').onclick = openCreate; $('#tabbar').addEventListener('click', e => { if (e.target.closest('#fab')) openCreate() });
/* ---------- compte ---------- */
$('#acct').onclick = () => menu($('#acct'), [{ label: session.write ? 'Administrateur' : 'Lecture seule', icon: 'user', run: () => go('admin') }, { label: themeEff() === 'light' ? 'Passer au thème sombre' : 'Passer au thème clair', icon: themeEff() === 'light' ? 'moon' : 'sun', run: toggleTheme }, { label: (live.notifOn() ? 'Désactiver' : 'Activer') + ' les notifications', icon: 'bell', run: live.toggleNotifications }, { label: 'Préférences', icon: 'sliders', run: () => go('preferences') }, { label: 'Se déconnecter', icon: 'logout', danger: true, run: () => logout() }]);
/* ---------- palette ---------- */
let pal = null;
const norm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const stem = w => w.length > 4 ? w.replace(/aux$/, 'al').replace(/[sx]$/, '') : w;
function commands() {
  const c = [], A = 'Actions', P = 'Pages';
  if (session.write) c.push({ g: A, label: 'Créer une tâche…', ic: 'newtask', sub: 'action', run: () => createTask().catch(e => toast(e.message, 'err')) }, { g: A, label: 'Créer une évaluation…', ic: 'flask', sub: 'action', run: () => createTask('', state.console?.presets?.eval ? { preset: 'eval' } : {}).catch(e => toast(e.message, 'err')) }, { g: A, label: 'Ajouter un ordinateur…', ic: 'laptop', sub: 'action', run: addMachine });
  c.push({ g: A, label: 'Actualiser maintenant', ic: 'refresh', run: () => { window.dispatchEvent(new CustomEvent('ofsi:refresh')); live.loadAlerts() } }, { g: A, label: 'Erreurs des dernières 24 h', ic: 'warn', sub: 'journaux', run: () => go('journaux', new URLSearchParams({ level: 'error' })) }, { g: A, label: 'Tâches échouées', ic: 'tasks', sub: 'tâches', run: () => go('taches', new URLSearchParams({ g: 'failed' })) },
    { g: A, label: 'Rechercher dans les journaux', ic: 'logs', sub: 'journaux', run: () => { go('journaux'); setTimeout(() => page?.focusSearch?.(), 200) } },
    { g: A, label: 'Basculer le thème clair ou sombre', ic: 'sun', run: toggleTheme }, { g: A, label: (live.notifOn() ? 'Désactiver' : 'Activer') + ' les notifications', ic: 'bell', run: live.toggleNotifications }, { g: A, label: 'Copier le lien de cette vue', ic: 'copy', run: () => copy(location.href, 'Lien copié.') },
    { g: A, label: 'Enregistrer cette vue…', ic: 'star', run: saveView }, { g: A, label: 'Raccourcis clavier', ic: 'sliders', run: help }, { g: A, label: 'Se déconnecter', ic: 'logout', run: logout });
  if (deferred) c.push({ g: A, label: 'Installer l’application', ic: 'down', run: () => deferred.prompt() });
  for (const v of LS.get('ofsi-views', [])) c.push({ g: 'Vues enregistrées', label: v.name, ic: 'star', sub: 'vue', run: () => { location.hash = v.hash } });
  for (const w of state.status?.workers || []) c.push({ g: 'Machines', label: w.name, ic: 'server', sub: w.online ? 'en ligne' : 'hors ligne', run: () => openMachine(w.id) });
  if (session.write) for (const w of state.status?.workers || []) if (w.online || w.paused) c.push({ g: 'Machines', q: true, label: (w.paused ? 'Reprendre ' : 'Mettre en pause ') + w.name, kw: w.paused ? 'reprise' : 'suspendre arreter', ic: 'server', sub: 'action', run: () => workerControl(w.paused ? 'pc-resume' : 'pc-pause', w.id) });
  for (const t of (state.tasks || []).slice(0, 200)) c.push({ g: 'Tâches', label: taskTitle(t), ic: 'tasks', sub: (STATUS[t.status]?.[0] || '').toLowerCase(), run: () => go('taches/' + encodeURIComponent(t.id)) });
  if (session.write) for (const t of (state.tasks || []).filter(t => t.status === 'failed').slice(0, 20)) c.push({ g: 'Tâches', q: true, label: 'Relancer ' + taskTitle(t), ic: 'refresh', sub: 'action', run: () => taskControl('retry', t.id).catch(e => toast(e.message, 'err')) });
  for (const [k, [l, ic]] of Object.entries(PAGES)) c.push({ g: P, label: l, ic, sub: section(k) === 'plus' && k !== 'plus' ? 'Plus' : 'page', run: () => go(k) });
  c.push({ g: P, label: 'Résultats', ic: 'results', sub: 'page', run: () => { location.hash = SECTION_HOME.resultats } });
  return c;
}
function saveView() { const name = prompt('Nom de la vue (page et filtres actuels) :'); if (name) { LS.set('ofsi-views', [...LS.get('ofsi-views', []).filter(v => v.name !== name), { name, hash: location.hash || '#/accueil' }]); toast('Vue enregistrée.', 'ok') } }
function openPalette() {
  if (pal || $('#app').hidden) return; const prev = document.activeElement;
  const el = document.createElement('div'); el.className = 'pal'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', 'Rechercher'); el.innerHTML = `<input id="pq" placeholder="Rechercher ou lancer une action" aria-label="Rechercher" autocomplete="off" enterkeyhint="go"><ul id="pl" role="listbox"></ul>`;
  const scrim = document.createElement('div'); scrim.className = 'scrim'; scrim.style.zIndex = 79; document.body.append(scrim, el); $('#app').inert = true; let sel = 0, items = [];
  const close = () => { el.remove(); scrim.remove(); pal = null; if (!document.querySelector('.drawer,.dlg')) $('#app').inert = false; (prev?.isConnected ? prev : $('#pal')).focus?.({ preventScroll: true }) }; pal = { close };
  const draw = () => {
    const q = norm(el.querySelector('#pq').value).trim(), all = commands();
    const qs = stem(q), rank = c => { const l = norm(c.label), ws = l.split(/[\s:]+/); return l.startsWith(q) ? 0 : ws.some(w => w.startsWith(q) || stem(w).startsWith(qs)) ? 1 : l.includes(q) ? 2 : norm(c.sub || '').includes(q) || norm(c.kw || '').split(' ').some(w => w && w.startsWith(q)) ? 3 : 9 };   // « journal » trouve « Journaux »
    items = q ? all.map(c => [rank(c), c]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0]).map(x => x[1]).slice(0, 40) : [...['Actions', 'Vues enregistrées', 'Machines', 'Tâches', 'Pages'].flatMap(g => all.filter(c => c.g === g && !c.q).slice(0, g === 'Pages' ? 30 : 6))];
    sel = Math.min(sel, Math.max(0, items.length - 1)); let last = '';
    el.querySelector('#pl').innerHTML = items.map((c, i) => { const hd = !q && c.g !== last ? `<li class="g" role="presentation">${esc(c.g)}</li>` : ''; last = c.g; return `${hd}<li role="option" data-i="${i}" aria-selected="${i === sel}">${icon(c.ic).s}<span>${esc(c.label)}</span><small>${esc(c.sub || '')}</small></li>` }).join('') || `<li class="g" role="presentation">Aucun résultat pour « ${esc(el.querySelector('#pq').value)} »</li>`;
    el.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest' });
  };
  const runI = i => { const c = items[i]; if (c) { close(); setTimeout(c.run, 0) } };
  el.addEventListener('keydown', e => { if (e.key === 'Escape') { close(); e.stopPropagation() } else if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); draw(); e.preventDefault() } else if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault() } else if (e.key === 'Enter') { runI(sel); e.preventDefault() } else if (e.key === 'Tab') e.preventDefault() });
  el.querySelector('#pq').oninput = () => { sel = 0; draw() }; el.querySelector('#pl').onclick = e => { const li = e.target.closest('li[data-i]'); if (li) runI(+li.dataset.i) }; scrim.onclick = close; draw(); el.querySelector('#pq').focus();
  if (!state.tasks?.length) api('/api/v1/tasks?limit=200').then(t => { if (Array.isArray(t) && !state.tasks?.length) state.tasks = t; if (pal && el.isConnected) draw() }).catch(() => { });   // les tâches se cherchent sans être passé par la page Tâches
}
function help() {
  dialog({ title: 'Raccourcis clavier', body: `<dl class="facts"><dt><kbd>Ctrl</kbd> <kbd>K</kbd> ou <kbd>/</kbd></dt><dd>Rechercher ou lancer une action</dd><dt><kbd>g</kbd> puis <kbd>a</kbd></dt><dd>Accueil</dd><dt><kbd>g</kbd> puis <kbd>t</kbd></dt><dd>Tâches</dd><dt><kbd>g</kbd> puis <kbd>m</kbd></dt><dd>Machines</dd><dt><kbd>g</kbd> puis <kbd>r</kbd></dt><dd>Résultats</dd><dt><kbd>g</kbd> puis <kbd>p</kbd> <kbd>o</kbd> <kbd>n</kbd></dt><dd>Parties · Modèles · Données</dd><dt><kbd>g</kbd> puis <kbd>e</kbd></dt><dd>Entraînements</dd><dt><kbd>g</kbd> puis <kbd>v</kbd> <kbd>i</kbd> <kbd>j</kbd> <kbd>d</kbd> <kbd>x</kbd></dt><dd>Versions du code · Pilotage automatique · Journaux · Diagnostics · Accès et jetons</dd><dt><kbd>?</kbd></dt><dd>Cette aide</dd><dt><kbd>Échap</kbd></dt><dd>Fermer</dd></dl>` });
}
let g = 0;
addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); pal ? pal.close() : openPalette(); return }
  const tag = (e.target.tagName || '').toLowerCase(); if (['input', 'textarea', 'select'].includes(tag) || e.target.isContentEditable || e.ctrlKey || e.metaKey || e.altKey || $('#app').hidden || pal || document.querySelector('.drawer,.dlg,.menu')) return;
  if (e.key === '?') { help(); return } if (e.key === '/') { e.preventDefault(); openPalette(); return }
  if (g) { clearTimeout(g); g = 0; const m = { a: 'accueil', t: 'taches', m: 'machines', r: 'resultats', j: 'journaux', v: 'versions', i: 'pilotage', d: 'diagnostics', x: 'admin', p: 'arene', o: 'modeles', e: 'entrainements', n: 'donnees' }[e.key]; if (m) { if (m === 'resultats') location.hash = SECTION_HOME.resultats; else go(m) } return } if (e.key === 'g') g = setTimeout(() => g = 0, 1200);
});
/* ---------- actions globales (delegation) ---------- */
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act;
  if (a === 'fav') { const on = toggleFav(b.dataset.kind, b.dataset.id); toast(on ? 'Ajouté aux favoris.' : 'Retiré des favoris.', 'ok'); window.dispatchEvent(new CustomEvent('ofsi:refresh')); return }
  if (a === 'task') { go('taches/' + encodeURIComponent(b.dataset.id)); return }
  if (a === 'pc-menu') { pcMenu(b, b.dataset.id); return }
  if (a === 'pc-sw') { workerControl(b.dataset.on === '1' ? 'pc-pause' : 'pc-resume', b.dataset.id); return }
});
$('#pal').onclick = openPalette; $('#th').onclick = toggleTheme; $('#out').onclick = () => logout(); $('#bell').onclick = () => go('accueil');
let deferred = null; addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e });
/* ---------- en-tete condense, format ---------- */
function syncBar() { const on = scrollY > 150 && !desk(); document.body.classList.toggle('scrolled', on); const b = $('#cbar'); b.inert = !on; b.setAttribute('aria-hidden', String(!on)) }
addEventListener('scroll', syncBar, { passive: true });
const mqDesk = matchMedia('(min-width: 900px)'); const fmt = () => { document.body.classList.toggle('is-phone', !mqDesk.matches); syncBar() }; mqDesk.addEventListener?.('change', fmt); fmt();
/* ---------- pages d'extension (ext_*.py cote coordinateur) : chargees a la connexion, rangees dans Plus > Atelier ---------- */
async function loadExtensions() {
  try {
    const { pages = [] } = await api('/api/v1/extensions'); if (!pages.length) return; const add = {}, meta = [];
    for (const pg of pages) { if (!/^[a-z0-9-]+$/.test(pg.key) || PAGES[pg.key] || !/^pages\/[\w-]+\.js$/.test(pg.module)) continue; try { add[pg.key] = [pg.label, pg.icon || 'info', await import('./' + pg.module)]; meta.push({ key: pg.key, label: pg.label, icon: pg.icon }) } catch (e) { console.error(e) } }
    PAGES = { ...PAGES, ...add }; window.__ofsiExtPages = Object.keys(add); window.__ofsiExtMeta = meta;
  } catch { }
}
/* ---------- connexion ---------- */
async function boot() {
  if (!session.tok) { $('#login').hidden = false; $('#app').hidden = true; $('#tok').focus(); return }
  try {
    const c = await api('/api/v1/console'); state.console = c; session.write = c.write; session.role = c.write ? 'admin' : 'read';
    document.body.dataset.write = String(c.write); $('#role').textContent = c.write ? 'Administrateur' : 'Lecture seule'; $('#login').hidden = true; $('#app').hidden = false;
    root.innerHTML = '<div class="sk sk-l"></div><div class="sk sk-t"></div><div class="sk sk-c"></div>';   // chargement à froid : jamais d'écran vide en attendant le serveur
    await loadExtensions(); shell(); badges(); live.start(); route(); freshness();
    document.getElementById('ro-style')?.remove(); if (!c.write) document.head.insertAdjacentHTML('beforeend', '<style id="ro-style">.admin-only{display:none!important}</style>');
  } catch (err) { $('#lerr').textContent = err.message; if (!$('#login').hidden || true) { setToken(''); $('#login').hidden = false; $('#app').hidden = true } }
}
function logout() {
  live.stop(); page?.destroy?.(); page = null; pageKey = ''; closeAll(); pal?.close(); setToken(''); state.status = null; state.events = []; state.history = []; state.tasks = []; session.write = false; root.replaceChildren(); $('#app').hidden = true; $('#login').hidden = false; $('#tok').value = ''; $('#tok').focus();
}
onAuthLost(() => { if (!$('#app').hidden) { logout(); $('#lerr').textContent = 'Session expirée ou jeton invalide.' } });
$('#lf').onsubmit = e => { e.preventDefault(); setToken($('#tok').value.trim()); $('#lerr').textContent = ''; boot() };
/* ---------- reactivite ---------- */
let lastRender = 0;
subscribeTodo(() => { if (!$('#app').hidden) badges() });
subscribe(what => {
  if ($('#app').hidden) return;
  if (['status', 'delta', 'alerts', 'events'].includes(what)) { badges(); if (what === 'status') remember() }
  page?.update?.(what); if (what === 'fresh') freshness();
});
window.addEventListener('ofsi:refresh', async () => { try { const S = await api('/api/v1/status'); (await import('./api.js')).setStatus(S) } catch { } emit('refresh'); page?.update?.('refresh'); if (tasks) { } });
document.addEventListener('visibilitychange', () => { if (!document.hidden && session.tok) window.dispatchEvent(new CustomEvent('ofsi:refresh')) });
if ('serviceWorker' in navigator && (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) navigator.serviceWorker.register('/sw.js').catch(() => { });
applyTheme(); boot();
window.OFSI = { go, state, session, setTheme, logout, help, install: () => deferred?.prompt(), canInstall: () => !!deferred };
