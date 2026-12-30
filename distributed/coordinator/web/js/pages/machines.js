/* Machines : liste (tuiles sur iPhone, lignes avec jauges sur PC), fiche à onglets, moteur, mises à jour du worker, machines révoquées, ajout d'un ordinateur.
   Une seule vue par machine : l'ancienne « Vue d'ensemble » est retirée, ses mesures (échecs 24 h, quarantaine) vivent dans l'onglet Performances de la fiche. */
import { api, state, session, subscribe } from '../api.js';
import { esc, icon, glyph, paint, clearPaint, toast, favs, ago, dur, num, plural, star, copy } from '../util.js';
import { machineCard, empty, runtimeState, autostartShort, gamesLine, sensorsLine, perfLine } from './shared.js';
import { spark, gauge } from '../charts.js';
import { pcState, pcWord, PC_GLYPH, eventInfo } from '../labels.js';
import { menu, drawer, dialog, closeAll } from '../ui.js';
import { ask, createTask, workerControl, connectCode, refreshAll } from '../operator.js';
import { fetchOverview, drawOverview, hwPanel } from './fleet.js';

const ui = { f: 'all' };
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
const wOf = id => (state.status?.workers || []).find(x => x.id === id);
const ctl = (id, body) => api('/api/v1/workers/' + encodeURIComponent(id) + '/control', body);
const stepOf = t => t?.progress?.total ? t.progress.step + '/' + t.progress.total : '';
const taskText = w => w.task ? (w.task.name || 'La tâche') + (stepOf(w.task) ? ' (' + stepOf(w.task) + ')' : '') : '';
const layerOpen = () => !!document.querySelector('.drawer, .dlg, .menu');
const desk = () => matchMedia('(min-width: 900px)').matches;
const AS = { task: 'Tous les utilisateurs, dès le démarrage de Windows', user: 'Ce compte Windows seulement', none: 'Désactivé' };
const AS_ON = m => m === 'task' || m === 'user';
let AGENT = null;                                    // dernier état des mises à jour du worker (/x/agent), partagé liste et fiche
const AU_STATE = { a_jour: ['À jour', 'ok'], en_attente: ['Mise à jour prévue', 'warn'], en_cours: ['Mise à jour en cours', 'warn'], redemarrage: ['Redémarrage…', 'warn'], abandon: ['Échec répété', 'err'] };

export function autostartText(w) {
  const a = w.autostart || {}, want = w.autostart_want ? ` · en attente : ${w.autostart_want === 'on' ? 'activation' : 'désactivation'}` : '';
  const m = AS[a.mode] || (a.mode === 'unsupported' ? 'Non pris en charge ici' + (a.detail ? ' (' + a.detail + ')' : '') : a.mode === 'error' ? 'Erreur : ' + (a.detail || 'inconnue') : 'Non rapporté');
  return m + want;
}

/* ---------- pause et reprise : sans confirmation si la machine est libre, avec la conséquence si elle est occupée (T4) ---------- */
export async function toggleReceive(id) {
  const w = wOf(id); if (!w) return;
  try {
    if (w.paused) { await ctl(id, { action: 'resume' }); toast(w.name + ' reprend les tâches.', 'ok'); refreshAll(); return }
    if (w.task && !(await ask({ title: 'Mettre ' + w.name + ' en pause', text: taskText(w) + ' s’arrête à son prochain point de reprise, puis retourne en file.', ok: 'Mettre en pause' }))) return;
    await ctl(id, { action: 'pause' }); toast(w.name + ' est en pause.', 'ok', { label: 'Annuler', run: async () => { try { await ctl(id, { action: 'resume' }); toast(w.name + ' reprend les tâches.', 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } } }); refreshAll();
  } catch (e) { toast(e.message, 'err') }
}

/* ---------- menu « … » ---------- */
const enginePresent = w => { const r = w.system?.runtime; return r ? !!r.present : !!w.hw?.engine };
/* Moteur absent ou en échec : la même lecture que la fiche machine (données rapportées par la machine), utilisée aussi par l'Accueil pour proposer « Réparer le moteur ». */
export const engineBroken = w => { const st = runtimeState(w); return !st.active && (!enginePresent(w) || st.k === 'err') };
export function engineLabel(w) { const st = runtimeState(w); return st.active ? 'Suivre l’installation' : !enginePresent(w) ? 'Installer le moteur' : st.k === 'ok' || !w.system?.runtime ? 'Réinstaller le moteur' : 'Réparer le moteur' }
export function pcMenu(anchor, id) {
  const w = wOf(id); if (!w) return;
  const inFiche = !!anchor.closest('.drawer'), W = session.write, items = [];
  if (!inFiche) items.push({ label: 'Détails de la machine', icon: 'server', run: () => openMachine(id) });
  if (W) {
    const st = runtimeState(w);
    items.push({ label: engineLabel(w), icon: 'tool', run: () => st.active ? openRuntime(id) : repairRuntime(id) },
      { label: 'Créer une tâche pour cette machine', icon: 'plus', run: () => createTask(id).catch(e => toast(e.message, 'err')) },
      { label: w.paused ? 'Reprendre' : 'Mettre en pause', icon: w.paused ? 'play' : 'pause', run: () => toggleReceive(id) },
      { label: 'Mode et performances', icon: 'sliders', run: () => perfDialog(id) },
      { label: 'Console à distance', icon: 'logs', run: () => consoleDialog(id) },
      w.online && !w.stopping ? { label: 'Redémarrer le worker', icon: 'refresh', run: () => workerControl('pc-restart', id) } : null,
      { label: 'Mettre à jour le worker', icon: 'down', run: () => agentUpdate(id) },
      { label: 'Renommer…', icon: 'edit', run: () => workerControl('pc-rename', id) },
      { label: w.canary ? 'Ne plus recevoir les versions en essai' : 'Recevoir les versions en essai', icon: 'branch', run: () => workerControl(w.canary ? 'pc-canary-off' : 'pc-canary-on', id) });
  }
  items.push({ label: 'Copier le lien', icon: 'link', run: () => copy(location.origin + '/#/machines?m=' + encodeURIComponent(id), 'Lien copié.') });
  menu(anchor, items);
}

/* ---------- ligne de moteur : bandeau de la liste (problème ou installation seulement) ---------- */
const problemEngine = w => { const st = runtimeState(w); return st.active || st.k === 'err' || st.k === 'warn' };
function engineStrip(w) {
  if (!problemEngine(w)) return '';
  const st = runtimeState(w), r = w.system?.runtime, fixable = r || st.active, lm = { service: 'service', tache: 'tâche planifiée / unité', console: 'console' }[w.system?.launch] || '';
  return `<div class="rt-lines mc-rt" data-rt="${esc(w.id)}"><div class="mc-rt-top"><span class="dim">Moteur :</span> <span class="mc-rt-s ${st.k}" data-rt-state>${esc(st.label)}</span>
    ${fixable ? `<button class="btn sm ${st.active ? '' : 'pri'} admin-only" data-act="${st.active ? 'rt' : 'rt-fix'}" data-id="${esc(w.id)}" data-k="rt-${esc(w.id)}">${esc(st.active ? 'Suivre l’installation' : r?.present ? 'Réparer' : 'Installer le moteur')}</button>` : ''}</div>
    ${st.detail && !(st.active && w.online === false) ? `<div class="sub mono mc-rt-d">${esc(st.detail.slice(0, 160))}</div>` : ''}
    <div class="sub">Démarrage auto : ${esc(autostartShort(w))}${lm ? ' · lancé en ' + esc(lm) : ''}</div></div>`;
}

/* ---------- tuile (iPhone) et ligne avec jauges (PC) ---------- */
const nameBtn = w => `<button type="button" class="nm mc-name" data-act="mc-open" data-id="${esc(w.id)}" data-k="mo-${esc(w.id)}">${esc(w.name)}</button>`;
function tileOf(w) {
  let s = String(machineCard(w)).replace(/<span class="nm">[^<]*<\/span>/, nameBtn(w)); const strip = engineStrip(w);
  return strip ? s.replace('<article class="card pc"', '<article class="card pc has-rt"').replace(/<\/article>\s*$/, strip + '</article>') : s;
}
const liveOf = w => {
  const hw = w.hw || {}, lv = w.live || {}, gpu = hw.gpus?.[0], tot = hw.ram_gb, used = tot && lv.ram_avail_gb != null ? 1 - lv.ram_avail_gb / tot : null;
  const gu = Array.isArray(lv.gpu_util) ? lv.gpu_util[0] : null, vf = Array.isArray(lv.vram_free_gb) ? lv.vram_free_gb[0] : null, vt = gpu?.vram_gb;
  return { hw, lv, gpu, tot, used, gu, vf, vt };
};
function gaugesOf(w, all = false) {
  if (!w.online) return '';
  const { lv, gpu, tot, used, gu, vf, vt } = liveOf(w), cpu = lv.cpu_pct != null ? lv.cpu_pct / 100 : lv.load1 == null ? null : (w.hw?.cores ? Math.min(1, lv.load1 / w.hw.cores) : null);
  return [gauge('Processeur', cpu, cpu == null ? '' : Math.round(cpu * 100) + ' %'), gauge('Mémoire', used, used == null ? '' : num(tot * used) + ' / ' + num(tot) + ' Go'),
    gpu ? gauge('GPU', gu == null ? null : gu / 100, gu == null ? '' : Math.round(gu) + ' %') : '',
    all && gpu && vt ? gauge('VRAM', vf == null ? null : 1 - vf / vt, vf == null ? '' : num(vt - vf) + ' / ' + num(vt) + ' Go') : '',
    all && lv.disk_free_gb != null ? gauge('Disque', lv.disk_free_gb < 5 ? .95 : .3, num(lv.disk_free_gb) + ' Go libres', { warn: .9, err: .94 }) : ''].join('');
}
const reasonOf = w => w.task ? `<button class="mc-task" data-act="task" data-id="${esc(w.task.id)}" data-k="tl-${esc(w.id)}">${esc(w.task.name || w.task.id)}${stepOf(w.task) ? ` <span class="mono">${esc(stepOf(w.task))}</span>` : ''}</button>`
  : !w.online ? 'Vue ' + esc(ago(w.last_seen)) : w.paused ? '' : esc(w.idle_reason || 'aucune tâche compatible');
function rowOf(w) {
  const st = pcState(w), fam = st === 'offline' ? '' : st === 'paused' || st === 'stopping' ? 'w-warn' : st === 'busy' || st === 'partial' ? '' : 'w-ac', on = w.online && !w.paused && !w.stopping;
  return `<article class="card pc mc-row" data-machine="${esc(w.id)}" data-state="${st}">
    <div class="mc-id"><span class="stw ${fam}">${glyph(PC_GLYPH[st]).s}${esc(pcWord(w))}</span><h3>${nameBtn(w)}</h3><div class="why">${reasonOf(w)}</div></div>
    <div class="mc-gauges">${gaugesOf(w)}</div>
    <div class="mc-games">${sensorsLine(w)}${gamesLine(w)}</div>
    <div class="mc-acts">${w.online ? `<button class="sw admin-only ${on ? 'on' : ''}" role="switch" aria-checked="${on}" data-act="pc-sw" data-id="${esc(w.id)}" data-on="${on ? 1 : 0}" data-k="sw-${esc(w.id)}" aria-label="Recevoir des tâches : ${esc(w.name)}" ${w.stopping ? 'disabled' : ''}><span class="sw-k"></span></button>` : ''}${star('machines', w.id)}<button class="btn ghost sm ic" data-act="pc-menu" data-id="${esc(w.id)}" data-k="m-${esc(w.id)}" aria-label="Actions pour ${esc(w.name)}" aria-haspopup="menu">${icon('more')}</button></div>
    ${engineStrip(w)}</article>`;
}
const RANK = { offline: 0, stopping: 0, paused: 1, busy: 2, partial: 2, free: 3 };

/* ---------- mises à jour du worker (#au) ---------- */
export async function agentUpdate(id) {
  try { const r = await api('/api/v1/x/agent/update', { worker: id }); toast(r.message || 'Mise à jour demandée.', 'ok') } catch (e) { toast(e.message, 'err') }
}
async function loadAgent() { try { AGENT = await api('/api/v1/x/agent') } catch { AGENT = null } return AGENT }
async function drawAgent(el) {
  const A = await loadAgent(); if (!A) { el.hidden = true; return }
  el.hidden = false; const late = A.workers.filter(w => w.state !== 'a_jour');
  paint(el, `<div class="card-h"><h3>Mises à jour du worker</h3><span class="sub">${late.length ? plural(late.length, 'machine') + ' à mettre à jour' : 'Tout est à jour'}</span></div>
    ${late.map((w, i) => `<div class="mc-late"><div class="mc-late-t"><b>${esc(w.name)}</b><span class="sub">Agent ${esc(w.agent || 'inconnu')}${A.latest.agent && A.latest.agent !== w.agent ? ' · mise à jour ' + esc(A.latest.agent) + ' disponible' : ''}${w.online ? '' : ' · hors ligne'}${w.tries?.n ? ' · essai ' + w.tries.n + '/' + A.rules.max_tries : ''}</span>${w.state !== 'en_attente' ? `<span class="sub ${AU_STATE[w.state]?.[1] || ''}">${esc(AU_STATE[w.state]?.[0] || w.state)}${w.task ? ` · <a href="#/taches/${encodeURIComponent(w.task)}">voir la tâche</a>` : ''}</span>` : ''}</div><button class="btn ${i ? '' : 'pri'} admin-only" data-au="${esc(w.id)}" data-k="au-${esc(w.id)}">${icon('down').s}Mettre à jour</button></div>`).join('')}
    <div class="sw-line mc-auto"><span class="mc-sl"><b>Mise à jour automatique</b></span><button class="sw admin-only ${A.auto ? 'on' : ''}" id="auauto" role="switch" aria-checked="${!!A.auto}" aria-label="Mise à jour automatique" data-k="auauto"><span class="sw-k"></span></button></div>`);
  if (!session.write) el.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
}
async function setAuto(btn) {
  const want = btn.getAttribute('aria-checked') !== 'true';
  try { await api('/api/v1/x/agent/settings', { auto: want }); toast('Mise à jour automatique ' + (want ? 'activée' : 'désactivée') + '.', 'ok'); if (AGENT) AGENT.auto = want; btn.setAttribute('aria-checked', want); btn.classList.toggle('on', want) } catch (e) { toast(e.message, 'err') }
}

/* ---------- révoquées (lecture, réautoriser) ---------- */
function revokedHtml() {
  const R = state.status?.revoked_workers || []; if (!R.length) return '';
  return `<div class="sec-h"><h2>Révoquées</h2></div><div class="card mc-rev">${R.map(w => `<div class="mc-late"><div class="mc-late-t"><b>${esc(w.name)}</b><span class="sub">Révoquée${w.last_seen ? ' · vue ' + esc(ago(w.last_seen)) : ''}${w.enroll_label ? ' · jeton « ' + esc(w.enroll_label) + ' »' : ''}</span></div><button class="btn admin-only" data-act="wallow" data-id="${esc(w.id)}" data-k="wa-${esc(w.id)}">Réautoriser</button></div>`).join('')}</div>`;
}
async function allow(id) {
  try { await api('/api/v1/workers/' + encodeURIComponent(id) + '/control', { action: 'allow' }); toast('Machine réautorisée.', 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') }
}

/* ---------- ajout d'un ordinateur : 2 étapes, nom proposé en grisé, rien d'obligatoire ---------- */
let pendingN = 0;   // ordinateurs dont le code est créé mais pas encore connectés : comptés dans le nom proposé (pas deux « Ordinateur 5 »)
export function addComputer() {
  const n = (state.status?.workers?.length || 0) + pendingN + 1, proposed = 'Ordinateur ' + n;
  const d = dialog({ title: 'Ajouter un ordinateur', body: `<p class="sub mc-step-n">Étape 1 sur 2</p><form id="en" class="mc-form"><label class="f">Nom de l’ordinateur<input name="label" maxlength="80" placeholder="${esc(proposed)}" autocomplete="off" enterkeyhint="done"></label><p class="err" data-st role="alert" hidden></p></form>`,
    footer: `<button class="btn" type="button" data-x>Fermer</button><button class="btn pri" type="submit" form="en">Créer le code</button>` });
  d.el.querySelector('[data-x]').onclick = d.close; const f = d.el.querySelector('#en'), st = f.querySelector('[data-st]');
  f.onsubmit = async e => {
    e.preventDefault(); const b = d.el.querySelector('button[type=submit]'); b.disabled = true; st.hidden = true; const label = f.label.value.trim() || proposed;
    try { const r = await api('/api/v1/enroll-tokens', { label }); pendingN++; d.close(); showCode(r.enroll_token, label); refreshAll() } catch (x) { st.textContent = x.message; st.hidden = false; b.disabled = false }
  };
}
/* Feuille du code : étape 2 de l'ajout ; `step` à faux pour « Afficher » un jeton existant (Accès et jetons). */
export function showCode(token, label, step = true) {
  const c = state.console || {}, url = c.public_url || location.origin, code = connectCode(url, token, c.signing_pubkey || '', c.releases_url || ''), canShare = typeof navigator.share === 'function';
  const d = dialog({ title: step ? 'Ajouter un ordinateur' : 'Code de connexion', body: `<p class="sub mc-step-n">${step ? 'Étape 2 sur 2 · ' : ''}${esc(label || '')}</p>
    <label class="f">Code de connexion<textarea readonly id="ec" rows="3" class="mc-code">${esc(code)}</textarea></label>
    <p>Sur l’ordinateur, lancez OFSI-Setup puis collez ce code.</p>
    ${c.releases_url ? `<a class="cr-row mc-dl" href="${esc(c.releases_url)}" target="_blank" rel="noopener"><span class="cr-i">${icon('down').s}</span><span>OFSI-Setup pour Windows</span>${icon('chev', 'chev').s}</a>` : ''}
    <p class="sub">Ce code contient un jeton d’ajout : à transmettre comme un mot de passe.</p>
    <details><summary>Autres façons de brancher</summary><div class="mc-adv"><button class="btn sm" type="button" id="cn">${icon('copy').s}Copier le nom d’EXE</button><label class="f">Adresse du coordinateur<input readonly value="${esc(url)}" onfocus="this.select()"></label><label class="f">Jeton d’ajout<input readonly value="${esc(token)}" onfocus="this.select()"></label><pre class="json">OFSI-Setup setup --code ${esc(code)} --yes\nOFSI-Worker start</pre></div></details>`,
    footer: `${canShare ? `<button class="btn" type="button" id="cs">${icon('arrow').s}Envoyer au PC</button>` : ''}<button class="btn" type="button" id="cc">${icon('copy').s}Copier</button><button class="btn pri" type="button" data-x>${icon('check').s}Terminé</button>` });
  d.el.querySelector('#cc').onclick = () => copy(code, 'Code copié.'); d.el.querySelector('#cn').onclick = () => copy('OFSI-Setup_' + code + '.exe', 'Nom d’EXE copié.');
  d.el.querySelector('[data-x]').onclick = d.close; const s = d.el.querySelector('#cs'); if (s) s.onclick = () => navigator.share({ title: 'Code OFSI', text: code }).catch(() => { });
}

/* ---------- liste ---------- */
const fr = x => (Math.round((x || 0) * 10) / 10).toLocaleString('fr-FR');
export function mount(root, params) {
  root.innerHTML = `<button class="card cr-row mc-add admin-only" id="am" type="button"><span class="cr-i ac">${icon('plus').s}</span><span>Ajouter un ordinateur</span>${icon('chev', 'chev').s}</button>
    <section id="au" class="card mc-au" hidden aria-label="Mises à jour du worker"></section>
    <div class="mc-bar"><div class="seg-scroll"><div class="seg" id="mf" role="group" aria-label="Filtre"></div></div><span class="sub" id="gt" aria-live="polite"></span></div>
    <div class="fleet mc-fleet" id="fl"></div><div id="pd"></div><div id="rv"></div><div id="tr" class="card" hidden></div>`;
  const q = s => root.querySelector(s); if (!session.write) q('#am').hidden = true;
  let wasDesk = desk(), defer = 0, pending = [];
  /* Ordinateurs dont le code est créé mais qui ne se sont pas encore connectés : sans cette liste, « Ajouter un ordinateur » ne laisse aucune trace dans Machines. */
  async function loadPending() {
    if (!session.write || !navigator.onLine) return;
    try { const T = await api('/api/v1/enroll-tokens'); pending = (Array.isArray(T) ? T : []).filter(t => !t.revoked && !t.machines && t.token); pendingN = pending.length } catch { return }
    if (!layerOpen()) drawPending();
  }
  function drawPending() {
    paint(q('#pd'), pending.length ? `<div class="sec-h"><h2>En attente de connexion</h2></div><div class="card mc-rev">${pending.map(t => `<div class="mc-late"><div class="mc-late-t"><b>${esc(t.label || 'Sans nom')}</b><span class="sub">Code créé ${esc(ago(t.created))}</span></div><button class="btn admin-only" data-act="pend" data-tok="${esc(t.token)}" data-name="${esc(t.label || '')}" data-k="pd-${esc(t.id)}">Afficher le code</button></div>`).join('')}</div>` : '');
  }
  function counts(W, fv) { return { all: W.length, fav: W.filter(w => fv.has(w.id)).length, on: W.filter(w => w.online).length, busy: W.filter(w => w.task).length, off: W.filter(w => !w.online).length } }
  function draw() {
    const S = state.status; if (!S) { q('#fl').innerHTML = '<div class="card sk mc-sk"></div>'.repeat(3); return }
    if (layerOpen()) { clearTimeout(defer); defer = setTimeout(draw, 700); return }       // pas de redessin ni de réordonnancement pendant qu'une fiche, un menu ou une feuille est ouvert
    const fv = favs('machines'), C = counts(S.workers, fv);
    q('#mf').innerHTML = [['all', 'Toutes'], ['on', 'En ligne'], ['busy', 'Occupées'], ['off', 'Hors ligne'], ['fav', 'Favoris']].map(([k, l]) => `<button data-f="${k}" aria-pressed="${k === ui.f}">${l}<span class="n">${C[k]}</span></button>`).join('');
    const W = S.workers.filter(w => ui.f === 'all' || (ui.f === 'fav' && fv.has(w.id)) || (ui.f === 'on' && w.online) || (ui.f === 'busy' && w.task) || (ui.f === 'off' && !w.online));
    W.sort((a, b) => fv.has(b.id) - fv.has(a.id) || RANK[pcState(a)] - RANK[pcState(b)]);
    const G = S.games, gt = q('#gt'); gt.textContent = G ? `Parties : ${fr(G.gph)}/h (15 min : ${fr(G.gph15)}/h) · aujourd’hui ${G.today} · ${G.running || 0} en parallèle` : '';
    paint(q('#fl'), W.length ? W.map(w => desk() ? rowOf(w) : tileOf(w)).join('') : empty(S.workers.length ? 'Aucune machine pour ce filtre.' : 'Aucun ordinateur', 'server', session.write && !S.workers.length ? '<button class="btn pri" data-act="add">Ajouter un ordinateur</button>' : ''));
    if (!session.write) root.querySelectorAll('.admin-only').forEach(b => b.hidden = true);
    drawPending(); paint(q('#rv'), revokedHtml()); if (!session.write) q('#rv').querySelectorAll('.admin-only').forEach(b => b.hidden = true);
    const tr = q('#tr'), series = state.history.map(x => x.load); tr.hidden = series.length < 3;
    if (!tr.hidden) paint(tr, `<div class="card-h"><h3>Charge du parc</h3><span class="sub">depuis l’ouverture de cette page</span></div><div class="mc-spark">${spark(series, { w: 600, h: 50 })}</div>`);
  }
  q('#mf').onclick = e => { const b = e.target.closest('button[data-f]'); if (!b) return; ui.f = b.dataset.f; draw(); q('#mf button[aria-pressed=true]')?.scrollIntoView?.({ inline: 'nearest', block: 'nearest' }) };
  q('#am').onclick = addComputer;
  root.addEventListener('click', e => {                                                         // l'interrupteur de la tuile : sans confirmation si libre (app.js confirme toujours : on le devance)
    const sw = e.target.closest('[data-act=pc-sw]'); if (sw) { e.stopPropagation(); e.preventDefault(); toggleReceive(sw.dataset.id); return }
  }, true);
  root.addEventListener('click', e => {
    const t = e.target, a = t.closest('[data-act]'), au = t.closest('[data-au]'), sw = t.closest('#auauto');
    if (sw) { setAuto(sw); return } if (au) { agentUpdate(au.dataset.au).then(() => drawAgent(q('#au'))); return }
    if (a) { const k = a.dataset.act; if (k === 'add') addComputer(); else if (k === 'rt') openRuntime(a.dataset.id); else if (k === 'rt-fix') repairRuntime(a.dataset.id); else if (k === 'wallow') allow(a.dataset.id); else if (k === 'mc-open') openMachine(a.dataset.id); else if (k === 'pend') showCode(a.dataset.tok, a.dataset.name, false); return }
    if (t.closest('button, a, input, [role=switch]')) return;
    const card = t.closest('.pc[data-machine]'); if (card) openMachine(card.dataset.machine);
  });
  const mq = matchMedia('(min-width: 900px)'), onMq = () => { if (mq.matches !== wasDesk) { wasDesk = mq.matches; clearPaint(q('#fl')); draw() } }; mq.addEventListener('change', onMq);
  const onHash = () => { const m = new URLSearchParams(location.hash.split('?')[1] || '').get('m'); if (m && wOf(m)) openMachine(m) }; window.addEventListener('hashchange', onHash);
  draw(); drawAgent(q('#au')); loadPending(); let lastAu = Date.now(); if (params?.get?.('m')) setTimeout(onHash, 400);
  return { update(w) { if (['status', 'delta', 'refresh'].includes(w)) { draw(); if (w === 'refresh' || Date.now() - lastAu > 15000) { lastAu = Date.now(); drawAgent(q('#au')); loadPending() } } }, destroy() { clearTimeout(defer); mq.removeEventListener('change', onMq); window.removeEventListener('hashchange', onHash) } };
}

/* ---------- fiche machine (tiroir) : Résumé, Performances, Journal, Mises à jour ---------- */
let fiche = null;
const kv = rows => { const r = rows.filter(x => x[1] !== '' && x[1] != null && x[1] !== false); return r.length ? `<dl class="facts">${r.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>` : '' };
const swRow = (key, label, on, { sub = '', disabled = false } = {}) => `<div class="sw-line"><span class="mc-sl"><b>${esc(label)}</b>${sub ? `<small>${sub}</small>` : ''}</span><button class="sw ${on ? 'on' : ''}" role="switch" aria-checked="${on}" data-do="${key}" data-k="sw-${key}" aria-label="${esc(label)}" ${disabled || !session.write ? 'disabled' : ''}><span class="sw-k"></span></button></div>`;
const dangerRow = (key, label, ic) => `<button class="cr-row dng" data-do="${key}" data-k="dg-${key}"><span class="cr-i">${icon(ic).s}</span><span>${esc(label)}</span></button>`;
function engineCard(w) {
  const st = runtimeState(w), r = w.system?.runtime, unknown = !r && !st.active && !st.k, old = unknown && w.agent && parseFloat(w.agent) < 1.8;
  const word = st.active ? (w.runtime_job?.status === 'running' ? (w.online === false ? 'Installation interrompue' : 'Installation en cours') : 'Installation demandée') : unknown ? (w.hw?.engine ? 'Détecté' : 'Non rapporté') : st.k === 'ok' ? 'Présent' : cap(st.label.split(' (')[0]);
  const detail = st.active ? st.detail : old ? 'Agent trop ancien' : unknown ? '' : st.k === 'ok' ? st.label : st.detail || (st.label.includes('(') ? st.label : '');
  const g = st.active ? 'running' : st.k === 'ok' || (unknown && w.hw?.engine) ? 'done' : unknown ? 'pending' : 'warn';
  const act = st.active ? `<button class="btn" data-do="eng-follow" data-k="eng">Suivre l’installation</button>`
    : unknown ? (old ? `<button class="btn admin-only" data-do="agent-upd" data-k="eng">Mettre à jour</button>` : '')
    : st.k === 'ok' ? `<button class="btn ghost" data-do="eng-follow" data-k="eng">Détails</button>`
    : `<button class="btn pri admin-only" data-do="eng-fix" data-k="eng">${r?.present ? 'Réparer' : 'Installer le moteur'}</button>`;
  return `<section class="card mc-eng"><span class="mc-ei ${st.k}">${glyph(g).s}</span><div class="mc-et"><b>Moteur</b><span class="mc-es ${st.k}">${esc(word)}</span>${detail ? `<small class="mono">${esc(detail.slice(0, 160))}</small>` : ''}</div>${act}</section>`;
}
function heroCard(w, o) {
  const st = pcState(w), q = o?.quarantine_left_s;
  return `<section class="card mc-hero" data-st="${st}"><span class="mc-hi">${glyph(PC_GLYPH[st]).s}</span><div class="mc-ht"><strong>${esc(pcWord(w))}</strong><span class="mc-hs">${reasonOf(w)}</span></div></section>${q ? `<p class="mc-q warn">Mise à l’écart : encore ${esc(dur(q))} (déclenchement n° ${o.trips})</p>` : ''}`;
}
function resumeHtml(w, o) {
  const hw = w.hw || {}, S = w.system || {}, a = w.autostart || {}, as = a.mode, auto = AS_ON(as), canAs = ['task', 'user', 'none', 'error'].includes(as), on = w.online && !w.paused && !w.stopping;
  const gpus = (hw.gpus || []).map(g => g.name + (g.vram_gb ? ' ' + g.vram_gb + ' Go' : '')).join(', '), ag = AGENT?.workers?.find(x => x.id === w.id), lbl = ag ? AU_STATE[ag.state] : null;
  const asSub = w.autostart_want ? `Demande en attente : ${w.autostart_want === 'on' ? 'activation' : 'désactivation'} · <button class="mc-lk admin-only" data-do="as-cancel">Annuler la demande</button>` : esc(autostartText({ autostart: a }));
  return `${heroCard(w, o)}${engineCard(w)}${session.write ? '' : '<p class="sub mc-ro">Lecture seule</p>'}
    <section class="card mc-sws">${swRow('recv', 'Recevoir des tâches', on, { disabled: !w.online || w.stopping, sub: w.online ? '' : 'Hors ligne' })}${swRow('auto', 'Démarrage automatique', auto, { disabled: !canAs, sub: asSub })}${swRow('canary', 'Recevoir les versions en essai', !!w.canary)}</section>
    <section class="card"><div class="card-h"><h3>Matériel</h3></div>${kv([['Processeur', esc(hw.cpu_model || '')], ['Cœurs', hw.cores ? esc(hw.cores) + ' logiques' + (hw.physical_cores ? ' · ' + esc(hw.physical_cores) + ' physiques' : '') : ''], ['Mémoire', hw.ram_gb ? esc(hw.ram_gb) + ' Go' : ''], ['GPU', esc(gpus || 'Aucun')], ['Système', esc(((hw.os || '') + ' ' + (hw.arch || '')).trim())],
      ['PyTorch', hw.torch_version ? esc(hw.torch_version) + (hw.cuda ? ' · CUDA' : '') : hw.torch === false ? 'Absent' : ''], ['Disque libre', hw.disk_free_gb != null ? esc(hw.disk_free_gb) + ' Go' : w.live?.disk_free_gb != null ? esc(w.live.disk_free_gb) + ' Go' : ''],
      ['Lancement', esc({ service: 'Service', tache: 'Tâche planifiée / unité système', console: 'Console (lancement manuel)' }[S.launch] || '')]])}</section>
    <section class="card mc-agent"><div class="mc-agent-r"><span class="mc-sl"><b>Agent</b></span><span class="mc-agent-v"><span class="mono">${esc(w.agent || 'inconnu')}</span>${lbl ? ` · <span class="${lbl[1]}">${esc(lbl[0])}</span>` : ''}</span></div></section>
    ${session.write ? `<section class="mc-zone"><div class="sec-h"><h2>Zone dangereuse</h2></div><div class="card cr-list">${w.online && !w.stopping ? dangerRow('stop', 'Arrêter le worker de ' + w.name, 'stop') : ''}${dangerRow('revoke', 'Révoquer ' + w.name, 'trash')}</div></section>` : ''}`;
}
const limitsRows = l => [['Cœurs maximum', l.max_cores], ['RAM allouée', l.max_ram_gb != null ? l.max_ram_gb + ' Go' : ''], ['Durée maximale estimée', l.max_task_hours != null ? l.max_task_hours + ' h' : ''], ['GPU', l.use_gpu === false ? 'Interdit' : '']].map(([k, v]) => [k, v === '' || v == null ? '' : esc(v)]);
function perfHtml(w, o) {
  const mode = String(perfLine(w));
  return `<section class="card"><div class="card-h"><h3>En direct</h3>${session.write ? `<button class="btn sm admin-only" data-do="perf" data-k="perf">${icon('sliders').s}Mode et performances</button>` : ''}</div>
    ${w.online ? `<div class="mc-gauges mc-gauges-all">${gaugesOf(w, true)}</div>` : `<p class="sub">Hors ligne · vue ${esc(ago(w.last_seen))}</p>`}${mode}${sensorsLine(w)}${gamesLine(w)}
    ${kv([['Emplacements', w.slots > 1 ? (w.slots - w.free_slots) + '/' + w.slots : ''], ...limitsRows(w.limits || {})])}</section>`;
}
function updHtml(w) {
  const ag = AGENT?.workers?.find(x => x.id === w.id), lbl = ag ? AU_STATE[ag.state] : null, S = w.system || {}, late = ag && ag.state !== 'a_jour';
  return `<section class="card"><div class="card-h"><h3>Agent</h3></div>${kv([['Version', `<span class="mono">${esc(w.agent || 'inconnue')}</span>`], ['État', lbl ? `<span class="${lbl[1]}">${esc(lbl[0])}</span>` : ''], ['Dernier agent publié', AGENT?.latest?.agent ? `<span class="mono">${esc(AGENT.latest.agent)}</span>` : ''], ['EXE', S.exe ? `<span class="mono">${esc(S.exe)}</span>` : ''], ['Python', S.python ? esc(S.python) : ''], ['Rapporté', S.t ? esc(ago(S.t)) : '']])}
    ${session.write ? `<div class="mc-btns"><button class="btn ${late ? 'pri' : ''}" data-do="agent-upd" data-k="upd">${icon('down').s}Mettre à jour maintenant</button></div>` : ''}</section>
    ${AGENT ? `<section class="card">${swRow('auauto', 'Mise à jour automatique', !!AGENT.auto)}</section>` : ''}`;
}
export async function openMachine(id, tab0 = 'resume') {
  const w0 = wOf(id); if (!w0) return;
  if (fiche?.id === id) return fiche.d;
  closeAll();
  const d = drawer({ title: w0.name, sub: 'Machine', tabs: [['resume', 'Résumé'], ['perf', 'Performances'], ['log', 'Journal'], ['upd', 'Mises à jour']], body: '<div class="sk mc-sk"></div>' });
  d.el.classList.add('mc-drawer'); fiche = { id, d };
  let tab = 'resume', ov = new Map(), lastOv = Date.now(), stop = false, timer = 0, journal = null, lastStar = '';
  d.el.querySelector('[data-close]').insertAdjacentHTML('beforebegin', `<button class="btn ghost ic" data-act="pc-menu" data-id="${esc(id)}" data-k="fm-${esc(id)}" aria-label="Actions" aria-haspopup="menu">${icon('more').s}</button>`);
  const unsub = subscribe(what => { if (['status', 'delta', 'refresh', 'events'].includes(what)) { clearTimeout(timer); timer = setTimeout(render, 250); if (tab === 'log' && what === 'events') loadJournal() } });
  d.onClose = () => { stop = true; clearTimeout(timer); unsub(); if (fiche?.d === d) fiche = null };
  async function loadJournal() { try { const E = await api('/api/v1/events?latest=1&limit=500'); journal = E.filter(e => e.worker_id === id).slice(0, 40) } catch { journal = journal || [] } if (!stop && tab === 'log') render() }
  function head(w) {
    d.el.querySelector('h2').textContent = w.name; d.setSub('Machine' + (w.agent ? ' · agent ' + w.agent : ''));
    const s = star('machines', id).s; if (s !== lastStar) { lastStar = s; d.el.querySelector('header [data-act=fav]')?.remove(); d.el.querySelector('header [data-act=pc-menu]').insertAdjacentHTML('beforebegin', s) }
  }
  function render() {
    if (stop) return; const w = wOf(id);
    if (!w) { d.close(); return }                      // révoquée ou supprimée : la fiche se ferme, la liste se met à jour
    head(w);
    if (tab === 'resume') paint(d.body, resumeHtml(w, ov.get(id)));
    else if (tab === 'perf') { const el = d.body.querySelector('[data-live]'); if (el) paint(el, perfHtml(w, ov.get(id))); if (Date.now() - lastOv > 10000) { lastOv = Date.now(); const oe = d.body.querySelector('[data-ov]'); if (oe) drawOverview(oe, id) } }
    else if (tab === 'log') paint(d.body, journal == null ? '<div class="sk mc-sk"></div>' : journal.length ? `<section class="card mc-ev">${journal.map(e => { const [lb, ic, fam] = eventInfo(e), er = e.data?.error; return `<div class="mc-evr"><span class="mc-evi ${fam || ''}">${icon(ic).s}</span><div><b>${esc(lb)}</b><small>${esc(ago(e.t))}${er ? ' · ' + esc(String(er).slice(0, 140)) : ''}</small></div></div>` }).join('')}</section>` : empty('Aucun événement pour cette machine.', 'logs').s);
    else if (tab === 'upd') paint(d.body, updHtml(w));
  }
  function enter(t) {
    tab = t; clearPaint(d.body); d.body.innerHTML = '';
    if (t === 'perf') { d.body.innerHTML = '<div data-live></div><div class="card" data-ov hidden></div><div class="card" data-hw></div>'; hwPanel(d.body.querySelector('[data-hw]'), id, 24); drawOverview(d.body.querySelector('[data-ov]'), id) }
    if (t === 'log') { journal = null; loadJournal() }
    if (t === 'upd') loadAgent().then(() => !stop && render());
    render();
  }
  d.onTab(enter);
  fetchOverview().then(m => { ov = m; render() }); loadAgent().then(() => render());
  d.el.addEventListener('click', async e => {
    const b = e.target.closest('[data-do]'); if (!b || b.disabled) return; const k = b.dataset.do;
    if (k === 'recv') toggleReceive(id);
    else if (k === 'auto') workerControl(AS_ON((wOf(id)?.autostart || {}).mode) ? 'pc-as-off' : 'pc-as-on', id);
    else if (k === 'as-cancel') workerControl('pc-as-cancel', id);
    else if (k === 'canary') workerControl(wOf(id)?.canary ? 'pc-canary-off' : 'pc-canary-on', id);
    else if (k === 'eng-follow') openRuntime(id);
    else if (k === 'eng-fix') repairRuntime(id);
    else if (k === 'agent-upd') { await agentUpdate(id); loadAgent().then(() => render()) }
    else if (k === 'auauto') setAuto(b);
    else if (k === 'perf') perfDialog(id);
    else if (k === 'stop') workerControl('pc-stop', id);
    else if (k === 'revoke') workerControl('pc-revoke', id);
  });
  if (tab0 !== 'resume') { d.el.querySelector(`[data-tab="${tab0}"]`)?.click() }
  return d;
}

/* ---------- moteur (runtime) : statut rapporté par la machine, installation / réparation à distance, journal en direct ---------- */
const RT_LABEL = { pending: ['En attente de la machine', 'warn'], sent: ['Transmise à la machine', 'warn'], running: ['Installation en cours', 'warn'], done: ['Terminée', 'ok'], degraded: ['Terminée avec réserve', 'warn'], failed: ['Échec', 'err'], refused: ['Refusée par la machine', 'err'], expired: ['Expirée, machine muette', 'err'], cancelled: ['Annulée', ''] };
const RT_STEPS = [['venv', 'Python'], ['pip', 'PyTorch'], ['node', 'Node'], ['engine', 'Moteur'], ['npm', 'Dépendances']];
export async function runtimeInstall(id, { variant = '', repair = false, reinstall = false } = {}) {
  const w = wOf(id); if (!w) return false;
  const busy = !!w.task && !w.paused, verb = repair ? 'Réparer' : reinstall ? 'Réinstaller' : 'Installer';
  const text = (busy ? taskText(w) + ' est remise en file et reprendra depuis son point de reprise. ' : '') + w.name + ' ne prend aucune tâche pendant ' + (repair ? 'la réparation' : 'l’installation') + (repair ? '' : ' (plusieurs Go possibles)') + ', puis redémarre.';
  if (!(await ask({ title: verb + ' le moteur de ' + w.name, text, ok: busy ? 'Mettre en pause et ' + verb.toLowerCase() : verb }))) return false;
  try {
    if (busy) await ctl(id, { action: 'pause' });
    await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '/install', { variant, repair }); toast((busy ? w.name + ' est en pause. ' : '') + 'Demande envoyée à ' + w.name + '.', 'ok'); refreshAll(); return true;
  } catch (e) { toast(e.message, 'err'); return false }
}
export async function repairRuntime(id) {
  const w = wOf(id); if (!w) return false; const st = runtimeState(w), r = w.system?.runtime, present = enginePresent(w);
  const ok = await runtimeInstall(id, { repair: !!(r?.present && st.k !== 'ok'), reinstall: present && !(r?.present && st.k !== 'ok') }); if (ok) openRuntime(id); return ok;
}
function rtSystem(s) {
  if (!s) return '';
  const r = s.runtime || {}, a = s.autostart || {}, li = s.launch_info || {}, l = li.last || {}, warn = li.per_user_install && li.other_accounts > 0;
  return kv([['Moteur installé', esc(r.present ? 'Oui' : 'Non') + esc(r.variant ? ' · ' + r.variant : '') + esc(r.torch ? ' · torch ' + r.torch : '') + (r.present ? esc(r.cuda ? ' · CUDA disponible' : ' · CUDA indisponible') : '')],
    ['Test réel', r.smoke_ok === true ? 'OK' : r.smoke_ok === false ? 'En échec' : 'Non effectué'], ['Moteur OpenFront', esc(s.engine?.ok ? 'Détecté' : 'Absent' + (s.engine?.error ? ' : ' + s.engine.error : ''))],
    ['GPU et pilote', esc((s.gpus || []).map(g => g.name + (g.driver ? ' · pilote ' + g.driver : '')).join(', ') || 'Aucun GPU NVIDIA détecté')], ['Démarrage auto', esc(autostartText({ autostart: a }))],
    ['Lancement', esc({ service: 'Service', tache: 'Tâche planifiée / unité système', console: 'Console (lancement manuel)' }[s.launch] || '')],
    ['Compte et session', li.user ? esc(li.user + ' · session ' + (li.session ?? '?') + ' · ' + (li.admin ? 'administrateur' : 'utilisateur standard')) : ''],
    ['Dernier lancement', l.t ? esc(l.t + ' · ' + (l.how || '?') + ' · ' + (l.user || '?')) : ''],
    ['Autres comptes', li.other_accounts != null ? `<span class="${warn ? 'warn' : ''}">${esc(li.other_accounts)}${li.other_accounts_with_ofsi ? ' (' + esc(li.other_accounts_with_ofsi) + ' avec OFSI)' : ''}${warn ? ' : le worker ne démarre pas quand un autre compte ouvre sa session' : ''}</span>` : ''],
    ['Démarrage pour tous', (li.machine_wide || []).length ? esc(li.machine_wide.join(', ')) : ''], ['Rapporté', s.t ? esc(ago(s.t)) : '']]);
}
function rtJob(j) {
  if (!j) return '';
  const [lb, k] = RT_LABEL[j.status] || [j.status, ''], si = RT_STEPS.findIndex(x => x[0] === j.step), res = j.result || {}, finished = ['done', 'degraded'].includes(j.status);
  const step = ([s, l], i) => { const done = finished || i < si, run = i === si && j.status === 'running', bad = i === si && ['failed', 'refused', 'expired'].includes(j.status);
    return `<div class="mc-step ${done ? 'done' : run ? 'run' : bad ? 'bad' : ''}"><span class="mc-si">${glyph(done ? 'done' : run ? 'running' : bad ? 'failed' : 'queue').s}</span><b>${l}</b><small>${done ? 'Terminé' : run ? 'En cours' : bad ? 'Échec' : 'À venir'}</small></div>` };
  return `<section class="card"><div class="card-h"><h3>${j.repair ? 'Réparation' : 'Installation'}</h3><span class="badge ${k}" data-rt-status="${esc(j.status)}">${esc(lb)}</span></div>
    <p class="sub">${esc(j.variant || 'variante automatique')} · demandée ${esc(ago(j.created))}${j.note ? ' · ' + esc(j.note) : ''}</p>
    <div class="mc-steps">${RT_STEPS.map(step).join('')}</div>
    ${j.warning ? `<div class="mc-note warn" data-rt-warning>${esc(j.warning)}</div>` : ''}${j.error ? `<div class="mc-note err"><b>Erreur</b><pre class="json">${esc(j.error)}</pre></div>` : ''}
    ${res.smoke ? `<p class="sub">Test réel : ${res.smoke.ok ? 'OK' : 'en échec'} · ${esc((res.smoke.checks || []).map(c => c.name + (c.ok ? ' ✓' : ' ✗ ' + (c.detail || ''))).join(' · '))}</p>` : ''}
    <div class="mc-hw-t">Journal · ${j.lines_total || 0} lignes reçues</div><pre class="json mc-log" data-rtlog>${esc((j.log || []).join('\n') || 'Aucune ligne')}</pre></section>`;
}
let rtOpen = null;                                   // un seul tiroir moteur à la fois (clic relayé par plusieurs écouteurs)
export async function openRuntime(id) {
  if (rtOpen) return rtOpen;
  const w0 = wOf(id); if (!w0) return null;
  const d = rtOpen = drawer({ title: 'Moteur de ' + w0.name, sub: 'Moteur', body: '<div class="sk mc-sk"></div>' });
  let timer = null, alive = true; d.onClose = () => { alive = false; clearTimeout(timer); rtOpen = null };
  async function load() {
    let V; try { V = await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '?lines=300') } catch (e) { d.body.innerHTML = `<p class="err">${esc(e.message)}</p>`; return }
    if (!alive) return; const w = wOf(id) || w0, j = V.job, act = j && ['pending', 'sent', 'running'].includes(j.status), pre = d.body.querySelector('[data-rtlog]'), stick = !pre || pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
    const had = d.el.contains(document.activeElement), present = V.system?.runtime?.present, ok = runtimeState(w).k === 'ok';
    d.setSub(j ? (RT_LABEL[j.status]?.[0] || '') : 'Statut rapporté par la machine');
    d.body.innerHTML = `${rtJob(j)}<section class="card"><div class="card-h"><h3>Statut rapporté par la machine</h3></div>${rtSystem(V.system) || '<p class="sub">Aucun statut reçu : agent antérieur à 1.8, mise à jour du worker nécessaire.</p>'}</section>
      ${V.history.length ? `<section class="card"><div class="card-h"><h3>Précédentes</h3></div>${V.history.map(x => `<div class="sub mc-hist">${esc(ago(x.created))} · ${esc((RT_LABEL[x.status] || [x.status])[0])} · ${esc(x.variant || 'auto')}${x.error ? ' · ' + esc(x.error.slice(0, 120)) : ''}${x.warning ? ' · ' + esc(x.warning.slice(0, 120)) : ''}</div>`).join('')}</section>` : ''}`;
    const p2 = d.body.querySelector('[data-rtlog]'); if (p2 && stick) p2.scrollTop = p2.scrollHeight;
    const foot = session.write ? (act ? (j.status !== 'running' ? `<button class="btn" data-rtc>Annuler la demande</button>` : '<span class="sub">Installation en cours sur la machine</span>')
      : `<label class="mc-var">Variante<select data-rtv><option value="">Automatique (pilote NVIDIA)</option>${V.variants.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join('')}</select></label>${present && !ok ? '<button class="btn" data-rti="repair">Réparer</button>' : ''}<button class="btn pri" data-rti="${present && ok ? 'reinstall' : 'install'}">${present && ok ? 'Réinstaller le moteur' : 'Installer le moteur'}</button>`) : '';
    if (foot !== d.footer.dataset.html) { d.footer.innerHTML = foot; d.footer.dataset.html = foot }
    if (had && !d.el.contains(document.activeElement)) d.el.querySelector('[data-close]').focus({ preventScroll: true });
    d.footer.querySelectorAll('[data-rti]').forEach(b => b.onclick = async () => { const m = b.dataset.rti; if (await runtimeInstall(id, { variant: d.footer.querySelector('[data-rtv]').value, repair: m === 'repair', reinstall: m === 'reinstall' })) load() });
    const c = d.footer.querySelector('[data-rtc]'); if (c) c.onclick = async () => { try { await api('/api/v1/x/runtime/' + encodeURIComponent(id) + '/cancel', {}); toast('Demande annulée.', 'ok'); load() } catch (e) { toast(e.message, 'err') } };
    clearTimeout(timer); if (alive && act) timer = setTimeout(load, 2500);
  }
  load(); return d;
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
    <div class="card mc-pnow"><b>Ce que fait le PC maintenant</b><p class="sub">${e.profile ? `Profil effectif <b>${esc(e.profile)}</b>${e.requested && e.requested !== e.profile ? ' (demandé : ' + esc(e.requested) + ')' : ''} · ${esc(e.cores ?? '?')} cœurs · RAM ${e.max_ram_gb ? esc(e.max_ram_gb) + ' Go' : 'sans plafond'} · GPU ${e.use_gpu ? 'oui' : 'non'} · ${plural(e.slots ?? 1, 'emplacement')}` : 'non rapporté (PC hors ligne ou agent ancien)'}</p>
      ${(e.reasons || []).length ? `<p class="sub">${e.reduced ? '<span class="warn">Réduit par le PC</span> : ' : ''}${(e.reasons || []).map(esc).join(' · ')}</p>` : ''}
      ${V.want ? `<p class="sub warn">Réglage envoyé, en attente d’application par le PC.</p>` : ''}</div>
    <div class="ff"><label class="f">Mode<select name="profile"><option value="">Par défaut du PC (historique)</option>${Object.entries(PERF_P).map(([k, l]) => opt('profile', k, l)).join('')}</select></label>
      <label class="f">Emplacements (tâches en parallèle)<input name="slots" type="number" min="1" max="8" value="${esc(val('slots'))}" placeholder="1"></label>
      <label class="f">Cœurs maximum<input name="max_cores" type="number" min="1" max="512" value="${esc(val('max_cores'))}" placeholder="selon le mode"></label>
      <label class="f">RAM maximum (Go)<input name="max_ram_gb" type="number" min="0.5" max="4096" step="0.5" value="${esc(val('max_ram_gb'))}" placeholder="selon le mode"></label>
      <label class="f">Durée maximale d’une tâche (h)<input name="max_task_hours" type="number" min="0.1" max="720" step="0.5" value="${esc(val('max_task_hours'))}"></label>
      <label class="f">Plage de nuit (mode Nuit)<input name="night_hours" placeholder="22-7" value="${esc(val('night_hours'))}"></label>
      <label class="f mc-end"><span><input name="use_gpu" type="checkbox" ${cur.use_gpu !== false ? 'checked' : ''}> Autoriser le GPU</span></label>
      <label class="f mc-end"><span><input name="extreme_optin" type="checkbox" ${cur.extreme_optin ? 'checked' : ''}> Autoriser le mode Extrême (PC dédié)</span></label>
      <label class="f mc-end"><span><input name="logs" type="checkbox" ${cur.logs ? 'checked' : ''}> Journaux sur le disque du PC (désactivés par défaut : rien n’est écrit)</span></label></div>
    <p class="sub">Les garde-fous du PC (batterie, température, utilisateur actif, RAM libre) peuvent seulement réduire le mode choisi.</p>
    <p id="ps" role="status"></p><footer class="mc-foot">${V.want ? '<button class="btn" type="button" data-cancel>Annuler la demande</button>' : ''}<button class="btn" type="button" data-x>Fermer</button><button class="btn pri" type="submit">Appliquer au PC</button></footer></form>` });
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
    const show = document.createElement('textarea'); show.value = text; show.className = 'mono'; show.rows = 6;  show.setAttribute('aria-label', 'Texte à copier (Ctrl C)');
    btn.closest('.card,.row')?.after(show); show.focus(); show.select(); done(false, 'Sélectionné : Ctrl C');
  };
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(() => done(true, 'Copié'), fallback); else fallback();
}
export async function consoleDialog(id) {
  const { dialog } = await import('../ui.js');
  let V; try { V = await api('/api/v1/x/rcmd/' + encodeURIComponent(id)) } catch (e) { toast(e.message, 'err'); return }
  const KL = { powershell: 'PowerShell', cmd: 'cmd', sh: 'sh', python: 'Python' };
  const hist = v => (v.history || []).map(c => `<div class="card mc-rcc" data-rcid="${esc(c.id)}"><div class="row mc-rcr"><div class="sub">${esc(new Date(c.t * 1000).toLocaleString('fr-FR'))} · ${esc(c.kind)} · <b>${esc(c.status)}</b>${c.exit_code != null ? ' · code ' + esc(c.exit_code) : ''}${c.seconds != null ? ' · ' + esc(c.seconds) + ' s' : ''}</div><div class="row rc-copy u-gap4">${[['cmd', 'Copier la commande'], ['out', 'Copier le résultat'], ['both', 'Copier les deux']].map(([k, l]) => `<button class="btn sm ghost" type="button" data-copy="${k}" data-rcid="${esc(c.id)}" data-k="rcc-${esc(c.id)}-${k}" ${k === 'out' && !c.output ? 'disabled title="Aucune sortie pour le moment"' : ''}>${l}</button>`).join('')}</div></div><pre class="json mc-pre mc-pre-s">${esc(c.code)}</pre>${c.output ? `<pre class="json mc-pre">${esc(c.output)}</pre>` : ''}</div>`).join('') || '<p class="sub">Aucune commande envoyée.</p>';
  /* copie : texte brut, horodaté, une commande ou tout l'historique (ordre chronologique) */
  const fmtT = t => t ? new Date(t * 1000).toLocaleString('fr-FR') : 'Inconnue';
  const block = (c, v) => [`=== Commande ${c.id} ===`, `Horodatage : ${fmtT(c.t)} (envoi)${c.done_t ? ' · fin ' + fmtT(c.done_t) : ''}`, `PC : ${v.name} (${v.worker})`, `Type : ${KL[c.kind] || c.kind}`,
    `Code de sortie : ${c.exit_code != null ? c.exit_code : 'inconnu'}${c.seconds != null ? ' · durée ' + c.seconds + ' s' : ''}`, `Statut : ${c.status}`, '--- Commande ---', c.code || '', '--- Sortie ---', c.output || '(aucune sortie)', ''].join('\n');
  const d = dialog({ title: 'Console à distance · ' + V.name, wide: true, body: `
    ${V.locked ? `<p class="err">Interdite par un verrou local sur ce PC (<code>OFSI-Setup remote-commands never</code>) : impossible de l’activer à distance.</p>`
      : !V.enabled ? (V.remote_enable_available ? `<form id="en" class="card mc-rcc"><b>Activer la console sur ce PC depuis l’interface</b><p class="sub">Protégé par deux sécurités du serveur : l’interrupteur <code>OFSI_RCMD_ENABLE</code> et le code secret <code>OFSI_RCMD_PIN</code> (Coolify → variables de l’application). 5 codes faux = blocage 15 min.</p><div class="mc-pin"><input name="pin" type="password" autocomplete="off" placeholder="Code secret" required><button class="btn pri" type="submit">Activer</button></div><p id="es" role="status"></p></form>`
        : `<p class="warn">Désactivée sur ce PC. Pour l’activer depuis l’interface, définir <code>OFSI_RCMD_ENABLE=1</code> et <code>OFSI_RCMD_PIN</code> dans Coolify ; ou sur le PC : <code>OFSI-Setup remote-commands on</code>.</p>`)
      : `<p class="ok">Console activée sur ce PC. <button class="btn sm" type="button" data-off>Désactiver</button></p>`}
    ${V.pending ? `<p class="sub warn">${V.pending.on ? 'Activation' : 'Désactivation'} envoyée, en attente du PC.</p>` : ''}
    ${!V.supported ? `<p class="warn">Agent ${esc(V.agent || '?')} : la console demande l’agent 2.7 (mise à jour automatique).</p>` : ''}
    <form id="rc"><div class="ff"><label class="f">Type<select name="kind">${V.kinds.map(k => `<option value="${k}">${{ powershell: 'PowerShell', cmd: 'Invite de commandes (cmd)', sh: 'Shell (Linux)', python: 'Python du runtime' }[k] || k}</option>`).join('')}</select></label>
      <label class="f">Durée max (s)<input name="timeout" type="number" min="1" max="900" value="120"></label></div>
      <label class="f">Commande<textarea name="code" rows="5" class="mono" placeholder="Get-Process | Sort-Object CPU -Descending | Select-Object -First 10" required></textarea></label>
      <p class="sub">S’exécute avec les droits du compte qui fait tourner le worker ; tout est tracé.</p>
      <p id="rs" role="status"></p><footer class="mc-foot"><button class="btn" type="button" data-x>Fermer</button><button class="btn pri" type="submit" ${V.enabled && V.supported ? '' : 'disabled'}>Exécuter sur le PC</button></footer></form>
    <div class="mc-rch"><h3>Historique</h3><button class="btn sm" type="button" data-copy="all" data-k="rcc-all">Copier tout l’historique</button></div><div id="rh">${hist(V)}</div>` });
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
