/* Console OpenFront SI : coque (navigation laterale / barre d'onglets mobile), routeur par hash (#/page[/id][?filtres]), connexion, palette de commandes, raccourcis, themes, PWA. */
import { api, session, setToken, state, subscribe, emit, onAuthLost } from './api.js';
import { $, $$, h, raw, esc, icon, LS, toast, copy, toggleFav, favs } from './util.js';
import * as live from './live.js';
import { closeAll, menu } from './ui.js';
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
import { createTask, addMachine } from './operator.js';
import { pcMenu, openMachine } from './pages/machines.js';
import { workerControl, taskControl } from './operator.js';

let PAGES = { accueil: ['Accueil', 'home', home], entrainements: ['Entraînements', 'pulse', training], taches: ['Tâches', 'tasks', tasks], experiences: ['Expériences', 'flask', experimentsPage], comparateur: ['Comparateur', 'flask', compare], arene: ['Parties', 'play', arena], modeles: ['Modèles', 'box', models], donnees: ['Données', 'down', dataPage], machines: ['Machines', 'server', machines], journaux: ['Journaux', 'logs', logs], versions: ['Versions', 'bolt', versionsPage], pilotage: ['Pilotage', 'bolt', pilotPage], diagnostics: ['Diagnostics', 'pulse', diag], admin: ['Administration', 'cog', admin] };
let page = null, pageKey = '', root = $('#view');
/* ---------- coque ---------- */
function shell() {
  $('#nav').innerHTML = Object.entries(PAGES).map(([k, [l, ic]]) => `<a href="#/${k}" data-p="${k}">${icon(ic).s}<span>${esc(l)}</span><b class="n" data-n="${k}" hidden></b></a>`).join('');
  const SHORT = { admin: 'Admin', entrainements: 'Entraîn.' }; $('#tabbar').innerHTML = Object.entries(PAGES).filter(([k]) => !['diagnostics', 'comparateur', 'donnees', 'versions', 'modeles', 'arene', 'pilotage', 'experiences', ...(window.__ofsiExtPages || [])].includes(k)).map(([k, [l, ic]]) => `<a href="#/${k}" data-p="${k}">${icon(ic).s}<span>${esc(SHORT[k] || l)}</span><b class="n" data-n="${k}" hidden></b></a>`).join('');
  $('#pal').innerHTML = `${icon('search').s}<span>Rechercher ou commander</span><kbd>Ctrl K</kbd>`; $('#bell').innerHTML = icon('bell').s; $('#out').innerHTML = icon('logout').s; themeIcon();
}
const themeIcon = () => { $('#th').innerHTML = (document.documentElement.dataset.theme === 'light' ? icon('sun') : icon('moon')).s };
function setTheme(t) { document.documentElement.dataset.theme = t; LS.set('ofsi-theme', t); document.querySelector('meta[name=theme-color]').content = t === 'light' ? '#f3f6f9' : '#0a0e13'; themeIcon() }
const toggleTheme = () => setTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
function badges() {
  const S = state.status, a = live.visibleAlerts(), T = S?.tasks || {};
  const set = (k, n, hot) => $$(`[data-n="${k}"]`).forEach(b => { b.hidden = !n; b.textContent = n; b.classList.toggle('hot', !!hot) });
  set('taches', (T.running || 0) + (T.leased || 0) || '', false); set('machines', S ? S.workers.filter(w => w.online).length + '/' + S.workers.length : '', false); set('accueil', a.length || '', true);
  $('#bell').classList.toggle('dng', a.some(x => x.severity === 'error')); $('#bell').innerHTML = icon('bell').s + (a.length ? `<b style="font-size:11px;margin-left:2px">${a.length}</b>` : ''); $('#bell').setAttribute('aria-label', 'Alertes : ' + a.length);
  $('#ver').textContent = 'Coordinateur · protocole 1';
}
function freshness() {
  const el = $('#fresh'), f = state.fresh, off = !navigator.onLine, s = Math.round((Date.now() - f.lastMsg) / 1000);
  let cls = 'badge', txt;
  if (off) { cls += ' err'; txt = 'Hors ligne' } else if (f.live) { cls += s > 25 ? ' warn' : ' ok'; txt = s > 25 ? `Données anciennes (${s} s)` : '● En direct' } else { cls += ' warn'; txt = 'Mode secours' }
  el.className = cls; el.textContent = txt; el.title = f.live ? `WebSocket actif · dernier message il y a ${s} s${f.rtt != null ? ' · ' + f.rtt + ' ms' : ''}` : 'WebSocket indisponible : actualisation toutes les 5 s';
  const b = $('#banner'); b.hidden = !off; if (off) { const l = LS.get('ofsi-last', null); b.textContent = 'Hors ligne' + (l ? ` · dernier état connu il y a ${Math.round((Date.now() / 1000 - l.t) / 60)} min : ${l.summary}` : '') + ' — consultation seule.' }
}
setInterval(freshness, 1000); addEventListener('online', freshness); addEventListener('offline', freshness);
function remember() { const S = state.status; if (!S) return; const on = S.workers.filter(w => w.online).length, T = S.tasks || {}; LS.set('ofsi-last', { t: Date.now() / 1000, summary: `${on}/${S.workers.length} machines en ligne · ${(T.running || 0) + (T.leased || 0)} en cours · ${T.failed || 0} échouées` }) }
/* ---------- routeur ---------- */
function parse() { const [path, qs] = location.hash.replace(/^#\/?/, '').split('?'); const [p, id] = path.split('/'); return { p: PAGES[p] ? p : 'accueil', id: id ? decodeURIComponent(id) : '', params: new URLSearchParams(qs || '') } }
export const go = (p, params) => { location.hash = '#/' + p + (params && [...params].length ? '?' + params : '') };
function route() {
  if (!session.tok || $('#app').hidden) return;
  const { p, id, params } = parse(), key = p;
  $$('[data-p]').forEach(a => a.getAttribute('aria-current') === 'page' && p !== a.dataset.p ? a.removeAttribute('aria-current') : a.dataset.p === p && a.setAttribute('aria-current', 'page'));
  $('#ttl').textContent = PAGES[p][0]; $('#crumb').textContent = 'OpenFront SI'; document.title = 'OpenFront SI · ' + PAGES[p][0];
  if (key !== pageKey || p === 'journaux') { page?.destroy?.(); root.replaceChildren(); page = PAGES[p][2].mount(root, params); pageKey = key; window.scrollTo(0, 0) }
  if (p === 'taches' && id) tasks.openTask(id);
}
addEventListener('hashchange', route);
/* ---------- palette ---------- */
let pal = null;
function commands() {
  const c = Object.entries(PAGES).map(([k, [l, ic]]) => ({ label: 'Aller à ' + l, ic, sub: 'page', run: () => go(k) }));
  c.push({ label: 'Erreurs des dernières 24 h', ic: 'warn', sub: 'journaux', run: () => go('journaux', new URLSearchParams({ level: 'error' })) }, { label: 'Tâches échouées', ic: 'tasks', sub: 'tâches', run: () => go('taches', new URLSearchParams({ g: 'failed' })) }, { label: 'Interventions requises', ic: 'warn', sub: 'expériences', run: () => go('experiences') }, { label: 'Actualiser maintenant', ic: 'refresh', run: () => { window.dispatchEvent(new CustomEvent('ofsi:refresh')); live.loadAlerts() } },
    { label: 'Basculer le thème clair / sombre', ic: 'sun', run: toggleTheme }, { label: (live.notifOn() ? 'Désactiver' : 'Activer') + ' les notifications', ic: 'bell', run: live.toggleNotifications }, { label: 'Copier le lien de cette vue', ic: 'link', run: () => copy(location.href, 'Lien copié.') },
    { label: 'Enregistrer cette vue…', ic: 'plus', run: saveView }, { label: 'Afficher les raccourcis clavier', ic: 'info', run: help }, { label: 'Se déconnecter', ic: 'logout', run: logout });
  if (session.write) c.push({ label: 'Créer une tâche…', ic: 'plus', sub: 'action', run: () => createTask().catch(e => toast(e.message, 'err')) }, { label: 'Ajouter un ordinateur…', ic: 'server', sub: 'action', run: addMachine });
  for (const w of state.status?.workers || []) c.push({ label: 'Machine : ' + w.name, ic: 'server', sub: w.online ? 'en ligne' : 'hors ligne', run: () => openMachine(w.id) });
  for (const t of (state.tasks || []).slice(0, 60)) c.push({ label: 'Tâche : ' + (t.name || t.id), ic: 'tasks', sub: t.status, run: () => go('taches/' + encodeURIComponent(t.id)) });
  for (const v of LS.get('ofsi-views', [])) { c.push({ label: 'Vue : ' + v.name, ic: 'search', run: () => { location.hash = v.hash } }, { label: 'Supprimer la vue : ' + v.name, ic: 'trash', run: () => LS.set('ofsi-views', LS.get('ofsi-views', []).filter(x => x.name !== v.name)) }) }
  if (deferred) c.push({ label: 'Installer l’application', ic: 'down', run: () => deferred.prompt() });
  return c;
}
function saveView() { const name = prompt('Nom de la vue (page + filtres actuels) :'); if (name) LS.set('ofsi-views', [...LS.get('ofsi-views', []).filter(v => v.name !== name), { name, hash: location.hash || '#/accueil' }]) }
function openPalette() {
  if (pal || $('#app').hidden) return; const prev = document.activeElement;
  const el = document.createElement('div'); el.className = 'pal'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Commandes rapides'); el.innerHTML = `<input id="pq" placeholder="Aller à une page, une machine, une tâche, ou lancer une action…" aria-label="Commande" autocomplete="off"><ul id="pl" role="listbox"></ul>`;
  const scrim = document.createElement('div'); scrim.className = 'scrim'; document.body.append(scrim, el); let sel = 0, items = [];
  const close = () => { el.remove(); scrim.remove(); pal = null; prev?.isConnected && prev.focus() }; pal = { close };
  const draw = () => { const q = el.querySelector('#pq').value.toLowerCase().trim(); items = commands().filter(c => c.label.toLowerCase().includes(q) || (c.sub || '').includes(q)).slice(0, 40); sel = Math.min(sel, Math.max(0, items.length - 1)); el.querySelector('#pl').innerHTML = items.map((c, i) => `<li role="option" data-i="${i}" aria-selected="${i === sel}">${icon(c.ic).s}${esc(c.label)}<small>${esc(c.sub || '')}</small></li>`).join('') || '<li class="dim">Aucune commande.</li>'; el.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest' }) };
  const runI = i => { const c = items[i]; if (c) { close(); setTimeout(c.run, 0) } };
  el.addEventListener('keydown', e => { if (e.key === 'Escape') { close(); e.stopPropagation() } else if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); draw(); e.preventDefault() } else if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault() } else if (e.key === 'Enter') { runI(sel); e.preventDefault() } });
  el.querySelector('#pq').oninput = () => { sel = 0; draw() }; el.querySelector('#pl').onclick = e => { const li = e.target.closest('li[data-i]'); if (li) runI(+li.dataset.i) }; scrim.onclick = close; draw(); el.querySelector('#pq').focus();
}
function help() {
  import('./ui.js').then(({ dialog }) => dialog({ title: 'Raccourcis clavier', body: `<dl class="facts"><dt><kbd>Ctrl</kbd> <kbd>K</kbd></dt><dd>Commandes rapides</dd><dt><kbd>g</kbd> puis <kbd>a</kbd> <kbd>e</kbd> <kbd>r</kbd> <kbd>t</kbd> <kbd>c</kbd> <kbd>o</kbd> <kbd>p</kbd> <kbd>n</kbd> <kbd>v</kbd> <kbd>m</kbd> <kbd>j</kbd> <kbd>d</kbd> <kbd>x</kbd></dt><dd>Accueil · Entraînements · Expériences · Tâches · Comparateur · Modèles · Parties · Données · Versions · Machines · Journaux · Diagnostics · Administration</dd><dt><kbd>/</kbd></dt><dd>Rechercher dans les journaux</dd><dt><kbd>?</kbd></dt><dd>Cette aide</dd><dt><kbd>Échap</kbd></dt><dd>Fermer la fenêtre ou le panneau</dd></dl>` }));
}
let g = 0;
addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); pal ? pal.close() : openPalette(); return }
  const tag = (e.target.tagName || '').toLowerCase(); if (['input', 'textarea', 'select'].includes(tag) || e.target.isContentEditable || e.ctrlKey || e.metaKey || e.altKey || $('#app').hidden) return;
  if (e.key === '?') { help(); return } if (e.key === '/') { e.preventDefault(); go('journaux'); setTimeout(() => page?.focusSearch?.(), 200); return }
  if (g) { clearTimeout(g); g = 0; const m = { a: 'accueil', e: 'entrainements', r: 'experiences', t: 'taches', c: 'comparateur', o: 'modeles', p: 'arene', n: 'donnees', v: 'versions', i: 'pilotage', m: 'machines', j: 'journaux', d: 'diagnostics', x: 'admin' }[e.key]; if (m) go(m); return } if (e.key === 'g') g = setTimeout(() => g = 0, 1200);
});
/* ---------- actions globales (delegation) ---------- */
document.addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return; const a = b.dataset.act;
  if (a === 'fav') { const on = toggleFav(b.dataset.kind, b.dataset.id); toast(on ? 'Ajouté aux favoris.' : 'Retiré des favoris.', 'ok'); window.dispatchEvent(new CustomEvent('ofsi:refresh')); return }
  if (a === 'task') { go('taches/' + encodeURIComponent(b.dataset.id)); return }
  if (a === 'pc-menu') { pcMenu(b, b.dataset.id); return }
});
$('#pal').onclick = openPalette; $('#th').onclick = toggleTheme; $('#out').onclick = () => logout(); $('#bell').onclick = () => go('accueil');
let deferred = null; addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e });
/* ---------- pages d'extension (ext_*.py cote coordinateur) : chargees a la connexion, inserees avant Diagnostics ---------- */
async function loadExtensions() {
  try {
    const { pages = [] } = await api('/api/v1/extensions'); if (!pages.length) return; const add = {};
    for (const pg of pages) { if (!/^[a-z0-9-]+$/.test(pg.key) || PAGES[pg.key] || !/^pages\/[\w-]+\.js$/.test(pg.module)) continue; try { add[pg.key] = [pg.label, pg.icon || 'info', await import('./' + pg.module)] } catch (e) { console.error(e) } }
    const out = {}; for (const [k, v] of Object.entries(PAGES)) { if (k === 'diagnostics') Object.assign(out, add); out[k] = v } PAGES = out; window.__ofsiExtPages = Object.keys(add);
  } catch { }
}
/* ---------- connexion ---------- */
async function boot() {
  if (!session.tok) { $('#login').hidden = false; $('#app').hidden = true; $('#tok').focus(); return }
  try {
    const c = await api('/api/v1/console'); state.console = c; session.write = c.write; session.role = c.write ? 'admin' : 'read';
    document.body.dataset.write = String(c.write); $('#role').textContent = c.write ? 'Administrateur' : 'Lecture seule'; $('#login').hidden = true; $('#app').hidden = false;
    await loadExtensions(); shell(); badges(); live.start(); route(); freshness();
    if (!c.write) document.head.insertAdjacentHTML('beforeend', '<style>.admin-only{display:none!important}</style>');
  } catch (err) { $('#lerr').textContent = err.message; if (!$('#login').hidden || true) { setToken(''); $('#login').hidden = false; $('#app').hidden = true } }
}
function logout() {
  live.stop(); page?.destroy?.(); page = null; pageKey = ''; closeAll(); pal?.close(); setToken(''); state.status = null; state.events = []; state.history = []; state.tasks = []; session.write = false; root.replaceChildren(); $('#app').hidden = true; $('#login').hidden = false; $('#tok').value = ''; $('#tok').focus();
}
onAuthLost(() => { if (!$('#app').hidden) { logout(); $('#lerr').textContent = 'Session expirée ou jeton invalide.' } });
$('#lf').onsubmit = e => { e.preventDefault(); setToken($('#tok').value.trim()); $('#lerr').textContent = ''; boot() };
/* ---------- reactivite ---------- */
let lastRender = 0;
subscribe(what => {
  if ($('#app').hidden) return;
  if (['status', 'delta', 'alerts', 'events'].includes(what)) { badges(); if (what === 'status') remember() }
  page?.update?.(what); if (what === 'fresh') freshness();
});
window.addEventListener('ofsi:refresh', async () => { try { const S = await api('/api/v1/status'); (await import('./api.js')).setStatus(S) } catch { } emit('refresh'); page?.update?.('refresh'); if (tasks) { } });
document.addEventListener('visibilitychange', () => { if (!document.hidden && session.tok) window.dispatchEvent(new CustomEvent('ofsi:refresh')) });
if ('serviceWorker' in navigator && (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) navigator.serviceWorker.register('/sw.js').catch(() => { });
boot();
window.OFSI = { go, state, session };
