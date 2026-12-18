/* Accueil : verdict (« N à traiter » ou « Tout tourne »), À traiter (module todo.js), En cours (tâche vedette, autres tâches actives, file), Machines (tuiles, problèmes d'abord).
   Aucune donnée inventée : ce que le serveur ne donne pas n'est pas affiché. Mise à jour en place par paint() ; la liste n'est jamais redessinée pendant qu'une couche (tiroir, menu) est ouverte ni pendant un glissement. */
import { api, state, session } from '../api.js';
import { h, esc, icon, glyph, plural, paint, LS, toast } from '../util.js';
import { STATUS, STATUS_GLYPH, pcState } from '../labels.js';
import { machineCard, empty, progressOf, fmtMetric } from './shared.js';
import { slideConfirm, menu, confirmDialog } from '../ui.js';
import { openTask } from './tasks.js';
import { openMachine, repairRuntime, engineBroken } from './machines.js';
import { approveVersionSheet } from './versions.js';
import { taskControl, placementDialog, addMachine, refreshAll } from '../operator.js';
import { todoItems, subscribeTodo, refreshTodo, retryTask, classer, reporter, classerTout, todoReady } from '../todo.js';

const hhmm = t => new Date(t).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
const ago = t => { const s = Math.max(0, Date.now() / 1000 - t); return s < 5 ? 'à l’instant' : s < 90 ? `il y a ${Math.round(s)} s` : s < 5400 ? `il y a ${Math.round(s / 60)} min` : s < 129600 ? `il y a ${Math.round(s / 3600)} h` : `il y a ${Math.round(s / 86400)} j` };
const offline = () => !navigator.onLine;
const METRICS = ['recent200_winrate', 'winrate'];
/* anneau et courbe : graphismes du prototype, alimentés uniquement par les vraies valeurs */
function ring(size, stroke, pct, inner, ticks = true) {
  const c = size / 2, r = (size - stroke) / 2 - 2, C = 2 * Math.PI * r, a = -Math.PI / 2 + pct * 2 * Math.PI; let t = '';
  if (ticks) for (let k = 0; k < 60; k++) { const an = k / 60 * 2 * Math.PI - Math.PI / 2, r1 = r - stroke / 2 - 4, r2 = r1 - (k % 5 ? 2.5 : 5); t += `<line x1="${(c + r1 * Math.cos(an)).toFixed(1)}" y1="${(c + r1 * Math.sin(an)).toFixed(1)}" x2="${(c + r2 * Math.cos(an)).toFixed(1)}" y2="${(c + r2 * Math.sin(an)).toFixed(1)}"/>` }
  return `<div class="ring" style="width:${size}px;height:${size}px"><svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" aria-hidden="true"><g class="r-ticks">${t}</g><circle class="r-track" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}"/><circle class="r-groove" cx="${c}" cy="${c}" r="${(r - stroke / 2 + .5).toFixed(1)}"/>`
    + (pct > 0 ? `<circle class="r-val" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}" stroke-dasharray="${(C * pct).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 ${c} ${c})"/><circle class="r-head" cx="${(c + r * Math.cos(a)).toFixed(1)}" cy="${(c + r * Math.sin(a)).toFixed(1)}" r="${(stroke / 2 - 2.5).toFixed(1)}"/>` : '') + `</svg><div class="ring-in">${inner}</div></div>`;
}
let uid = 0;
function curve(vals, label) {
  const W = 150, H = 56, L = 2, R = 8, T = 8, B = 6, n = vals.length; if (n < 2) return '';
  const step = Math.max(1, Math.floor(n / 70)), v = vals.filter((_, i) => i % step === 0 || i === n - 1), lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const x = i => L + i / (v.length - 1) * (W - L - R), y = a => T + (1 - (a - lo) / span) * (H - T - B), pts = v.map((a, i) => [x(i), y(a)]), line = pts.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
  const id = 'hc' + uid++, [xe, ye] = pts.at(-1), area = `M${pts[0][0]},${H - B} L${line.replace(/ /g, ' L')} L${xe},${H - B} Z`;
  return `<svg class="curve" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" class="c-a0"/><stop offset="1" class="c-a1"/></linearGradient></defs><path d="${area}" fill="url(#${id})"/><polyline class="c-line" points="${line}"/><circle class="c-dot" cx="${xe}" cy="${ye}" r="4"/></svg>`;
}

export function mount(root) {
  root.innerHTML = `<div class="home"><div class="hm-head" id="hv"></div><div class="hm-now" id="hl"></div><section class="hm-todo" id="ht" aria-label="À traiter"></section><section class="hm-run" id="hr"></section><section class="hm-mach" id="hm"></section></div>`;
  const q = s => root.querySelector(s);
  let items = [], expanded = false, dirty = false, feat = { id: '', task: null, rows: [], tAt: 0, mAt: 0, step: null, busy: false }, queue = [], qAt = 0, qSig = '', busyKeys = new Set(), errs = {}, off = false;

  /* ---------- verdict ---------- */
  function freshLine() {
    const f = state.fresh, s = (Date.now() - f.lastMsg) / 1000, t = f.lastMsg ? hhmm(f.lastMsg) : '';
    if (offline()) return { cls: 'old', g: 'offline', txt: `Hors ligne · données de ${t || (LS.get('ofsi-last', null)?.t ? hhmm(LS.get('ofsi-last').t * 1000) : '')}`.replace(/ de $/, '') };
    if (f.live && s <= 25) return { cls: '', g: 'live', txt: `En direct · ${t}` };
    if (s <= 25) return { cls: '', g: 'live', txt: `Mise à jour toutes les 5 s · ${t}` };
    return { cls: 'old', g: 'warn', txt: `Données de ${t}` };
  }
  const stale = () => offline() || (state.fresh.lastMsg && Date.now() - state.fresh.lastMsg > 120000);
  function drawVerdict() {
    const keep = q('#hv').contains(document.activeElement) && document.activeElement.classList.contains('verdict'); try { drawVerdict_() } finally { if (keep) q('#hv .verdict')?.focus?.({ preventScroll: true }) }
  }
  function drawVerdict_() {
    if (!state.status) {
      const l = LS.get('ofsi-last', null);
      if (offline() && l) return paint(q('#hv'), h`<p class="fresh old">${glyph('offline')}Hors ligne · données de ${hhmm(l.t * 1000)}</p><h1 class="verdict" tabindex="-1">Hors ligne</h1><p class="hm-sum">${l.summary}</p>`.s);
      return paint(q('#hv'), '<div class="sk sk-l"></div><div class="sk sk-t"></div>');
    }
    if (!todoReady()) return paint(q('#hv'), '<div class="sk sk-l"></div><div class="sk sk-t"></div>');   // pas de verdict sur une liste incomplète
    const fl = freshLine(), n = items.length;
    const menuBtn = `<button class="hm-rbtn" data-do="todo-menu" data-k="todo-menu" aria-haspopup="menu" aria-label="Actions sur les éléments à traiter">${icon('more').s}</button>`;
    paint(q('#hv'), `<p class="fresh ${fl.cls}">${glyph(fl.g).s}${esc(fl.txt)}</p>` + (n ? `<div class="hm-vrow"><h1 class="verdict" tabindex="-1"><span class="n">${n}</span> à traiter</h1>${menuBtn}</div>`
      : stale() ? `<h1 class="verdict" tabindex="-1">Données anciennes</h1>` : `<h1 class="verdict calm" tabindex="-1">Tout tourne</h1>`));
    document.body.classList.toggle('amb-alert', items.some(i => i.sev === 'err') && !stale());
  }

  /* ---------- À traiter ---------- */
  const rd = () => !session.write;
  function cardHtml(it) {
    const k = esc(it.key), off_ = off, busy = busyKeys.has(it.key), err = errs[it.key];
    const time = it.seen ? 'vue ' + ago(it.seen) : it.time ? ago(it.time) : '', title = it.kind === 'version' ? h`Version <span class="mono">${it.title}</span>`.s : esc(it.title);
    const stw = `<span class="stw ${it.stw}">${glyph(it.glyph).s}${esc(it.word)}</span>`;
    let primary;
    if (it.kind === 'task') primary = rd() ? `<button class="btn" data-do="open" data-key="${k}" data-k="p-${k}">Voir la tâche</button>` : `<button class="btn pri admin-only" data-do="retry" data-key="${k}" data-k="p-${k}" ${off_ || busy ? 'disabled' : ''}>${icon('refresh').s}${err ? 'Réessayer' : 'Relancer'}</button>`;
    else if (it.kind === 'machine') primary = `<button class="btn" data-do="open" data-key="${k}" data-k="p-${k}">Voir la machine</button>`;
    else if (it.kind === 'version') primary = rd() ? `<a class="btn" href="#/versions" data-k="p-${k}">Voir la version</a>` : `<span class="hm-slide admin-only" data-slide-for="${k}"></span>`;
    else primary = `<a class="btn" href="${esc(it.href || '#/journaux')}" data-k="p-${k}">${esc(it.label || 'Voir')}</a>`;
    const wk = it.kind === 'task' && !rd() && it.workerId ? (state.status?.workers || []).find(x => x.id === it.workerId) : null;
    const fix = wk && engineBroken(wk) ? `<button class="btn sm hm-fix admin-only" data-do="fix-engine" data-wid="${esc(wk.id)}" data-k="fx-${k}" ${off_ ? 'disabled' : ''}>${icon('tool').s}Réparer le moteur de ${esc(wk.name)}</button>` : '';
    return `<article class="card todo" data-key="${k}" data-sev="${it.sev}"><div class="c-head"><span class="pst ${it.pst}">${glyph(it.glyph).s}</span><div class="c-ht"><div class="c-tr"><button class="c-title" data-do="open" data-key="${k}" data-k="t-${k}">${title}</button>${time ? `<span class="c-time">${esc(time)}</span>` : ''}</div>`
      + `<p class="c-st">${stw}${it.meta ? `<span>${esc(it.meta)}</span>` : ''}</p></div></div>`
      + (it.cause ? `<p class="cause${it.kind === 'task' ? ' cause-fail' : ''}">${esc(it.cause)}</p>` : '')
      + fix + (err ? `<p class="hm-err" role="alert">${glyph('failed').s}<span>${esc(err)}</span></p>` : '')
      + `<div class="acts">${primary}<button class="hm-rbtn" data-do="more" data-key="${k}" data-k="m-${k}" aria-haspopup="menu" aria-label="Autres actions : ${esc(it.title)}">${icon('more').s}</button></div></article>`;
  }
  function mountSliders() {
    q('#ht').querySelectorAll('[data-slide-for]').forEach(el => {
      const it = items.find(i => i.key === el.dataset.slideFor); if (!it) return;
      const s = slideConfirm({ label: 'Glisser pour approuver', ariaLabel: `Approuver ${it.title}`, disabled: off, onConfirm: async () => {
        const v = (state.status?.versions || []).find(x => x.id === it.versionId); if (v) await approveVersionSheet(v)   // la même fiche de confirmation que dans Versions : jamais d'approbation directe
      } }); el.replaceWith(s);
    });
  }
  function drawTodo(force) {
    items = todoItems(); off = offline();
    if (!state.status || !todoReady()) { paint(q('#ht'), '<div class="sk sk-c"></div><div class="sk sk-c"></div>'); return }
    if (!force && (document.body.classList.contains('has-layer') || document.querySelector('.menu') || q('.slide.dragging'))) { dirty = true; return }
    dirty = false;
    const shown = expanded ? items : items.slice(0, 3), rest = items.length - shown.length;
    const html = shown.map(cardHtml).join('') + (rest > 0 ? `<button class="card hm-more-row" data-do="expand" data-k="expand"><b>${rest === 1 ? '1 autre' : rest + ' autres'}</b>${icon('chev', 'chev').s}</button>` : expanded && items.length > 3 ? `<button class="hm-fold" data-do="fold" data-k="fold">Réduire</button>` : '');
    /* focus : si l'élément actif disparaît avec sa carte (relancer, classer), il va au même bouton de la carte suivante, sinon au titre : jamais à body */
    const box = q('#ht'), act = document.activeElement, cards = [...box.querySelectorAll('.todo')], live = act && act !== document.body && box.contains(act);
    let mem = pend || (live ? { ci: cards.indexOf(act.closest('.todo')), kind: act.dataset.do || '', k: act.dataset.k || '' } : null);
    if (paint(box, html)) mountSliders();
    const lost = !document.activeElement || document.activeElement === document.body || !document.activeElement.isConnected;
    if (lost && !mem && last && !last.el.isConnected && Date.now() - last.t < 5000) mem = last;   // filet : le focus était dans une carte qui vient de disparaître
    if (mem && lost) { refocus(mem); pend = null; last = null }
  }
  /* rend le focus à la carte qui a pris la place de celle qui a disparu (même bouton, sinon premier bouton, sinon le titre) */
  function refocus(mem) {
    const box = q('#ht'), again = mem.k && box.querySelector(`[data-k="${CSS.escape(mem.k)}"]`), nx = [...box.querySelectorAll('.todo')][Math.max(0, mem.ci)];
    (again || nx?.querySelector(`[data-do="${mem.kind}"]`) || nx?.querySelector('button, a') || q('#hv .verdict'))?.focus?.({ preventScroll: true });
  }
  /* un bouton désactivé pendant son appel (Relancer) perd le focus un peu plus tard, parfois après le redessin : on le rend alors */
  root.addEventListener('focusout', e => { const t = e.target; if (e.relatedTarget || !q('#ht').contains(t) || !(t.disabled || !t.isConnected)) return; const mem = last; setTimeout(() => { if (mem && document.activeElement === document.body && Date.now() - mem.t < 6000) { refocus(mem); last = null } }, 80) });
  function itemOf(el) { const k = el.closest('[data-key]')?.dataset.key || el.dataset.key; return items.find(i => i.key === k) }
  async function openTab(id, tab) {
    await openTask(id); let n = 0; const t = setInterval(() => { const b = document.querySelector(`.drawer [data-tab="${tab}"]`); if (b) { clearInterval(t); b.click() } else if (++n > 30) clearInterval(t) }, 100);
  }
  function openItem(it) {
    if (it.kind === 'task') openTask(it.taskId); else if (it.kind === 'machine') openMachine(it.workerId); else if (it.kind === 'version') location.hash = '#/versions'; else if (it.href) location.hash = it.href;
  }
  async function doClasser(it) {
    try { await classer(it); toast('Classé.', 'ok') } catch (e) { toast(e.message, 'err') }
  }
  function itemMenu(btn, it) {
    const w = session.write, laterOk = true, list = [];
    if (it.kind === 'task' && w) list.push({ label: 'Relancer ailleurs', icon: 'elsewhere', run: () => placementDialog(it.taskId, false).catch(e => toast(e.message, 'err')) });
    if (it.kind === 'task') list.push({ label: 'Voir le journal', icon: 'logs', run: () => openTab(it.taskId, 'logs') });
    if (laterOk) list.push({ label: 'Reporter 1 h', icon: 'later', run: () => reporter(it, 3600) }, { label: 'Reporter 24 h', icon: 'later', run: () => reporter(it, 86400) });
    if (w) list.push({ label: 'Classer', icon: 'check', run: () => doClasser(it) });
    menu(btn, list);
  }
  let last = null;   // dernier élément de #ht qui a eu le focus (filet de sécurité : le focus perdu par un redessin est rendu même si aucun clic n'a prévenu)
  root.addEventListener('focusin', e => { const c = e.target.closest?.('#ht .todo'); if (c && q('#ht').contains(e.target)) last = { el: e.target, ci: [...q('#ht').querySelectorAll('.todo')].indexOf(c), kind: e.target.dataset?.do || '', k: e.target.dataset?.k || '', t: Date.now() } });
  let pend = null;   // focus à rendre après un redessin (le bouton cliqué est désactivé pendant l'appel : le navigateur lâche alors le focus)
  async function retry(it, btn) {
    if (busyKeys.has(it.key)) return; pend = { ci: [...q('#ht').querySelectorAll('.todo')].indexOf(btn.closest('.todo')), kind: 'retry', k: btn.dataset.k }; busyKeys.add(it.key); delete errs[it.key]; btn.disabled = true;
    try { await retryTask(it.taskId, it.placement); toast(`${it.title} relancée : en file.`, 'ok'); refreshAll() } catch (e) { errs[it.key] = 'Relance refusée : ' + e.message } finally { busyKeys.delete(it.key); drawTodo(true); drawVerdict(); pend = null }
  }
  function todoMenu(btn) {
    const list = []; if (session.write && items.length) list.push({ label: 'Tout classer', icon: 'check', run: async () => {
      if (!(await confirmDialog({ title: 'Tout classer', text: `${plural(items.length, 'élément disparaît', 'éléments disparaissent')} de la liste. Les tâches échouées restent visibles dans Tâches.`, ok: 'Tout classer' }))) return;
      try { await classerTout(items); toast('Tout est classé.', 'ok') } catch (e) { toast(e.message, 'err') } } });
    list.push({ label: 'Actualiser', icon: 'refresh', run: () => { refreshAll(); refreshTodo() } }); menu(btn, list);
  }

  /* ---------- En cours ---------- */
  const activeTasks = () => { const out = [], seen = new Set(); for (const w of state.status?.workers || []) for (const t of w.tasks || (w.task ? [w.task] : [])) if (!seen.has(t.id)) { seen.add(t.id); out.push({ ...t, wname: w.name, wid: w.id }) } return out };
  function mainTask(a) { return a.find(t => t.kind === 'ppo_train') || [...a].sort((x, y) => (progressOf({ ...y, params: {} }).frac || 0) - (progressOf({ ...x, params: {} }).frac || 0))[0] }
  async function loadFeat(a) {
    const m = mainTask(a); if (!m) { feat = { ...feat, id: '', task: null, rows: [] }; return } if (offline()) return;
    const changed = feat.id !== m.id; if (changed) feat = { id: m.id, task: null, rows: [], tAt: 0, mAt: 0, step: null, busy: false };
    if (feat.busy) return; const t0 = Date.now(), step = m.progress?.step ?? m.progress?.update ?? null; if (!changed && t0 - feat.tAt < 6000 && t0 - feat.mAt < 20000) return;
    feat.busy = true;
    try {
      if (changed || t0 - feat.tAt >= 6000) { feat.task = await api('/api/v1/tasks/' + encodeURIComponent(m.id)); feat.tAt = Date.now() }
      if (changed || t0 - feat.mAt >= 20000 || feat.step !== step) { feat.rows = await api('/api/v1/tasks/' + encodeURIComponent(m.id) + '/metrics?n=600').catch(() => feat.rows); feat.mAt = Date.now(); feat.step = step }
    } catch { } finally { feat.busy = false; drawRun() }
  }
  /* fin estimée : ['Fin vers', '15:58'] ou ['Fin dans', '14 h'], null si on ne peut pas l'estimer */
  function endOf(t, frac) {
    const now = Date.now() / 1000, st = t.started; if (!(frac && frac >= .02 && frac < 1 && st && now > st)) return null;
    const rem = (now - st) * (1 - frac) / frac; if (rem >= 2 * 86400) return null;
    return [rem < 86400 / 2 ? 'Fin vers' : 'Fin dans', rem < 43200 ? hhmm((now + rem) * 1000) : Math.round(rem / 3600) + ' h'];
  }
  /* Téléphone : quand plusieurs éléments à traiter repoussent le bloc « En cours » sous l'écran, la tâche principale tient en une ligne juste sous le verdict. */
  function drawNow(m) {
    if (!m || items.length < 2 || !todoReady()) { paint(q('#hl'), ''); return }
    const t = feat.id === m.id && feat.task ? feat.task : { ...m, params: {} }, p = progressOf(t), e = endOf(t, p.frac);
    const sub = [p.frac != null ? Math.round(p.frac * 100) + ' %' : (STATUS[m.status] || [m.status])[0], e ? (e[0] === 'Fin vers' ? 'fin ' : 'fin dans ') + e[1] : ''].filter(Boolean).join(' · ');   // court : le nom garde la place
    paint(q('#hl'), `<button class="hm-nowb" data-do="t-open" data-id="${esc(m.id)}" data-k="now">${glyph(STATUS_GLYPH[m.status] || 'running').s}<b>${esc(m.name || 'Tâche')}</b><span>${esc(sub)}</span>${icon('chev', 'chev').s}</button>`);
  }
  function heroHtml(m) {
    const t = feat.id === m.id && feat.task ? feat.task : { ...m, params: {} }, p = progressOf(t), now = Date.now() / 1000, frac = p.frac, n = v => Number(v).toLocaleString('fr-FR');
    const inner = frac != null ? `<span class="ring-n">${Math.round(frac * 100)}<small> %</small></span><span class="ring-s mono">${n(p.step)}/${n(p.total)}</span>` : p.step != null ? `<span class="ring-n sm">${n(p.step)}</span><span class="ring-s">étape</span>` : '';
    let end = ''; const e = endOf(t, frac);
    if (e) end = `<span class="k">${e[0]}</span><b class="h-end">${e[1]}</b>`;
    const key = METRICS.find(k => feat.rows.some(r => typeof r[k] === 'number')), series = key ? feat.rows.map(r => r[key]).filter(v => typeof v === 'number') : [];
    const band = series.length > 1 ? `<div class="h-band"><div class="hb-l"><span class="k">Taux de victoire</span><b>${esc(fmtMetric(key, series.at(-1)))}</b></div>${curve(series, 'Taux de victoire : ' + fmtMetric(key, series.at(-1)))}<div class="hb-r"><span class="k">Meilleur</span><b>${esc(fmtMetric(key, Math.max(...series)))}</b></div></div>` : '';
    const [sw] = STATUS[m.status] || [m.status], id = esc(m.id), qa = (ic, l, d, dis = false) => `<button class="qa${d === 't-suspend' ? ' admin-only' : ''}" data-do="${d}" data-id="${id}" ${dis ? 'disabled' : ''}><span class="orb">${icon(ic).s}</span><span class="qa-l">${l}</span></button>`;
    return `<article class="hero"><div class="h-top">${ring(124, 15, frac || 0, inner)}<div class="h-r"><h3 class="h-t"><button class="h-open" data-do="t-open" data-id="${id}" data-k="h-open">${esc(m.name || 'Tâche')}</button></h3>`
      + `<p class="h-st">${glyph(STATUS_GLYPH[m.status] || 'running').s}${esc(sw)} · ${esc(m.wname)}</p>${end}</div></div>${band}`
      + `<div class="h-acts">${qa('pause', 'Suspendre', 't-suspend', off || m.status === 'suspending')}${qa('chart', 'Métriques', 't-metrics')}${qa('logs', 'Journal', 't-logs')}${qa('expand', 'Ouvrir', 't-open')}</div></article>`;
  }
  function drawRun() {
    const S = state.status; if (!S) { paint(q('#hr'), ''); paint(q('#hl'), ''); return }
    const a = activeTasks(), m = mainTask(a), others = a.filter(t => !m || t.id !== m.id), T = S.tasks || {}, nq = (T.ready || 0) + (T.waiting || 0);
    let html = ''; drawNow(m);
    if (m) html += heroHtml(m);
    html += others.map(t => { const p = progressOf({ ...t, params: {} }), [sw] = STATUS[t.status] || [t.status], nn = v => Number(v).toLocaleString('fr-FR');
      return `<button class="card hm-row" data-do="t-open" data-id="${esc(t.id)}" data-k="r-${esc(t.id)}"><span class="pst p-ac">${glyph(STATUS_GLYPH[t.status] || 'running').s}</span><span class="mr-t"><b>${esc(t.name || 'Tâche')}</b><span>${esc(sw)} · ${esc(t.wname)}${p.frac != null ? ` · ${nn(p.step)}/${nn(p.total)} · ${Math.round(p.frac * 100)} %` : ''}</span></span>${icon('chev', 'chev').s}</button>` }).join('');
    if (nq) {
      const names = queue.slice(0, 2).map(t => t.name).filter(Boolean), more = nq - names.length, reasons = [...(S.waiting || []), ...(S.blocked || [])].map(x => x.reason).filter(Boolean);
      const sub = reasons[0] ? reasons[0] : names.length ? names.join(', ') + (more > 0 ? ` et ${more > 1 ? more + ' autres' : '1 autre'}` : '') : '';
      const raisonMoteur = /moteur/i.test(reasons.join(' ')), eng = session.write ? S.workers.find(w => w.online && engineBroken(w) && (raisonMoteur || /moteur/i.test(w.idle_reason || ''))) : null;   // le serveur donne le moteur comme raison d'attente : la machine concernée est lue dans ses données, pas devinée
      html += `<a class="card hm-q" href="#/taches?g=ready" data-k="q-link"><span class="pst p-neutral">${glyph('queue').s}</span><span class="mr-t"><b>${nq} en file</b>${sub ? `<span>${esc(sub)}</span>` : ''}</span>${icon('chev', 'chev').s}</a>` + (eng ? `<button class="btn sm hm-fix admin-only" data-do="fix-engine" data-wid="${esc(eng.id)}" data-k="fx-queue">${icon('tool').s}Réparer le moteur de ${esc(eng.name)}</button>` : '');
    }
    paint(q('#hr'), html ? `<div class="sec-h"><h2>En cours</h2></div>${html}` : '');
    loadFeat(a); loadQueue(nq);
  }
  async function loadQueue(nq) {
    const sig = nq + ':' + (state.status?.tasks?.ready || 0); if (!nq) { queue = []; return } if (offline()) return; if (sig === qSig && Date.now() - qAt < 30000) return; qSig = sig; qAt = Date.now();
    try { const rows = await api('/api/v1/tasks?status=ready,waiting&limit=20'); queue = rows.sort((x, y) => (x.waiting_since || 0) - (y.waiting_since || 0)); drawRun() } catch { }
  }

  /* ---------- Machines ---------- */
  const ORD = { offline: 0, stopping: 1, paused: 2, free: 3, partial: 4, busy: 5 };
  function drawMachines() {
    const S = state.status; if (!S) { paint(q('#hm'), '<div class="sk sk-c sk-tall"></div>'); return }
    const W = [...S.workers].sort((a, b) => ORD[pcState(a)] - ORD[pcState(b)]), on = S.workers.filter(w => w.online).length;
    if (!W.length) return paint(q('#hm'), `<div class="sec-h"><h2>Machines</h2></div><div class="card hm-none">${icon('server').s}<p>Aucun ordinateur</p>${session.write ? `<button class="btn pri admin-only" data-do="add-machine">${icon('plus').s}Ajouter un ordinateur</button>` : ''}</div>`);
    paint(q('#hm'), `<div class="sec-h"><h2>Machines</h2><span class="sec-m">${on} en ligne sur ${W.length}</span><a class="btn sm ghost" href="#/machines">Tout voir</a></div><div class="hm-tiles">${W.slice(0, 6).map(w => machineCard(w).s).join('')}</div>`);
  }

  function drawAll() { items = todoItems(); drawVerdict(); drawTodo(); drawRun(); drawMachines() }
  /* ---------- événements ---------- */
  const onClick = async e => {
    const b = e.target.closest('[data-do]'); if (!b) { const hero = e.target.closest('.hero'); if (hero && !e.target.closest('button,a')) { const m = mainTask(activeTasks()); if (m) openTask(m.id) } return }
    const d = b.dataset.do, it = itemOf(b);
    if (d === 'open' && it) return openItem(it);
    if (d === 'retry' && it) return retry(it, b);
    if (d === 'more' && it) return itemMenu(b, it);
    if (d === 'todo-menu') return todoMenu(b);
    if (d === 'expand') { expanded = true; return drawTodo(true) } if (d === 'fold') { expanded = false; return drawTodo(true) }
    if (d === 'add-machine') return addMachine();
    if (d === 'fix-engine') return repairRuntime(b.dataset.wid);
    const id = b.dataset.id;
    if (d === 't-open') return openTask(id);
    if (d === 't-metrics') return openTab(id, 'metrics'); if (d === 't-logs') return openTab(id, 'logs');
    if (d === 't-suspend') return taskControl('suspend', id).catch(x => toast(x.message, 'err'));
  };
  root.addEventListener('click', onClick);   // #view est partagé entre les pages : le retirer à la sortie, sinon chaque retour sur l'accueil double les actions
  const unsub = subscribeTodo(() => { drawTodo(); drawVerdict(); if (state.status) drawNow(mainTask(activeTasks())) });
  const onNet = () => { drawTodo(true); drawVerdict(); drawRun() };
  addEventListener('online', onNet); addEventListener('offline', onNet);
  const tick = setInterval(() => { if (!state.status) return; drawTodo(); drawVerdict() }, 3000);
  drawAll(); refreshTodo();
  return {
    update(w) {
      if (['status', 'delta', 'refresh'].includes(w)) { drawAll() }
      if (w === 'fresh') drawVerdict();
      if (w === 'alerts' || w === 'events') { drawTodo(); drawVerdict() }
    },
    destroy() { root.removeEventListener('click', onClick); clearInterval(tick); unsub(); removeEventListener('online', onNet); removeEventListener('offline', onNet); document.body.classList.remove('amb-alert') },
  };
}
