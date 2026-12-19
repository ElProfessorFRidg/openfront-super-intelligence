/* Diagnostics : santé du serveur et de cette session (WebSocket, horloge, réseau, notifications, PWA). Un contrôle par ligne (.chk), verdict en grand, relancer, copier le rapport. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, glyph, copy, paint } from '../util.js';
import { ping, notifOn } from '../live.js';

let last = null;
export function mount(root) {
  root.innerHTML = `<div class="mo-w"><p class="mo-verdict" id="sc" role="status" aria-live="polite">…</p><div class="tools mo-tools"><button class="btn pri" type="button" id="dr">${icon('refresh').s}Relancer les tests</button><button class="btn" type="button" id="dc">${icon('copy').s}Copier le rapport</button></div>
  <h2 class="mo-sec">Serveur</h2><div class="card cr-list mo-chks" id="ds"></div><h2 class="mo-sec">Cette session</h2><div class="card cr-list mo-chks" id="dn"></div></div>`;
  const q = s => root.querySelector(s); let busy = false;
  const LBL = { base_de_donnees: 'Base de données', stockage: 'Stockage', machines: 'Machines', fraicheur_battements: 'Fraîcheur des signaux', versions: 'Versions du code', publication_github: 'Publication GitHub', signature: 'Signature des versions', temps_reel: 'Temps réel', horloge_serveur: 'Horloge du serveur', websocket: 'Temps réel', horloge_navigateur: 'Horloge de cet appareil', reseau: 'Réseau', notifications: 'Notifications', application_installable: 'Application installée', role: 'Rôle', serveur: 'Serveur' };
  const fix = i => { let t = String(i.detail ?? '').replace(/\(s\)/g, 's'); if (i.name === 'stockage') t = t.replace(/(\d)\.(\d)/g, '$1,$2'); if (t === '{}') t = 'rien en attente'; return t };
  const line = i => { const w = i.ok ? ['Réussi', 'done', ''] : i.level === 'error' ? ['Problème', 'failed', 'w-fail'] : i.level === 'warning' ? ['À surveiller', 'warn', 'w-warn'] : ['Information', 'free', '']; return h`<div class="chk cr-row mo-chk"><span class="mo-pst ${i.ok ? '' : i.level === 'error' ? 'err' : i.level === 'warning' ? 'warn' : ''}">${glyph(w[1])}</span><span class="mr-t"><b>${LBL[i.name] || i.name.replaceAll('_', ' ')}</b><span><span class="stw ${w[2]}">${glyph(w[1])}${w[0]}</span> · ${fix(i)}</span></span></div>` };
  async function run() {
    if (busy) return; busy = true; q('#dr').disabled = true; q('#sc').textContent = 'Tests en cours…';
    const server = [], local = []; const add = (arr, name, ok, level, detail, advice = '') => arr.push({ name, ok: !!ok, level: ok ? 'ok' : level, detail, advice });
    try { const r = await api('/api/v1/diagnostics'); server.push(...r.items) } catch (e) { add(server, 'serveur', false, 'error', 'diagnostic indisponible : ' + e.message, 'Vérifiez la connexion au serveur (OFSI-Connect) et le jeton.') }
    ping(); await new Promise(r => setTimeout(r, 700)); const f = state.fresh;
    add(local, 'websocket', f.live, 'warning', f.live ? 'actif' + (f.rtt != null ? ' · aller-retour ' + f.rtt + ' ms' : '') : 'inactif : sondage toutes les 5 s', 'Un proxy peut bloquer WebSocket ; la console reste utilisable.');
    if (f.skew != null) add(local, 'horloge_navigateur', Math.abs(f.skew) < 120, 'warning', 'écart avec le serveur : ' + Math.round(f.skew) + ' s', 'Resynchronisez l’heure de cet appareil.');
    add(local, 'reseau', navigator.onLine, 'error', navigator.onLine ? 'en ligne' : 'hors ligne', 'Vérifiez la connexion.');
    add(local, 'notifications', notifOn(), 'info', 'Notification' in window ? (notifOn() ? 'activées' : 'permission ' + ({ denied: 'refusée', default: 'non demandée', granted: 'accordée' }[Notification.permission] || Notification.permission)) : 'non prises en charge', 'Activez-les dans les préférences.');
    add(local, 'application_installable', !!navigator.serviceWorker?.controller, 'info', navigator.serviceWorker?.controller ? 'service worker actif' : 'service worker inactif', 'HTTPS est requis pour installer l’application.');
    add(local, 'role', true, 'info', session.write ? 'administrateur' : 'lecture seule');
    last = { t: new Date().toISOString(), serveur: server, session: local };
    const bad = [...server, ...local].filter(i => !i.ok && i.level !== 'info'), err = bad.filter(i => i.level === 'error').length;
    q('#sc').innerHTML = err ? `<span class="err">${glyph('failed').s}${err} problème${err > 1 ? 's' : ''} bloquant${err > 1 ? 's' : ''}</span>` : bad.length ? `<span class="warn">${glyph('warn').s}${bad.length} point${bad.length > 1 ? 's' : ''} à surveiller</span>` : `<span class="ok">${glyph('done').s}Tout est en ordre</span>`;
    paint(q('#ds'), server.map(i => String(line(i))).join('')); paint(q('#dn'), local.map(i => String(line(i))).join('')); busy = false; q('#dr').disabled = false;
  }
  q('#dr').onclick = run; q('#dc').onclick = () => last && copy(JSON.stringify(last, null, 1), 'Rapport copié, sans jeton.'); run();
  return { update() { }, destroy() { } };
}
