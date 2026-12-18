/* Opérations d'administration : créer une tâche (scénarios valides, vérification des machines), attribuer / déplacer / copier, suspendre / annuler / priorité / version, contrôles de machine (pause, arrêt, limites, révocation).
   Mêmes endpoints et mêmes garde-fous que l'ancienne console ; aucune commande arbitraire. Les feuilles suivent le prototype : boutons dans le pied, valeurs par défaut en grisé, confirmations qui nomment la conséquence. */
import { api, session, state } from './api.js';
import { esc, toast, icon, LS, dur, copy } from './util.js';
import { dialog } from './ui.js';
import { DEVICES, DEVICE_MODES, PC_STATES, ACTIVE, STATUS, pcWord } from './labels.js';

const opt = (pairs, cur) => pairs.map(([k, l]) => `<option value="${esc(k)}"${String(k) === String(cur) ? ' selected' : ''}>${esc(l)}</option>`).join('');
export const refreshAll = () => window.dispatchEvent(new CustomEvent('ofsi:refresh'));
/* Envoi d'un formulaire de feuille : bouton principal désactivé pendant l'appel (anti double appui), erreur du serveur affichée près du bouton. */
async function run(statusEl, fn, dlg) {
  const btn = dlg.el.querySelector('footer button[type=submit], button[type=submit]'); if (btn) btn.disabled = true; statusEl.textContent = ''; statusEl.className = '';
  try { const msg = await fn(); dlg.close(); toast(msg, 'ok'); refreshAll() } catch (e) { statusEl.textContent = e.message; statusEl.className = 'err'; statusEl.scrollIntoView?.({ block: 'nearest' }) } finally { if (btn) btn.disabled = false }
}
/* Feuille à formulaire : le bouton principal vit dans le pied (toujours visible), il envoie le formulaire par l'attribut `form`. */
function formSheet({ title, body, ok = 'Enregistrer', id, no = 'Fermer', danger = false, cls = '', pinned = false }) {
  const btns = `${no === null ? '' : `<button class="btn" type="button" data-x>${esc(no)}</button>`}<button class="btn ${danger ? 'dng' : 'pri'}" type="submit"${pinned ? ` form="${id}"` : ''}>${esc(ok)}</button>`;
  const d = dialog({ title, body: `<form id="${id}" class="tk-fm">${body}<p class="tk-fs" data-st role="status"></p>${pinned ? '' : `<div class="tk-ft">${btns}</div>`}</form>`, footer: pinned ? btns : '' });
  if (cls) d.el.classList.add(cls); const x = d.el.querySelector('[data-x]'); if (x) x.onclick = d.close; const f = d.el.querySelector('#' + id);
  return { d, f, st: f.querySelector('[data-st]') };
}
/* Confirmation : dit ce qui va se passer ; le bouton de retour s'appelle « Garder » (jamais « Annuler », qui est aussi une action sur les tâches). */
export function ask({ title, text, ok = 'Confirmer', danger = false, no = 'Garder' }) {
  return new Promise(res => {
    const d = dialog({ title, body: `<p>${esc(text)}</p>`, footer: `<button class="btn" data-no>${esc(no)}</button><button class="btn ${danger ? 'dng' : 'pri'}" data-yes>${esc(ok)}</button>` });
    let done = false; const fin = v => { if (!done) { done = true; res(v); d.close() } };
    d.el.querySelector('[data-no]').onclick = () => fin(false); d.el.querySelector('[data-yes]').onclick = () => fin(true); d.onClose = () => { if (!done) { done = true; res(false) } };
    requestAnimationFrame(() => d.el.querySelector('[data-yes]').focus({ preventScroll: true }));
  });
}
/* Groupe de choix unique (role=radiogroup) : clic, Entrée / Espace et flèches ; les choix `aria-disabled` sont sautés. */
function radioGroup(el, onChange) {
  const items = () => [...el.querySelectorAll('[role=radio]')];
  const set = b => { if (!b || b.getAttribute('aria-disabled') === 'true') return; items().forEach(x => { x.setAttribute('aria-checked', x === b); x.tabIndex = x === b ? 0 : -1 }); onChange(b.dataset.v, b) };
  el.addEventListener('click', e => set(e.target.closest('[role=radio]')));
  el.addEventListener('keydown', e => {
    const k = e.key; if (!['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight'].includes(k)) return;
    const on = items().filter(x => x.getAttribute('aria-disabled') !== 'true'), i = on.indexOf(document.activeElement); if (i < 0) return; e.preventDefault();
    const n = on[(i + (k === 'ArrowDown' || k === 'ArrowRight' ? 1 : -1) + on.length) % on.length]; n.focus(); set(n);
  });
  const cur = items().find(x => x.getAttribute('aria-checked') === 'true') || items()[0]; items().forEach(x => x.tabIndex = x === cur ? 0 : -1);
}
const radio = ({ v, title, sub = '', checked = false, off = false }) => `<button type="button" class="radio ${off ? 'off' : ''}" role="radio" aria-checked="${checked}" ${off ? 'aria-disabled="true"' : ''} data-v="${esc(v)}"><span class="r-dot"></span><span class="mr-t"><b>${esc(title)}</b>${sub ? `<span>${esc(sub)}</span>` : ''}</span></button>`;

/* ---------- contrôle machine ---------- */
export async function workerControl(action, id) {
  const w = state.status.workers.find(x => x.id === id); if (!w) return;
  const base = '/api/v1/workers/' + encodeURIComponent(id) + '/control';
  if (action === 'pc-limits') return limitsDialog(w, base);
  if (action === 'pc-rename') {
    const { d, f, st } = formSheet({ title: 'Renommer ' + w.name, id: 'rn', ok: 'Renommer', body: `<label class="f">Nom<input name="name" maxlength="60" required autofocus value="${esc(w.name)}" autocomplete="off"></label>` });
    f.onsubmit = e => { e.preventDefault(); run(st, async () => { await api(base, { action: 'rename', value: f.elements.name.value }); return 'Machine renommée.' }, d) }; return;
  }
  if (action === 'pc-canary-on' || action === 'pc-canary-off') {
    const on = action === 'pc-canary-on';
    if (!(await ask({ title: (on ? 'Recevoir' : 'Ne plus recevoir') + ' les versions en essai · ' + w.name, text: on ? 'Ce PC pourra exécuter les versions du code encore en essai (non approuvées) et leur auto-test. À réserver à un PC de confiance.' : 'Ce PC n’exécutera plus que des versions approuvées.', ok: on ? 'Activer' : 'Désactiver' }))) return;
    try { await api(base, { action: 'canary', value: on }); toast('Versions en essai ' + (on ? 'activées' : 'désactivées') + ' · ' + w.name, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') } return;
  }
  const ops = {
    'pc-stop': ['Arrêter le worker', 'Le worker s’arrête à sa prochaine connexion (au plus ~20 s). Sa tâche est remise en file et reprend depuis un point de reprise. Un worker arrêté ne peut PAS être relancé à distance : il repartira au prochain démarrage de Windows si le démarrage automatique est actif, ou via START_WORKER.bat. Pour libérer le PC en pouvant le reprendre d’ici, utilisez plutôt « Mettre en pause ».', 'stop', true],
    'pc-restart': ['Redémarrer le worker', 'Le worker s’arrête proprement (tâche en cours remise en file avec son point de reprise) puis son lanceur le relance après ~30 s. Fonctionne si le worker a été lancé par START_WORKER.bat, par le démarrage automatique ou par le service.', 'restart', false],
    'pc-as-on': ['Activer le démarrage automatique', 'Le worker crée la tâche de démarrage sur le PC (tous les utilisateurs, avant toute ouverture de session) s’il tourne en administrateur ; sinon seulement pour son compte. La demande est durable : elle s’applique dès que le PC est en ligne.', 'autostart_on', false],
    'pc-as-off': ['Désactiver le démarrage automatique', 'Le worker supprime la tâche de démarrage ; il continue de tourner jusqu’à son arrêt et ne repartira pas au prochain démarrage de Windows. Réactivable ici tant qu’il est en ligne.', 'autostart_off', false],
    'pc-as-cancel': ['Annuler la demande de démarrage automatique', 'La demande en attente est retirée ; rien ne change sur le PC.', 'autostart_cancel', false],
    'pc-pause': ['Mettre ce PC en pause', 'Le PC ne prend plus de nouvelle tâche ; sa tâche en cours est remise en file après l’arrêt propre du calcul.', 'pause', false],
    'pc-resume': ['Reprendre sur ce PC', 'Le PC reprendra les tâches compatibles dès que le worker est connecté.', 'resume', false],
    'pc-revoke': ['Révoquer ce PC', w.name + ' ne pourra plus se connecter et ses tâches sont remises en file. Vous pourrez le réautoriser dans Machines, section Révoquées.', 'revoke', true],
  };
  const [title, text, cmd, danger] = ops[action];
  if (!(await ask({ title: title + ' · ' + w.name, text, ok: title, danger }))) return;
  try { await api(base, { action: cmd }); toast('Commande enregistrée pour ' + w.name + '.', 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') }
}
function limitsDialog(w, base) {
  const l = w.limits || {};
  const { d, f, st } = formSheet({ title: 'Limites · ' + w.name, id: 'lim', body: `<div class="ff"><label class="f">Cœurs maximum<input name="max_cores" type="number" inputmode="numeric" min="1" max="256" value="${esc(l.max_cores ?? '')}"></label><label class="f">RAM allouée (Go)<input name="max_ram_gb" type="number" inputmode="decimal" min="1" max="2048" step="0.5" value="${esc(l.max_ram_gb ?? '')}"></label>
    <label class="f">Durée maximale estimée (h)<input name="max_task_hours" type="number" inputmode="decimal" min="0.5" max="720" step="0.5" value="${esc(l.max_task_hours ?? '')}"></label><label class="f tk-chk"><span><input name="use_gpu" type="checkbox" ${l.use_gpu !== false ? 'checked' : ''}> Autoriser le GPU</span></label></div>` });
  f.onsubmit = e => { e.preventDefault(); run(st, async () => { const fd = new FormData(f), v = { ...l, use_gpu: fd.has('use_gpu') }; for (const n of ['max_cores', 'max_ram_gb', 'max_task_hours']) { if (fd.get(n)) v[n] = Number(fd.get(n)); else delete v[n] } await api(base, { action: 'limits', value: v }); return 'Limites enregistrées pour ' + w.name + '.' }, d) };
}
/* ---------- contrôle tâche ---------- */
export async function taskControl(action, id) {
  const base = '/api/v1/tasks/' + encodeURIComponent(id);
  if (action === 'retry' || action === 'resume') {      // un geste : la même tâche repart (même attribution) ; l'erreur du serveur remonte à l'appelant, qui l'affiche près du bouton
    const t = await api(base);
    if (action === 'retry') await api(base + '/control', { action: 'placement', value: t.placement || { best: false, workers: [] } }); else await api(base + '/control', { action: 'resume', value: null });
    toast((action === 'retry' ? 'Relancée · ' : 'Reprise · ') + (t.name || 'tâche'), 'ok'); refreshAll(); return;
  }
  if (action === 'priority') {
    const t = await api(base);
    const { d, f, st } = formSheet({ title: 'Priorité · ' + (t.name || 'tâche'), id: 'pr', body: `<label class="f">Priorité<input name="priority" type="number" inputmode="numeric" min="-50" max="1000" value="${esc(t.priority)}" required autofocus></label>` });
    f.onsubmit = e => { e.preventDefault(); run(st, async () => { await api(base + '/control', { action: 'priority', value: Number(f.priority.value) }); return 'Priorité enregistrée · ' + (t.name || 'tâche') }, d) }; return;
  }
  if (action === 'version') {
    const t = await api(base), vers = (state.status?.versions || []).filter(v => ['approved', 'canary'].includes(v.status));
    const cur = t.version && t.version !== 'latest' ? t.version : 'latest';
    const { d, f, st } = formSheet({ title: 'Version du code · ' + (t.name || 'tâche'), id: 'vf', body: `<label class="f">Version<select name="v"><option value="latest" ${cur === 'latest' ? 'selected' : ''}>Dernière approuvée</option>${vers.map(v => `<option value="${esc(v.id)}" ${v.id === cur ? 'selected' : ''}>${esc(v.id.slice(0, 8))} · ${v.status === 'canary' ? 'en essai' : 'approuvée'}${v.notes ? ' · ' + esc(String(v.notes).slice(0, 50)) : ''}</option>`).join('')}</select></label><p class="sub">Prise en compte au prochain démarrage de la tâche.</p>` });
    f.onsubmit = e => { e.preventDefault(); run(st, async () => { await api(base + '/control', { action: 'version', value: f.elements.v.value, why: 'depuis l’interface' }); return 'Version enregistrée · ' + (t.name || 'tâche') }, d) }; return;
  }
  const t = await api(base), nm = t.name || 'la tâche';
  const ops = {
    suspend: ['Suspendre · ' + nm, 'La tâche s’arrête à son prochain point de reprise et reste suspendue jusqu’à une relance. Le worker libère le PC après son interruption propre.', 'Suspendre', false],
    cancel: ['Annuler · ' + nm, 'La tâche sort de la file et ne reprendra pas. Les tâches qui en dépendent peuvent rester bloquées.', 'Annuler la tâche', true],
  };
  const [title, text, ok, danger] = ops[action];
  if (!(await ask({ title, text, ok, danger }))) return;
  try { await api(base + '/control', { action, value: null }); toast((action === 'cancel' ? 'Tâche annulée' : 'Tâche suspendue') + ' · ' + nm, 'ok'); refreshAll() } catch (e) { toast(e.message, 'err') }
}
/* ---------- contrôle expérience ---------- */
export async function experimentControl(action, id) {
  const base = '/api/v1/experiments/' + encodeURIComponent(id) + '/control', e = (state.status?.experiments || []).find(x => x.id === id) || {}, nm = e.title || 'l’expérience';
  if (action === 'priority') {
    const { d, f, st } = formSheet({ title: 'Priorité · ' + nm, id: 'xpr', body: `<label class="f">Priorité<input name="priority" type="number" inputmode="numeric" step="any" value="${esc(e.priority ?? 0)}" required autofocus></label>` });
    f.onsubmit = ev => { ev.preventDefault(); run(st, async () => { await api(base, { action: 'priority', value: Number(f.priority.value) }); return 'Priorité enregistrée · ' + nm }, d) }; return;
  }
  if (action === 'pause' || action === 'resume') { await api(base, { action }); toast((action === 'pause' ? 'Expérience en pause · ' : 'Expérience reprise · ') + nm, 'ok'); refreshAll(); return }
  if (action === 'cancel') {
    let n = 0; try { n = (await api('/api/v1/tasks?experiment=' + encodeURIComponent(id) + '&limit=500')).filter(t => !['failed', 'succeeded', 'cancelled'].includes(t.status)).length } catch { }
    if (!(await ask({ title: 'Annuler · ' + nm, text: n ? `${n} tâche${n > 1 ? 's' : ''} en cours ou en file ${n > 1 ? 'seront annulées' : 'sera annulée'}. Les tâches terminées restent consultables.` : 'L’expérience sera marquée comme annulée. Les tâches terminées restent consultables.', ok: 'Annuler l’expérience', danger: true }))) return;
    await api(base, { action: 'cancel', why: 'depuis l’interface' }); toast('Expérience annulée · ' + nm, 'ok'); refreshAll();
  }
}
/* ---------- attribution ---------- */
const FIRST = { v: 'auto', title: 'Première machine disponible', sub: 'Celle qui se libère en premier' }, BEST = { v: 'best', title: 'Meilleure machine disponible', sub: 'La plus rapide parmi les libres' };
const polOf = v => v === 'auto' ? { best: false, workers: [] } : v === 'best' ? { best: true, workers: [] } : { best: false, workers: [v] };
/* Ligne de machine : état réel donné par le serveur, estimation si connue, raison d'incompatibilité sinon (jamais « Hors ligne » pour une machine en ligne). */
/* l'état vient de la même source que les tuiles (`online` du serveur) ; le calcul de placement ne sert qu'à la compatibilité */
const wordOf = w => { const sw = (state.status?.workers || []).find(x => x.id === w.id); return sw ? pcWord(sw) : (PC_STATES[w.state] || '') };
const machineSub = w => [wordOf(w), w.eligible ? (w.estimated_seconds != null ? '~' + dur(w.estimated_seconds) : '') : (w.reason || 'Incompatible')].filter(Boolean).join(' · ');
export async function placementDialog(id, copyMode) {
  const base = '/api/v1/tasks/' + encodeURIComponent(id);
  const [t, data] = await Promise.all([api(base), api(base + '/placement?retry=1' + (copyMode ? '&copy=1' : ''))]);
  const again = ['failed', 'held', 'suspended'].includes(t.status), moving = ACTIVE.has(t.status) && !copyMode;
  const title = copyMode ? 'Relancer une copie' : moving ? 'Déplacer la tâche' : again ? 'Relancer ailleurs' : 'Choisir une machine';
  const phrase = v => { const who = v === 'auto' ? 'la première disponible' : v === 'best' ? 'la meilleure disponible' : (data.workers.find(w => w.id === v)?.name || 'cette machine'); return copyMode ? 'Créer la copie sur ' + who : moving ? 'Déplacer sur ' + who : again ? 'Relancer sur ' + who : 'Attribuer à ' + who };
  const rows = [FIRST, BEST, ...data.workers.map(w => ({ v: w.id, title: w.name, sub: machineSub(w), off: !w.eligible }))];
  const { d, f, st } = formSheet({ title, id: 'pl', ok: phrase('auto'), no: null, pinned: true, body: `<p class="tk-who"><b>${esc(t.name || 'Tâche')}</b></p><div class="radios" role="radiogroup" aria-label="Machine">${rows.map((r, i) => radio({ ...r, checked: i === 0 })).join('')}</div><p class="tk-note warn" data-none hidden>Aucune machine compatible pour l’instant : la tâche attendra.</p>` });
  let cur = 'auto'; const submit = d.el.querySelector('button[type=submit]');
  if (!data.workers.some(w => w.eligible)) f.querySelector('[data-none]').hidden = false;
  radioGroup(f.querySelector('.radios'), v => { cur = v; submit.textContent = phrase(v) });
  f.onsubmit = e => {
    e.preventDefault(); const pol = polOf(cur);
    run(st, async () => {
      if (copyMode) { const r = await api(base + '/copy', { placement: pol }); return 'Copie mise en file · ' + (r.created?.length > 1 ? r.created.length + ' tâches' : (t.name || 'tâche')) }
      await api(base + '/control', { action: 'placement', value: pol }); return moving ? 'Déplacement demandé au worker.' : 'Attribution enregistrée · ' + (t.name || 'tâche');
    }, d);
  };
}
/* ---------- création ---------- */
const FORM = 'ofsi-form';
const readMemo = () => { const m = LS.get(FORM, null); return m && m.v === 1 && m.parScénario && typeof m.parScénario === 'object' ? m : { v: 1, parScénario: {} } };
/* Champ d'un scénario : la valeur par défaut du serveur est affichée en grisé (placeholder), le champ reste vide tant qu'on ne tape rien ; une valeur déjà saisie la dernière fois est reprise. */
function field(f, data, last) {
  const n = esc(f.key); let c; const has = last != null && last !== '';
  if (f.options) c = `<select name="${n}">${opt(Object.entries(f.options), has ? last : f.default)}</select>`;
  else if (f.type === 'model') {
    const o = f.baselines ? [['teacher', 'Professeur de référence'], ['random', 'Agent aléatoire']] : [['', 'Choisir un modèle…']];
    o.push(...data.models.map(t => ['task:' + t.id, t.name + ' · ' + ((STATUS[t.status] || [t.status])[0])]), ...data.checkpoints.map(c => [c.sha, (c.name || 'Point de reprise') + ' · ' + c.sha.slice(0, 8)]));
    c = `<select name="${n}" required>${opt(o, has && o.some(x => x[0] === last) ? last : f.default)}</select>`;
  } else if (f.type === 'bots') c = `<input name="${n}" type="text" inputmode="numeric" autocomplete="off" value="${has ? esc(last) : ''}" placeholder="${esc(f.default)}" maxlength="45">`;
  else c = `<input name="${n}" type="number" inputmode="${Number.isInteger(f.step ?? 1) ? 'numeric' : 'decimal'}" min="${f.min}" max="${f.max}" step="${f.step || 1}" value="${has ? esc(last) : ''}" placeholder="${esc(f.default ?? '')}">`;
  return `<label class="f">${esc(f.label)}${c}</label>`;
}
export async function createTask(workerId = '', opts = {}) {
  const data = await api('/api/v1/console'); state.console = data;
  const memo = readMemo(), presets = Object.entries(data.presets), workers = state.status?.workers || [];
  let cur = opts.preset && data.presets[opts.preset] ? opts.preset : data.presets.ppo ? 'ppo' : presets[0][0], held = false, last = null, seq = 0, timer = 0;
  const { d, f, st } = formSheet({ title: 'Créer une tâche', id: 'mk', cls: 'tk-form', ok: 'Créer', no: null, pinned: true, body: `
    <div class="radios" role="radiogroup" aria-label="Scénario" id="sc">${presets.map(([k, p]) => radio({ v: k, title: p.title, checked: k === cur })).join('')}</div>
    <label class="f">Nom<input name="taskname" maxlength="120" autocomplete="off"></label>
    <label class="f">Expérience<select name="experiment"><option value="">Nouvelle expérience</option>${opt(data.experiments.filter(x => x.status === 'active').map(x => [x.id, x.title || 'Expérience']))}</select></label>
    <div id="pf" class="tk-fields"></div>
    <div class="f tk-target"><span class="tk-lab">Machine<button class="btn sm" type="button" id="chk">${icon('server').s}Vérifier les PC</button></span><select name="target" aria-label="Machine"></select><p class="tk-fs" id="fs" role="status"></p></div>
    <details class="tk-adv"><summary>Réglages avancés</summary><div class="tk-fields">
      <div class="ff"><label class="f">Calcul<select name="device"></select></label><label class="f">Mode de calcul<select name="device_mode"><option value="">Par défaut selon le calcul</option>${Object.entries(DEVICE_MODES).map(([k, l]) => `<option value="${k}">${l}</option>`).join('')}</select></label><label class="f" id="ol">Profil d’observation<select name="obs"><option value="v2">v2</option><option value="v3">v3</option></select></label><label class="f">Priorité<input type="number" inputmode="numeric" name="priority" min="-20" max="50" placeholder="0"></label></div>
      <div class="ff">${data.requirements.map(x => field(x, data, null)).join('')}</div>
      <label class="f">Objectif ou hypothèse<textarea name="goal" maxlength="2000" placeholder="Ex. Comparer le point de reprise A au professeur sur les cartes de validation"></textarea></label></div></details>
    <div class="sw-line"><span id="hl">Créer en pause</span><button type="button" class="sw" role="switch" aria-checked="false" aria-labelledby="hl" id="held"><span class="sw-k"></span></button></div>` });
  const $q = s => f.querySelector(s), submit = d.el.querySelector('button[type=submit]'), P = () => data.presets[cur];
  const target = () => f.elements.target.value;
  function targetOptions(rows) {      // rows : machines du serveur (avec compatibilité) ou, avant la vérification, celles de l'état en direct
    const keep = target() || (workerId || 'auto');
    f.elements.target.innerHTML = [`<option value="auto">${FIRST.title}</option>`, `<option value="best">${BEST.title}</option>`, ...rows.map(w => `<option value="${esc(w.id)}" ${w.eligible === false ? 'disabled' : ''}>${esc(w.name + ' · ' + (w.eligible === false && w.reason ? w.reason : (w.stateWord || wordOf(w))))}</option>`)].join('');
    if ([...f.elements.target.options].some(o => o.value === keep)) f.elements.target.value = keep;
    else if (workerId && [...f.elements.target.options].some(o => o.value === workerId)) f.elements.target.value = workerId;
  }
  const initialRows = () => workers.map(w => ({ id: w.id, name: w.name, stateWord: pcWord(w) }));
  function saved() { return memo.parScénario?.[cur] || {} }
  function pick() {
    const p = P(), m = saved(); $q('#sc').querySelectorAll('[role=radio]').forEach(r => r.setAttribute('aria-checked', r.dataset.v === cur));
    f.elements.taskname.placeholder = p.title;
    $q('#pf').innerHTML = p.fields.map(x => field(x, data, m.params?.[x.key])).join('');
    f.elements.device.innerHTML = opt(p.devices.map(k => [k, DEVICES[k]]), m.device && p.devices.includes(m.device) ? m.device : p.devices[0]);
    f.elements.device_mode.value = m.device_mode || ''; f.elements.obs.value = m.obs || (cur === 'ppo' ? 'v3' : 'v2'); f.elements.priority.value = m.priority ?? ''; $q('#ol').hidden = !['ppo_train', 'eval', 'paired_eval'].includes(p.kind);
    for (const x of data.requirements) if (f.elements[x.key]) f.elements[x.key].value = m.req?.[x.key] ?? '';
    dev();
  }
  function dev() { const v = f.elements.vram_gb; if (!v) return; v.disabled = f.elements.device.value !== 'cuda'; if (v.disabled) v.value = '' }
  function body() {
    const p = P(), fd = new FormData(f);
    const val = x => { let v = String(fd.get(x.key) ?? ''); if (v.trim() === '' && x.default != null) v = String(x.default); if (x.type === 'model' && v.startsWith('task:')) return { from_task: v.slice(5) }; return x.type || x.options ? v : Number(v) };
    return { preset: cur, name: String(fd.get('taskname') || '').trim() || p.title, goal: fd.get('goal'), experiment: fd.get('experiment'), device: fd.get('device'), ...(fd.get('device_mode') ? { device_mode: fd.get('device_mode') } : {}), obs: fd.get('obs'),
      priority: Number(fd.get('priority') || 0), held, placement: polOf(target()), params: Object.fromEntries(p.fields.map(x => [x.key, val(x)])), req: Object.fromEntries(data.requirements.map(x => [x.key, f.elements[x.key]?.disabled ? 0 : val(x)])) };
  }
  function remember() {      // dernières valeurs saisies, par scénario : rien de secret
    const m = { params: {}, req: {}, device: f.elements.device.value, device_mode: f.elements.device_mode.value, obs: f.elements.obs.value, priority: f.elements.priority.value };
    for (const x of P().fields) { const v = f.elements[x.key]?.value; if (v !== undefined && v !== '' && String(v) !== String(x.default ?? '')) m.params[x.key] = v }
    for (const x of data.requirements) { const v = f.elements[x.key]?.value; if (v !== undefined && v !== '' && !f.elements[x.key].disabled) m.req[x.key] = v }
    memo.parScénario[cur] = m; LS.set(FORM, memo);
  }
  async function preview(explicit) {
    const v = ++seq, s = $q('#fs'); if (!f.checkValidity()) { if (explicit) f.reportValidity(); return }
    const b = body(); s.className = 'tk-fs'; s.textContent = 'Vérification des machines…';
    try {
      const r = await api('/api/v1/console/preview', b); if (v !== seq || !f.isConnected) return;
      last = r.workers; targetOptions(r.workers.map(w => ({ ...w, stateWord: wordOf(w) })));
      const t = target(), pool = t === 'auto' || t === 'best' ? r.workers : r.workers.filter(w => w.id === t), ok = pool.filter(w => w.eligible), free = ok.find(w => w.state === 'free');
      const games = r.task.unit === 'games' ? ` · ${r.task.est_cost} parties prévues` : '';
      if (t !== 'auto' && t !== 'best' && !ok.length) { s.className = 'tk-fs err'; s.textContent = (pool[0]?.name || 'Cette machine') + ' : ' + (pool[0]?.reason || 'incompatible') }
      else { s.className = 'tk-fs' + (ok.length ? '' : ' warn'); s.textContent = (t !== 'auto' && t !== 'best' ? pool[0].name + ' est compatible' : free ? free.name + ' est libre' : ok.length ? 'Aucune machine libre : la tâche attendra' : 'Aucune machine compatible') + games }
    } catch (e) { if (v === seq && f.isConnected) { s.className = 'tk-fs err'; s.textContent = e.message } }
  }
  const later = () => { clearTimeout(timer); timer = setTimeout(() => preview(false), 250) };
  radioGroup($q('#sc'), v => { if (v === cur) return; cur = v; pick(); later() });
  f.elements.device.onchange = dev;
  f.onchange = e => { if (!['taskname', 'goal'].includes(e.target.name) && e.target.closest('#sc') == null) later() };
  $q('#chk').onclick = () => preview(true);
  $q('#held').onclick = () => { held = !held; $q('#held').classList.toggle('on', held); $q('#held').setAttribute('aria-checked', held); submit.innerHTML = (held ? '' : icon('plus').s) + (held ? 'Créer en pause' : 'Créer') };
  submit.innerHTML = icon('plus').s + 'Créer';
  f.onsubmit = async e => {
    e.preventDefault(); const b = body(), t = target();
    if (t !== 'auto' && t !== 'best' && last && !last.some(w => w.id === t && w.eligible)) { await preview(true); if (!last?.some(w => w.id === t && w.eligible)) return }
    ++seq; run(st, async () => { const r = await api('/api/v1/console/tasks', b); remember(); return r.created.length ? (held ? 'Tâche créée en pause · ' : 'Tâche créée · ') + b.name : 'Une tâche identique existe déjà dans cette expérience' }, d);
  };
  targetOptions(initialRows()); pick();
  if (opts.agent && f.elements.agent) f.elements.agent.value = opts.agent; if (opts.name) f.elements.taskname.value = opts.name;
  preview(false);
  requestAnimationFrame(() => requestAnimationFrame(() => $q('#sc [aria-checked=true]')?.focus({ preventScroll: true })));   // pas de clavier qui s'ouvre tout seul sur iPhone
}
/* ---------- enrôlement ---------- */
export async function addMachine() {
  const { d, f, st } = formSheet({ title: 'Ajouter un ordinateur', id: 'en', ok: 'Créer le code', body: `<label class="f">Nom de l’ordinateur<input name="label" maxlength="80" placeholder="PC du salon" required autofocus autocomplete="off"></label>` });
  f.onsubmit = async e => { e.preventDefault(); try { const r = await api('/api/v1/enroll-tokens', { label: f.label.value }); d.close(); showEnroll(r.enroll_token); refreshAll() } catch (x) { st.textContent = x.message; st.className = 'err' } };
}
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0 } return s => { let c = 0xFFFFFFFF; for (let i = 0; i < s.length; i++) c = t[(c ^ s.charCodeAt(i)) & 0xFF] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0 } })();
/* Code de connexion : meme algorithme que distributed/common/connect_code.py (teste) : OFSI1-<base64url(JSON compact)>-<crc32> */
export function connectCode(url, token, key = '', releases = '') {
  const d = { u: url.replace(/\/+$/, ''), t: token }; if (key) d.k = key; if (releases) d.r = releases.replace(/\/+$/, '');
  const body = btoa(JSON.stringify(d).replace(/[\u0080-\uffff]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  return 'OFSI1-' + body + '-' + CRC(body).toString(16).padStart(8, '0');
}
export function showEnroll(token) {
  const c = state.console || {}, url = c.public_url || location.origin, code = connectCode(url, token, c.signing_pubkey || '', c.releases_url || '');
  const d = dialog({ title: 'Brancher un ordinateur', body: `<p>Sur le PC, lancez <b>OFSI-Setup</b> et collez ce code de connexion.</p>
    <label class="f">Code de connexion<textarea readonly id="ec" rows="3" class="tk-code" onfocus="this.select()">${esc(code)}</textarea></label>
    <p class="sub">Ce code contient un jeton d’ajout : transmettez-le comme un mot de passe.</p>
    <details><summary>Valeurs séparées et ligne de commande</summary><label class="f">Adresse du coordinateur<input readonly value="${esc(url)}" onfocus="this.select()"></label><label class="f">Jeton d’ajout<input readonly value="${esc(token)}" onfocus="this.select()"></label><pre class="json">OFSI-Setup setup --code ${esc(code)} --yes
OFSI-Worker start</pre></details>`, footer: `<button class="btn" id="cn">Copier le nom d’EXE</button><button class="btn pri" id="cc">Copier le code</button>` });
  d.el.querySelector('#cc').onclick = () => copy(code, 'Code copié.'); d.el.querySelector('#cn').onclick = () => copy('OFSI-Setup_' + code + '.exe', 'Nom d’EXE copié.');
}
