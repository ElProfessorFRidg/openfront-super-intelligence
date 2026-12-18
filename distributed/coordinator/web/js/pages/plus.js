/* Plus : hub en liste groupee (chaque entree avec son etat en grise) et Preferences (theme, notifications, vues enregistrees, installation, raccourcis).
   Les actions de la coque (theme, deconnexion, installation, aide) passent par window.OFSI, renseigne par app.js. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, LS, toast, bytes, plural, paint, themePref } from '../util.js';
import * as live from '../live.js';

const THEMES = { system: 'Système', light: 'Clair', dark: 'Sombre' };
const PILOT = { off: 'Arrêté', dry: 'Propose seulement', auto: 'Automatique' };
let pilotMode = null;
const row = (href, ic, label, val, cls = '') => h`<a class="cr-row ${cls}" href="${href}"><span class="cr-i">${icon(ic)}</span><span>${label}</span>${val ? h`<span class="row-v">${val}</span>` : ''}${icon('chev', 'chev')}</a>`;
function stateTexts() {
  const S = state.status, v = S?.versions || [], pend = v.filter(x => x.status === 'pending').length, st = S?.storage, ext = (window.__ofsiExtPages || []).length;
  return {
    versions: S ? (pend ? `${pend} à approuver` : plural(v.length, 'version')) : '', pilot: pilotMode ? PILOT[pilotMode] || '' : '', logs: state.events.length ? plural(state.events.length, 'événement') : '',
    storage: st ? `${bytes(st.used_bytes)} sur ${bytes(st.quota_bytes)}` : '', admin: session.write ? 'Administrateur' : 'Lecture seule', atelier: ext ? plural(ext, 'page') : '', prefs: 'Thème ' + THEMES[themePref()].toLowerCase(),
  };
}
const draw = () => { const t = stateTexts(); return h`<div class="hub">
  <section class="hub-g"><p class="sr-g">Code et automatisme</p><div class="card cr-list">${row('#/versions', 'branch', 'Versions du code', t.versions)}${row('#/pilotage', 'pilot', 'Pilotage automatique', t.pilot)}</div></section>
  <section class="hub-g"><p class="sr-g">Surveillance</p><div class="card cr-list">${row('#/journaux', 'logs', 'Journaux', t.logs)}${row('#/diagnostics', 'pulse', 'Diagnostics', '')}</div></section>
  <section class="hub-g"><p class="sr-g">Données et accès</p><div class="card cr-list">${row('#/admin?s=storage', 'storage', 'Stockage et publication', t.storage)}${row('#/admin', 'key', 'Accès et jetons', t.admin)}</div></section>
  <section class="hub-g"><p class="sr-g">Outils et réglages</p><div class="card cr-list">${row('#/atelier', 'tool', 'Atelier', t.atelier)}${row('#/preferences', 'sliders', 'Préférences', t.prefs)}</div></section>
  <section class="hub-g"><div class="card cr-list"><button class="cr-row logout" type="button" data-do="logout"><span class="cr-i">${icon('logout')}</span><span>Se déconnecter</span>${icon('chev', 'chev')}</button></div></section></div>`; };
export function mount(root) {
  const render = () => paint(root, String(draw()));
  root.onclick = e => { if (e.target.closest('[data-do=logout]')) window.OFSI?.logout() };
  render(); api('/api/v1/pilot').then(p => { pilotMode = p?.config?.mode || null; render() }).catch(() => { });
  return { update() { render() }, destroy() { root.onclick = null } };
}
/* ---------- Preferences ---------- */
const KEYS = [['Ctrl K ou /', 'Rechercher ou lancer une action'], ['g puis a', 'Accueil'], ['g puis t', 'Tâches'], ['g puis m', 'Machines'], ['g puis r', 'Résultats'], ['g puis p', 'Parties'], ['g puis o', 'Modèles'], ['g puis e', 'Entraînements'], ['g puis v', 'Versions du code'], ['g puis i', 'Pilotage automatique'], ['g puis j', 'Journaux'], ['g puis d', 'Diagnostics'], ['g puis x', 'Accès et jetons'], ['?', 'Aide des raccourcis'], ['Échap', 'Fermer la fenêtre ou le panneau']];
export const preferences = {
  mount(root) {
    const views = () => LS.get('ofsi-views', []);
    const render = () => {
      const cur = themePref(), nOn = live.notifOn(), can = window.OFSI?.canInstall?.(), vs = views(), supported = 'Notification' in window;
      paint(root, String(h`<section class="card"><div class="card-h"><h2>Thème</h2></div><div class="radios" role="radiogroup" aria-label="Thème">${Object.entries(THEMES).map(([k, l]) => h`<button class="radio" type="button" role="radio" aria-checked="${cur === k}" data-theme="${k}"><span class="r-dot"></span><span>${l}</span></button>`)}</div></section>
        <section class="card"><div class="card-h"><h2>Notifications</h2></div><div class="sw-line"><span>Alertes du navigateur</span><button class="sw ${nOn ? 'on' : ''}" type="button" role="switch" aria-checked="${nOn}" data-do="notif" aria-label="Notifications" ${supported ? '' : raw('disabled')}><span class="sw-k"></span></button></div>${supported ? '' : h`<p class="sub">Non prises en charge par ce navigateur.</p>`}</section>
        <section class="card"><div class="card-h"><h2>Vues enregistrées</h2></div>${vs.length ? h`<div class="cr-list" style="padding:0">${vs.map(v => h`<div class="cr-row" style="min-height:56px"><a class="mr-t" href="${v.hash}" style="text-decoration:none;color:inherit"><b>${v.name}</b><span class="mono">${v.hash}</span></a><button class="btn ghost ic" type="button" data-del="${v.name}" aria-label="Supprimer la vue ${v.name}">${icon('trash')}</button></div>`)}</div>` : h`<p class="sub">Aucune vue enregistrée.</p>`}</section>
        ${can ? h`<section class="card"><div class="sw-line"><span>Application</span><button class="btn" type="button" data-do="install">${icon('down')}Installer</button></div></section>` : ''}
        <section class="card"><div class="card-h"><h2>Raccourcis clavier</h2></div><dl class="facts">${KEYS.map(([k, l]) => h`<dt><kbd>${k}</kbd></dt><dd>${l}</dd>`)}</dl></section>`));
    };
    root.onclick = async e => {
      const t = e.target.closest('[data-theme]'), d = e.target.closest('[data-do]'), del = e.target.closest('[data-del]');
      if (t) { window.OFSI?.setTheme(t.dataset.theme); render() } else if (d?.dataset.do === 'notif') { await live.toggleNotifications(); render() } else if (d?.dataset.do === 'install') window.OFSI?.install?.();
      else if (del) { LS.set('ofsi-views', views().filter(v => v.name !== del.dataset.del)); toast('Vue supprimée.', 'ok'); render() }
    };
    render(); return { update(what) { if (what === 'alerts') render() }, destroy() { root.onclick = null } };
  },
};
