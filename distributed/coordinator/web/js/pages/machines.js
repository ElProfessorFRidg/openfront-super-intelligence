/* Machines : parc complet avec jauges en direct, tendance de charge de la session, actions et ajout d'un ordinateur. */
import { api, state, session } from '../api.js';
import { h, raw, esc, icon, paint, toast, favs, ago } from '../util.js';
import { machineCard, empty } from './shared.js';
import { spark } from '../charts.js';
import { pcState, PC_STATES } from '../labels.js';
import { menu } from '../ui.js';
import { addMachine, createTask, workerControl } from '../operator.js';
import { drawOverview, hwPanel } from './fleet.js';

const ui = { f: 'all' };
const AS = { task: 'activé · tous les utilisateurs, dès le démarrage de Windows', user: 'activé · ce compte Windows seulement', none: 'désactivé' };
export function autostartText(w) {
  const a = w.autostart || {}, want = w.autostart_want ? ` · en attente : ${w.autostart_want === 'on' ? 'activation' : 'désactivation'} (appliquée dès que le PC est en ligne)` : '';
  const m = AS[a.mode] || (a.mode === 'unsupported' ? 'non pris en charge ici (' + (a.detail || '') + ')' : a.mode === 'error' ? 'erreur : ' + (a.detail || 'inconnue') : 'inconnu (agent trop ancien : mettez à jour le paquet worker)');
  return m + want;
}
export function pcMenu(anchor, id) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return;
  const items = [{ label: 'Détails de la machine', icon: 'server', run: () => openMachine(id) }, { label: 'Moteur : statut, installer, réparer…', icon: 'cog', run: () => openRuntime(id) }];
  if (session.write) items.push({ label: 'Créer une tâche pour ce PC', icon: 'plus', run: () => createTask(id).catch(e => toast(e.message, 'err')) }, { label: w.paused ? 'Reprendre' : 'Mettre en pause', icon: w.paused ? 'play' : 'pause', run: () => workerControl(w.paused ? 'pc-resume' : 'pc-pause', id) },
    { label: 'Mode et performances…', icon: 'bolt', run: () => perfDialog(id) }, { label: 'Console à distance…', icon: 'cog', run: () => consoleDialog(id) }, w.online && !w.stopping ? { label: 'Redémarrer le worker', icon: 'play', run: () => workerControl('pc-restart', id) } : null, ...(['task', 'user'].includes(w.autostart?.mode) ? [{ label: 'Désactiver le démarrage automatique', icon: 'cog', run: () => workerControl('pc-as-off', id) }] : ['none', 'error'].includes(w.autostart?.mode) ? [{ label: 'Activer le démarrage automatique', icon: 'cog', run: () => workerControl('pc-as-on', id) }] : []), w.autostart_want ? { label: 'Annuler la demande de démarrage auto', icon: 'cog', run: () => workerControl('pc-as-cancel', id) } : null, w.online && !w.stopping ? { label: 'Arrêter le worker', icon: 'stop', danger: true, run: () => workerControl('pc-stop', id) } : null, { label: 'Mettre à jour le worker', icon: 'refresh', run: () => agentUpdate(id) }, { label: 'Renommer…', icon: 'cog', run: () => workerControl('pc-rename', id) }, { label: w.canary ? 'Désactiver le mode canari' : 'Activer le mode canari', icon: 'bolt', run: () => workerControl(w.canary ? 'pc-canary-off' : 'pc-canary-on', id) }, { label: 'Révoquer', icon: 'trash', danger: true, run: () => workerControl('pc-revoke', id) });
  menu(anchor, items);
}
export async function openMachine(id) {
  const { drawer } = await import('../ui.js'), w = state.status.workers.find(x => x.id === id); if (!w) return;
  const hw = w.hw || {}, hist = state.history;
  const d = drawer({ title: w.name, sub: id, badges: `<span class="badge">${esc(PC_STATES[pcState(w)])}</span>`, body: String(h`${machineCard(w, { full: true })}<div class="card"><div class="card-h"><h3>Matériel détecté</h3></div><dl class="facts"><dt>Système</dt><dd>${hw.os || '—'} ${hw.arch || ''}</dd><dt>Processeur</dt><dd>${hw.cpu_model || '—'}</dd><dt>Cœurs</dt><dd>${hw.cores ?? '—'} logiques${hw.physical_cores ? ' · ' + hw.physical_cores + ' physiques' : ''}</dd><dt>Mémoire</dt><dd>${hw.ram_gb ?? '—'} Go</dd><dt>GPU</dt><dd>${(hw.gpus || []).map(g => g.name + ' (' + g.vram_gb + ' Go)').join(', ') || 'aucun'}</dd><dt>PyTorch</dt><dd>${hw.torch_version || (hw.torch === false ? 'absent' : '—')}${hw.cuda ? ' · CUDA' : ''}</dd><dt>Moteur</dt><dd>${hw.engine ? 'détecté' : 'absent : ' + (hw.engine_error || '')}</dd><dt>Disque libre</dt><dd>${hw.disk_free_gb ?? '—'} Go</dd></dl></div>
    <div class="card"><div class="card-h"><h3>Démarrage automatique</h3></div><p class="sub">${esc(autostartText(w))}</p></div>
    <div class="card"><div class="card-h"><h3>Limites locales</h3></div><pre class="json">${JSON.stringify(w.limits || {}, null, 2)}</pre></div><div class="card" data-hwh hidden></div>`) });
  d.el.addEventListener('click', e => { const rb = e.target.closest('[data-act=rt]'); if (rb) openRuntime(rb.dataset.id) });
  const hw_el = d.el.querySelector('[data-hwh]'); if (hw_el) hwPanel(hw_el, id, 24);
}
/* ---------- moteur (runtime) : statut reel rapporte par la machine, installation / reparation a distance, journal en direct ---------- */
const RT_LABEL = { pending: ['En attente de la machine', 'warn'], sent: ['Transmise à la machine', 'warn'], running: ['Installation en cours', 'warn'], done: ['Terminée', 'ok'], degraded: ['Terminée avec réserve', 'warn'], failed: ['Échec', 'err'], refused: ['Refusée par la machine', 'err'], expired: ['Expirée (machine muette)', 'err'], cancelled: ['Annulée', ''] };
const RT_STEPS = [['venv', 'Python'], ['pip', 'PyTorch'], ['node', 'Node'], ['engine', 'Moteur'], ['npm', 'Dépendances']];
export async function runtimeInstall(id, { variant = '', repair = false } = {}) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return false;
  const { confirmDialog } = await import('../ui.js');
  const text = (repair ? 'Le worker vérifie chaque étape du runtime et refait seulement celles qui sont défectueuses (sinon tout est réinstallé), puis lance un test réel.' : 'Le worker installe le runtime dans son dossier : Python isolé, PyTorch ' + (variant || 'adapté au pilote NVIDIA (automatique)') + ', Node et le moteur OpenFront (plusieurs Go possibles avec CUDA), puis lance un test réel.')
    + ' Refusé si une tâche tourne : mettez d’abord le PC en pause. Pendant l’installation le PC ne prend aucune tâche ; en cas de succès le worker redémarre pour utiliser le nouveau runtime.';
  if (!(await confirmDialog({ title: (repair ? 'Réparer le moteur · ' : 'Installer le moteur · ') + w.name, text, ok: repair ? 'Réparer' : 'Installer' }))) return false;
  try { const r = await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '/install', { variant, repair }); toast(r.message || 'Demande envoyée. Le résultat réel (GPU utilisé ou non, retour du worker) s’affichera ici et dans les alertes.', 'ok'); return true } catch (e) { toast(e.message, 'err'); return false }
}
function rtSystem(s) {
  if (!s) return h`<p class="sub">Aucun statut système reçu de cette machine : agent antérieur à 1.8 (mettez à jour le worker).</p>`;
  const r = s.runtime || {}, a = s.autostart || {};
  return h`<dl class="facts"><dt>Runtime</dt><dd>${r.present ? 'installé' : 'absent'}${r.variant ? ' · ' + r.variant : ''}${r.torch ? ' · torch ' + r.torch : ''}${r.cuda ? ' · CUDA disponible' : r.present ? ' · CUDA indisponible' : ''}</dd>
    <dt>Test réel</dt><dd>${r.smoke_ok === true ? 'OK' : r.smoke_ok === false ? 'en échec' : 'non effectué'}${(r.smoke || []).length ? ' · ' + r.smoke.map(c => c.name + (c.ok ? ' ✓' : ' ✗')).join(', ') : ''}${r.installed ? ' · ' + r.installed : ''}</dd>
    <dt>Moteur OpenFront</dt><dd>${s.engine?.ok ? 'détecté' : 'absent' + (s.engine?.error ? ' : ' + s.engine.error : '')}</dd>
    <dt>GPU / pilote</dt><dd>${(s.gpus || []).map(g => g.name + (g.driver ? ' · pilote ' + g.driver : '')).join(', ') || 'aucun GPU NVIDIA détecté'}</dd>
    <dt>Démarrage auto</dt><dd>${autostartText({ autostart: a })}</dd><dt>Lancement</dt><dd>${{ service: 'service', tache: 'tâche planifiée / unité système', console: 'console (lancement manuel)' }[s.launch] || 'inconnu'}</dd>
    ${launchInfo(s.launch_info)}<dt>Versions</dt><dd>agent ${s.agent || '—'}${s.exe ? ' · EXE ' + s.exe : ''}${s.python ? ' · Python ' + s.python : ''} · ${s.os || ''}</dd><dt>Rapporté</dt><dd>${ago(s.t)}</dd></dl>`;
}
function launchInfo(li) {
  if (!li || !Object.keys(li).length) return '';
  const l = li.last || {}, warn = li.per_user_install && li.other_accounts > 0;
  return h`<dt>Compte / session</dt><dd>${li.user || '?'} · session ${li.session ?? '?'} · ${li.admin ? 'administrateur' : 'utilisateur standard'}</dd>
    <dt>Dernier lancement</dt><dd>${l.t ? l.t + ' · ' + (l.how || '?') + ' · ' + (l.user || '?') + ' (session ' + (l.session ?? '?') + ')' : 'non enregistré'}</dd>
    <dt>Autres comptes</dt><dd class="${warn ? 'warn' : ''}">${li.other_accounts ?? '?'} autre(s) compte(s) sur ce PC${li.other_accounts_with_ofsi ? ' (' + li.other_accounts_with_ofsi + ' avec OFSI)' : ''}${warn ? ' : installation propre à un seul compte, le worker ne démarre pas quand un autre compte ouvre sa session' : ''}</dd>
    <dt>Démarrage pour tous</dt><dd>${(li.machine_wide || []).join(', ') || 'aucun mécanisme commun à tous les comptes'}</dd>`;
}
function rtJob(j) {
  if (!j) return h`<p class="sub">Aucune installation demandée depuis le tableau de bord.</p>`;
  const [lb, k] = RT_LABEL[j.status] || [j.status, ''], si = RT_STEPS.findIndex(x => x[0] === j.step), res = j.result || {};
  return h`<div class="row" style="gap:8px;flex-wrap:wrap;align-items:center"><span class="badge ${k}" data-rt-status="${j.status}">${lb}</span><span class="sub">${j.repair ? 'réparation' : 'installation'} · ${j.variant || 'variante automatique'} · demandée ${ago(j.created)}${j.note ? ' · ' + j.note : ''}</span></div>
    <div class="row" style="gap:4px;flex-wrap:wrap;margin:8px 0">${RT_STEPS.map(([s, l], i) => h`<span class="badge ${j.status === 'done' || j.status === 'degraded' || i < si ? 'ok' : i === si ? (j.status === 'running' ? 'info' : 'err') : ''}">${l}</span>`)}</div>
    ${j.warning ? h`<div class="card" style="border-color:var(--warn)" data-rt-warning><b class="warn">À traiter</b><p style="margin:4px 0 0;overflow-wrap:anywhere">${j.warning}</p></div>` : ''}
    ${j.error ? h`<div class="card" style="border-color:var(--err)"><b class="err">Erreur</b><pre class="json" style="white-space:pre-wrap">${j.error}</pre></div>` : ''}
    ${res.smoke ? h`<p class="sub">Test réel : ${res.smoke.ok ? 'OK' : 'en échec'} — ${(res.smoke.checks || []).map(c => c.name + (c.ok ? ' ✓' : ' ✗ ' + (c.detail || ''))).join(' · ')}</p>` : ''}
    <div class="sub">Journal (${j.lines_total || 0} lignes reçues, ${(j.log || []).length} affichées)</div><pre class="json" data-rtlog style="max-height:360px;white-space:pre-wrap">${(j.log || []).join('\n') || '—'}</pre>`;
}
let rtOpen = null;                                   // un seul tiroir moteur a la fois (clic relaye par plusieurs ecouteurs)
export async function openRuntime(id) {
  if (rtOpen) return rtOpen;
  const { drawer } = await import('../ui.js'), w = state.status.workers.find(x => x.id === id); if (!w || rtOpen) return rtOpen;
  const d = rtOpen = drawer({ title: 'Moteur · ' + w.name, sub: id, body: '<div class="card sk" style="height:200px"></div>' });
  let timer = null, alive = true; d.onClose = () => { alive = false; clearTimeout(timer); rtOpen = null };
  async function load() {
    let V; try { V = await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '?lines=300') } catch (e) { d.body.innerHTML = String(h`<p class="err">${e.message}</p>`); return }
    if (!alive) return; const j = V.job, act = j && ['pending', 'sent', 'running'].includes(j.status), pre = d.body.querySelector('[data-rtlog]'), stick = !pre || pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
    const had = d.el.contains(document.activeElement);
    d.body.innerHTML = String(h`<div class="card"><div class="card-h"><h3>Statut rapporté par la machine</h3></div>${rtSystem(V.system)}</div><div class="card"><div class="card-h"><h3>Installation / réparation</h3></div>${rtJob(j)}</div>
      ${V.history.length ? h`<div class="card"><div class="card-h"><h3>Précédentes</h3></div>${V.history.map(x => h`<div class="sub">${ago(x.created)} · ${(RT_LABEL[x.status] || [x.status])[0]} · ${x.variant || 'auto'}${x.error ? ' · ' + x.error.slice(0, 120) : ''}${x.warning ? ' · ' + x.warning.slice(0, 120) : ''}</div>`)}</div>` : ''}`);
    const p2 = d.body.querySelector('[data-rtlog]'); if (p2 && stick) p2.scrollTop = p2.scrollHeight;
    const foot = String(h`<div class="row admin-only" style="gap:8px;flex-wrap:wrap;width:100%;align-items:center">${act ? (j.status !== 'running' ? h`<button class="btn" data-rtc>Annuler la demande</button>` : h`<span class="sub">Installation en cours sur la machine (actualisé toutes les ~2,5 s)</span>`) : h`<label class="sub">Variante <select data-rtv><option value="">automatique (pilote NVIDIA)</option>${V.variants.map(v => h`<option value="${v}">${v}</option>`)}</select></label><button class="btn" data-rti="1">Réparer</button><button class="btn pri" data-rti="0">Installer le moteur</button>`}</div>`);
    if (foot !== d.footer.dataset.html) { d.footer.innerHTML = foot; d.footer.dataset.html = foot }
    if (had && !d.el.contains(document.activeElement)) d.el.querySelector('[data-close]').focus({ preventScroll: true });     // re-rendu : Echap doit toujours fermer le tiroir
    d.footer.querySelectorAll('[data-rti]').forEach(b => b.onclick = async () => { if (await runtimeInstall(id, { variant: d.footer.querySelector('[data-rtv]').value, repair: b.dataset.rti === '1' })) load() });
    const c = d.footer.querySelector('[data-rtc]'); if (c) c.onclick = async () => { try { await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '/cancel', {}); toast('Demande annulée.', 'ok'); load() } catch (e) { toast(e.message, 'err') } };
    clearTimeout(timer); if (alive && act) timer = setTimeout(load, 2500);
  }
  load(); return d;
}
const AU_STATE = { a_jour: ['À jour', 'ok'], en_attente: ['Mise à jour prévue', 'warn'], en_cours: ['Mise à jour en cours', 'warn'], redemarrage: ['Redémarrage…', 'warn'], abandon: ['Échec répété : voir Interventions', 'err'] };
export async function agentUpdate(id) {
  try { const r = await api('/api/v1/x/agent/update', { worker: id }); toast(r.message || 'Mise à jour demandée.', 'ok') } catch (e) { toast(e.message, 'err') }
}
async function drawAgent(el) {
  let A; try { A = await api('/api/v1/x/agent') } catch { el.hidden = true; return }
  el.hidden = false; const late = A.workers.filter(w => w.state !== 'a_jour');
  paint(el, h`<div class="card-h"><h3>Mises à jour du worker</h3><span class="sub">${A.latest.agent ? raw(h`dernier agent publié : <b>${A.latest.agent}</b> (version signée <span class="mono">${(A.latest.version || '').slice(0, 12)}</span>)`.s) : 'aucune version approuvée ne contient d’agent'}</span></div>
    <div class="row" style="gap:16px;flex-wrap:wrap;align-items:center"><label class="admin-only"><input type="checkbox" id="auauto" ${A.auto ? raw('checked') : ''}> Mise à jour automatique</label>
    <span class="sub">${late.length ? late.length + ' machine(s) à mettre à jour' : 'toutes les machines sont à jour'} · agent ≥ ${A.rules.command_min_agent} : directement ; plus ancien : via une tâche réservée · jamais pendant un calcul · ${A.rules.max_tries} essais max, retour arrière automatique</span></div>
    ${late.length ? h`<div class="tbl-wrap" style="margin-top:8px"><table class="t"><tbody>${late.map(w => h`<tr><td><div class="nm">${w.name}</div><div class="sub">agent ${w.agent || 'inconnu'} · ${w.online ? 'en ligne' : 'hors ligne'} · ${w.via === 'tache' ? 'par tâche' : 'par commande'}${w.tries?.n ? ' · essai ' + w.tries.n + '/' + A.rules.max_tries : ''}</div></td><td><span class="${AU_STATE[w.state]?.[1] || ''}">${AU_STATE[w.state]?.[0] || w.state}</span>${w.task ? h`<div class="sub"><a href="#/taches/${encodeURIComponent(w.task)}">voir la tâche</a></div>` : ''}</td><td style="text-align:right"><button class="btn sm admin-only" data-au="${w.id}">Mettre à jour maintenant</button></td></tr>`)}</tbody></table></div>` : ''}`.s);
  if (!session.write) el.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
  const cb = el.querySelector('#auauto'); if (cb) cb.onchange = async () => { try { await api('/api/v1/x/agent/settings', { auto: cb.checked }); toast('Mise à jour automatique ' + (cb.checked ? 'activée' : 'désactivée') + '.', 'ok') } catch (e) { toast(e.message, 'err'); cb.checked = !cb.checked } };
  el.onclick = e => { const b = e.target.closest('[data-au]'); if (b) agentUpdate(b.dataset.au).then(() => drawAgent(el)) };
}
const fr = x => (Math.round((x || 0) * 10) / 10).toLocaleString('fr-FR');
export function mount(root) {
  root.innerHTML = `<div class="bar-tools"><div class="seg" id="mf" role="group" aria-label="Filtre">${[['all', 'Toutes'], ['fav', 'Favoris'], ['on', 'En ligne'], ['busy', 'Occupées'], ['off', 'Hors ligne']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}</button>`).join('')}</div><span class="sp"></span><span class="sub" id="gt" aria-live="polite"></span><button class="btn pri admin-only" id="am">${icon('plus').s}Ajouter un ordinateur</button></div><section id="ov" class="card" hidden aria-label="Vue d’ensemble des machines"></section><div id="au" class="card" hidden></div><div id="tr" class="card" hidden></div><div class="fleet" id="fl"></div>`;
  const q = s => root.querySelector(s); if (!session.write) q('#am').hidden = true;
  function draw() {
    const S = state.status; if (!S) { q('#fl').innerHTML = '<div class="card sk" style="height:220px"></div>'.repeat(3); return }
    const fv = favs('machines'), W = S.workers.filter(w => ui.f === 'all' || (ui.f === 'fav' && fv.has(w.id)) || (ui.f === 'on' && w.online) || (ui.f === 'busy' && w.task) || (ui.f === 'off' && !w.online));
    W.sort((a, b) => fv.has(b.id) - fv.has(a.id));
    const G = S.games; const gt = q('#gt'); if (gt) gt.textContent = G ? `Parties : ${fr(G.gph)}/h (15 min : ${fr(G.gph15)}/h) · aujourd’hui ${G.today} · ${G.running || 0} en parallèle` : '';
    paint(q('#fl'), W.length ? W.map(w => machineCard(w, { full: true })).join('') : empty(S.workers.length ? 'Aucune machine pour ce filtre.' : 'Aucune machine enrôlée pour le moment.', 'server', session.write ? '<button class="btn pri" data-act="add">Ajouter un ordinateur</button>' : ''));
    const tr = q('#tr'), series = state.history.map(x => x.load); tr.hidden = series.length < 3;
    if (!tr.hidden) paint(tr, `<div class="card-h"><h3>Charge moyenne du parc</h3><span class="sub">depuis l’ouverture de cette page (${state.history.length} mesures)</span></div><div style="height:50px">${spark(series, { w: 600, h: 50 })}</div>`);
  }
  q('#mf').onclick = e => { const b = e.target.closest('button[data-f]'); if (!b) return; ui.f = b.dataset.f; q('#mf').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); draw() };
  q('#am').onclick = addMachine; root.addEventListener('click', e => { if (e.target.closest('[data-act=add]')) addMachine(); const rb = e.target.closest('[data-act=rt]'); if (rb) openRuntime(rb.dataset.id) });
  draw(); drawAgent(q('#au')); drawOverview(q('#ov'), openMachine); let lastAu = Date.now(), lastOv = Date.now();
  return { update(w) { if (['status', 'delta', 'refresh'].includes(w)) { draw(); if (Date.now() - lastAu > 15000) { lastAu = Date.now(); drawAgent(q('#au')) } if (w === 'refresh' || Date.now() - lastOv > 10000) { lastOv = Date.now(); drawOverview(q('#ov'), openMachine) } } }, destroy() { } };
}

/* ---------- mode et performances (ext_perf) : le tableau de bord choisit, le PC applique et rapporte son profil EFFECTIF ---------- */
const PERF_P = { eco: 'Éco (¼ des cœurs, sans GPU)', balanced: 'Équilibré (tous les cœurs moins 2, GPU)', high: 'Élevé (tous les cœurs physiques, GPU)', extreme: 'Extrême (tous les threads, machine dédiée)', night: 'Nuit / jour (élevé la nuit, éco le jour)', custom: 'Personnalisé (valeurs ci-dessous)' };
export async function perfDialog(id) {
  const { dialog } = await import('../ui.js');
  let V; try { V = await api('/api/v1/x/perf/' + encodeURIComponent(id)) } catch (e) { toast(e.message, 'err'); return }
  const cur = { ...(V.reported || {}), ...(V.want || {}) }, e = V.effective || {}, val = k => cur[k] ?? '';
  const opt = (k, v, l) => `<option value="${esc(v)}" ${String(cur[k] ?? '') === String(v) ? 'selected' : ''}>${esc(l)}</option>`;
  const d = dialog({ title: 'Mode et performances · ' + V.name, wide: true, body: `<form id="pf">
    ${V.supported ? '' : `<p class="warn">Agent ${esc(V.agent || '?')} : le réglage à distance demande l’agent 2.5 (mise à jour automatique en cours, ou relancer OFSI-Setup).</p>`}
    <div class="card" style="margin-bottom:12px"><b>Ce que fait le PC maintenant</b><p class="sub">${e.profile ? `Profil effectif <b>${esc(e.profile)}</b>${e.requested && e.requested !== e.profile ? ' (demandé : ' + esc(e.requested) + ')' : ''} · ${esc(e.cores ?? '?')} cœurs · RAM ${e.max_ram_gb ? esc(e.max_ram_gb) + ' Go' : 'sans plafond'} · GPU ${e.use_gpu ? 'oui' : 'non'} · ${esc(e.slots ?? 1)} emplacement(s)` : 'non rapporté (PC hors ligne ou agent ancien)'}</p>
      ${(e.reasons || []).length ? `<p class="sub">${e.reduced ? '<span class="warn">Réduit par le PC</span> : ' : ''}${(e.reasons || []).map(esc).join(' · ')}</p>` : ''}
      ${V.want ? `<p class="sub warn">Réglage envoyé, en attente d’application par le PC.</p>` : ''}</div>
    <div class="ff"><label class="f">Mode<select name="profile"><option value="">Par défaut du PC (historique)</option>${Object.entries(PERF_P).map(([k, l]) => opt('profile', k, l)).join('')}</select></label>
      <label class="f">Emplacements (tâches en parallèle)<input name="slots" type="number" min="1" max="8" value="${esc(val('slots'))}" placeholder="1"></label>
      <label class="f">Cœurs maximum<input name="max_cores" type="number" min="1" max="512" value="${esc(val('max_cores'))}" placeholder="selon le mode"></label>
      <label class="f">RAM maximum (Go)<input name="max_ram_gb" type="number" min="0.5" max="4096" step="0.5" value="${esc(val('max_ram_gb'))}" placeholder="selon le mode"></label>
      <label class="f">Durée maximale d’une tâche (h)<input name="max_task_hours" type="number" min="0.1" max="720" step="0.5" value="${esc(val('max_task_hours'))}"></label>
      <label class="f">Plage de nuit (mode Nuit)<input name="night_hours" placeholder="22-7" value="${esc(val('night_hours'))}"></label>
      <label class="f" style="align-content:end"><span><input name="use_gpu" type="checkbox" ${cur.use_gpu !== false ? 'checked' : ''}> Autoriser le GPU</span></label>
      <label class="f" style="align-content:end"><span><input name="extreme_optin" type="checkbox" ${cur.extreme_optin ? 'checked' : ''}> Autoriser le mode Extrême (PC dédié)</span></label>
      <label class="f" style="align-content:end"><span><input name="logs" type="checkbox" ${cur.logs ? 'checked' : ''}> Journaux sur le disque du PC (désactivés par défaut : rien n’est écrit)</span></label></div>
    <p class="sub">Le PC applique sans redémarrer. Ses garde-fous (batterie, température, utilisateur actif, RAM libre) peuvent seulement <b>réduire</b> le mode choisi ; la raison s’affiche ci-dessus.</p>
    <p id="ps" role="status"></p><footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px">${V.want ? '<button class="btn" type="button" data-cancel>Annuler la demande</button>' : ''}<button class="btn" type="button" data-x>Retour</button><button class="btn pri" type="submit">Appliquer au PC</button></footer></form>` });
  const f = d.el.querySelector('#pf'); f.querySelector('[data-x]').onclick = d.close;
  const c = f.querySelector('[data-cancel]'); if (c) c.onclick = async () => { try { await api('/api/v1/x/perf/' + encodeURIComponent(id) + '/cancel', {}); toast('Demande annulée.', 'ok'); d.close() } catch (er) { toast(er.message, 'err') } };
  f.onsubmit = async ev => {
    ev.preventDefault(); const fd = new FormData(f), b = { profile: fd.get('profile') || null, use_gpu: fd.has('use_gpu'), extreme_optin: fd.has('extreme_optin'), logs: fd.has('logs'), night_hours: (fd.get('night_hours') || '').trim() || null };
    for (const n of ['slots', 'max_cores', 'max_ram_gb', 'max_task_hours']) b[n] = fd.get(n) ? Number(fd.get(n)) : null;
    const st = f.querySelector('#ps');
    try { const r = await api('/api/v1/x/perf/' + encodeURIComponent(id), b); toast(r.message || 'Réglage envoyé.', 'ok'); d.close() } catch (er) { st.textContent = er.message; st.className = 'err' }
  };
}

/* ---------- console a distance (ext_rcmd) : seulement si le PC l'a autorisee LOCALEMENT (OFSI-Setup remote-commands on) ---------- */
/** Copie dans le presse-papiers depuis le gestionnaire de clic ; repli : selection du texte (Ctrl C) si l'API est refusee. Retour visible « Copié ». */
export function copyWithFeedback(btn, text) {
  const done = (ok, msg) => { const old = btn.dataset.label || btn.textContent; btn.dataset.label = old; btn.textContent = msg; btn.classList.toggle('ok', ok); setTimeout(() => { if (btn.isConnected) { btn.textContent = old; btn.classList.remove('ok') } }, 1600) };
  const fallback = () => {
    const ta = document.createElement('textarea'); ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0';
    (btn.closest('dialog,.dlg,.drawer') || document.body).append(ta); ta.focus(); ta.select(); let ok = false;
    try { ok = document.execCommand('copy') } catch { ok = false }
    ta.remove();
    if (ok) { done(true, 'Copié'); return }
    const show = document.createElement('textarea'); show.value = text; show.className = 'mono'; show.rows = 6; show.style.width = '100%'; show.setAttribute('aria-label', 'Texte à copier (Ctrl C)');
    btn.closest('.card,.row')?.after(show); show.focus(); show.select(); done(false, 'Sélectionné : Ctrl C');
  };
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(() => done(true, 'Copié'), fallback); else fallback();
}
export async function consoleDialog(id) {
  const { dialog } = await import('../ui.js');
  let V; try { V = await api('/api/v1/x/rcmd/' + encodeURIComponent(id)) } catch (e) { toast(e.message, 'err'); return }
  const KL = { powershell: 'PowerShell', cmd: 'cmd', sh: 'sh', python: 'Python' };
  const hist = v => (v.history || []).map(c => `<div class="card" style="padding:8px" data-rcid="${esc(c.id)}"><div class="row" style="justify-content:space-between;gap:6px;flex-wrap:wrap"><div class="sub">${esc(new Date(c.t * 1000).toLocaleString('fr-FR'))} · ${esc(c.kind)} · <b>${esc(c.status)}</b>${c.exit_code != null ? ' · code ' + esc(c.exit_code) : ''}${c.seconds != null ? ' · ' + esc(c.seconds) + ' s' : ''}</div><div class="row rc-copy" style="gap:4px">${[['cmd', 'Copier la commande'], ['out', 'Copier le résultat'], ['both', 'Copier les deux']].map(([k, l]) => `<button class="btn sm ghost" type="button" data-copy="${k}" data-rcid="${esc(c.id)}" data-k="rcc-${esc(c.id)}-${k}" ${k === 'out' && !c.output ? 'disabled title="Aucune sortie pour le moment"' : ''}>${l}</button>`).join('')}</div></div><pre class="json" style="white-space:pre-wrap;max-height:90px">${esc(c.code)}</pre>${c.output ? `<pre class="json" style="white-space:pre-wrap;max-height:260px">${esc(c.output)}</pre>` : ''}</div>`).join('') || '<p class="sub">Aucune commande envoyée.</p>';
  /* copie : texte brut, horodaté, une commande ou tout l'historique (ordre chronologique) */
  const fmtT = t => t ? new Date(t * 1000).toLocaleString('fr-FR') : '—';
  const block = (c, v) => [`=== Commande ${c.id} ===`, `Horodatage : ${fmtT(c.t)} (envoi)${c.done_t ? ' · fin ' + fmtT(c.done_t) : ''}`, `PC : ${v.name} (${v.worker})`, `Type : ${KL[c.kind] || c.kind}`,
    `Code de sortie : ${c.exit_code != null ? c.exit_code : '—'}${c.seconds != null ? ' · durée ' + c.seconds + ' s' : ''}`, `Statut : ${c.status}`, '--- Commande ---', c.code || '', '--- Sortie ---', c.output || '(aucune sortie)', ''].join('\n');
  const d = dialog({ title: 'Console à distance · ' + V.name, wide: true, body: `
    ${V.locked ? `<p class="err">Interdite par un verrou local sur ce PC (<code>OFSI-Setup remote-commands never</code>) : impossible de l’activer à distance.</p>`
      : !V.enabled ? (V.remote_enable_available ? `<form id="en" class="card" style="padding:10px"><b>Activer la console sur ce PC depuis l’interface</b><p class="sub">Protégé par deux sécurités du serveur : l’interrupteur <code>OFSI_RCMD_ENABLE</code> et le code secret <code>OFSI_RCMD_PIN</code> (Coolify → variables de l’application). 5 codes faux = blocage 15 min.</p><div class="row" style="gap:8px"><input name="pin" type="password" autocomplete="off" placeholder="Code secret" required style="max-width:220px"><button class="btn pri" type="submit">Activer</button></div><p id="es" role="status"></p></form>`
        : `<p class="warn">Désactivée sur ce PC. Pour l’activer depuis l’interface, définir <code>OFSI_RCMD_ENABLE=1</code> et <code>OFSI_RCMD_PIN</code> dans Coolify ; ou sur le PC : <code>OFSI-Setup remote-commands on</code>.</p>`)
      : `<p class="ok">Console activée sur ce PC. <button class="btn sm" type="button" data-off>Désactiver</button></p>`}
    ${V.pending ? `<p class="sub warn">${V.pending.on ? 'Activation' : 'Désactivation'} envoyée, en attente du PC.</p>` : ''}
    ${!V.supported ? `<p class="warn">Agent ${esc(V.agent || '?')} : la console demande l’agent 2.7 (mise à jour automatique).</p>` : ''}
    <form id="rc"><div class="ff"><label class="f">Type<select name="kind">${V.kinds.map(k => `<option value="${k}">${{ powershell: 'PowerShell', cmd: 'Invite de commandes (cmd)', sh: 'Shell (Linux)', python: 'Python du runtime' }[k] || k}</option>`).join('')}</select></label>
      <label class="f">Durée max (s)<input name="timeout" type="number" min="1" max="900" value="120"></label></div>
      <label class="f">Commande<textarea name="code" rows="5" class="mono" placeholder="Get-Process | Sort-Object CPU -Descending | Select-Object -First 10" required></textarea></label>
      <p class="sub">Exécutée avec les droits du compte Windows qui fait tourner le worker. Tout est tracé dans le journal du serveur et du PC.</p>
      <p id="rs" role="status"></p><footer style="display:flex;justify-content:flex-end;gap:8px;margin-top:10px"><button class="btn" type="button" data-x>Fermer</button><button class="btn pri" type="submit" ${V.enabled && V.supported ? '' : 'disabled'}>Exécuter sur le PC</button></footer></form>
    <div class="row" style="justify-content:space-between;align-items:center;margin-top:14px;gap:8px;flex-wrap:wrap"><h3>Historique</h3><button class="btn sm" type="button" data-copy="all" data-k="rcc-all">Copier tout l’historique</button></div><div id="rh">${hist(V)}</div>` });
  const f = d.el.querySelector('#rc'); f.querySelector('[data-x]').onclick = d.close; let alive = true, timer = null; d.onClose = () => { alive = false; clearTimeout(timer) };
  let cur = V;
  const poll = async () => { if (!alive) return; let busy = false; try { const v = await api('/api/v1/x/rcmd/' + encodeURIComponent(id)); cur = v; busy = (v.history || []).some(c => ['pending', 'sent', 'running'].includes(c.status)); paint(d.el.querySelector('#rh'), hist(v)) } catch { } timer = setTimeout(poll, busy ? 800 : 2500) };   /* commande en cours : sortie partielle suivie de pres */
  d.el.addEventListener('click', ev => {
    const b = ev.target.closest('button[data-copy]'); if (!b || b.disabled) return;
    const k = b.dataset.copy, c = (cur.history || []).find(x => x.id === b.dataset.rcid);
    const text = k === 'all' ? [...(cur.history || [])].reverse().map(x => block(x, cur)).join('\n') : !c ? '' : k === 'cmd' ? c.code : k === 'out' ? (c.output || '') : block(c, cur);
    if (!text) { toast('Rien à copier.', 'err'); return }
    copyWithFeedback(b, text);
  });
  f.onsubmit = async ev => { ev.preventDefault(); const st = f.querySelector('#rs');
    try { const r = await api('/api/v1/x/rcmd/' + encodeURIComponent(id), { kind: f.kind.value, code: f.code.value, timeout: Number(f.timeout.value) }); st.textContent = r.message; st.className = 'ok'; poll() } catch (e) { st.textContent = e.message; st.className = 'err' } };
  const en = d.el.querySelector('#en'); if (en) en.onsubmit = async ev => { ev.preventDefault(); const st = en.querySelector('#es');
    try { const r = await api('/api/v1/x/rcmd/' + encodeURIComponent(id) + '/enable', { on: true, pin: en.pin.value }); st.textContent = r.message; st.className = 'ok'; en.pin.value = '' } catch (e) { st.textContent = e.message; st.className = 'err' } };
  const off = d.el.querySelector('[data-off]'); if (off) off.onclick = async () => { try { const r = await api('/api/v1/x/rcmd/' + encodeURIComponent(id) + '/enable', { on: false }); toast(r.message, 'ok') } catch (e) { toast(e.message, 'err') } };
  poll();
}
