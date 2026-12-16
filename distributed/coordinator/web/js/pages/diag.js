/* Diagnostics : sante du serveur + de cette session (WebSocket, horloge, reseau, notifications, PWA), avec conseil par point. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, copy, paint } from '../util.js';
import { ping, notifOn } from '../live.js';

let last = null;
export function mount(root) {
  root.innerHTML = `<div class="card"><div class="score"><div><div class="mut">État général</div><div class="big" id="sc">…</div></div><span class="sp" style="flex:1"></span><button class="btn" id="dc">${icon('copy').s}Copier le rapport</button><button class="btn pri" id="dr">${icon('refresh').s}Relancer les tests</button></div></div><div class="grid g2"><section class="card"><div class="card-h"><h2>Serveur</h2></div><div id="ds"></div></section><section class="card"><div class="card-h"><h2>Cette session</h2></div><div id="dn"></div></section></div>`;
  const q = s => root.querySelector(s); let busy = false;
  const LBL = { base_de_donnees: 'Base de données', stockage: 'Stockage', machines: 'Machines', fraicheur_battements: 'Fraîcheur des battements', versions: 'Versions du code', publication_github: 'Publication GitHub', signature: 'Signature des versions', temps_reel: 'Temps réel (WebSocket)', horloge_serveur: 'Horloge du serveur', websocket: 'WebSocket', horloge_navigateur: 'Horloge de cet appareil', reseau: 'Réseau', notifications: 'Notifications', application_installable: 'Application installable (PWA)', role: 'Rôle', serveur: 'Serveur' };
  const line = i => h`<div class="chk"><span class="${i.ok ? 'ok' : i.level === 'error' ? 'err' : i.level === 'warning' ? 'warn' : 'info'}">${icon(i.ok ? 'check' : i.level === 'info' ? 'info' : 'warn')}</span><b>${LBL[i.name] || i.name.replaceAll('_', ' ')}</b><span>${i.detail}${!i.ok && i.advice ? h`<br><span class="mut">→ ${i.advice}</span>` : ''}</span></div>`;
  async function run() {
    if (busy) return; busy = true; q('#dr').disabled = true; q('#sc').textContent = 'Tests en cours…';
    const server = [], local = []; const add = (arr, name, ok, level, detail, advice = '') => arr.push({ name, ok: !!ok, level: ok ? 'ok' : level, detail, advice });
    try { const r = await api('/api/v1/diagnostics'); server.push(...r.items) } catch (e) { add(server, 'serveur', false, 'error', 'diagnostic indisponible : ' + e.message, 'Vérifiez la connexion au serveur (OFSI-Connect) et le jeton.') }
    ping(); await new Promise(r => setTimeout(r, 700)); const f = state.fresh;
    add(local, 'websocket', f.live, 'warning', f.live ? 'actif' + (f.rtt != null ? ' · aller-retour ' + f.rtt + ' ms' : '') : 'inactif : mode sondage toutes les 5 s', 'Un proxy peut bloquer WebSocket ; la console reste utilisable.');
    if (f.skew != null) add(local, 'horloge_navigateur', Math.abs(f.skew) < 120, 'warning', 'écart avec le serveur : ' + Math.round(f.skew) + ' s', 'Resynchronisez l’heure de cet appareil.');
    add(local, 'reseau', navigator.onLine, 'error', navigator.onLine ? 'en ligne' : 'hors ligne', 'Vérifiez la connexion.');
    add(local, 'notifications', notifOn(), 'info', 'Notification' in window ? (notifOn() ? 'activées' : 'permission : ' + Notification.permission) : 'non prises en charge', 'Activez-les depuis la cloche (en haut).');
    add(local, 'application_installable', !!navigator.serviceWorker?.controller, 'info', navigator.serviceWorker?.controller ? 'service worker actif (PWA)' : 'service worker inactif', 'HTTPS est requis pour installer l’application.');
    add(local, 'role', true, 'info', session.write ? 'administrateur (écriture)' : 'lecture seule');
    last = { t: new Date().toISOString(), serveur: server, session: local };
    const bad = [...server, ...local].filter(i => !i.ok && i.level !== 'info'), err = bad.filter(i => i.level === 'error').length;
    q('#sc').innerHTML = err ? `<span class="err">${err} problème(s) bloquant(s)</span>` : bad.length ? `<span class="warn">${bad.length} point(s) à surveiller</span>` : '<span class="ok">Tout est en ordre</span>';
    paint(q('#ds'), server.map(line).join('')); paint(q('#dn'), local.map(line).join('')); busy = false; q('#dr').disabled = false;
  }
  q('#dr').onclick = run; q('#dc').onclick = () => last && copy(JSON.stringify(last, null, 1), 'Rapport copié (aucun jeton).'); run();
  return { update() { }, destroy() { } };
}
