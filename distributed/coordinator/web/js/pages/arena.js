/* Parties : lecteur de replays (images REELLES de la carte capturees pendant les evaluations tracees), inspecteur de decisions et comparaison A/B,
   plus tournois round-robin (extension coordinateur ext_arena.py). Tout provient des fichiers `trace_*.json` remontes par le worker : rien n'est reconstitue.
   Trace format 1 : decisions seules. Format 2 : + images (`replay`) + inspecteur (`inspect` : propose / transmis / accepte / rejete / inconnu / effet observe). */
import { api, session } from '../api.js';
import { h, raw, esc, icon, toast, num } from '../util.js';
import { empty } from './shared.js';
import { toCsv } from '../stats.js';

const ui = { task: '', game: '', type: '', q: '', max: 120, cur: 0, playing: false, speed: 1, zoom: 1, px: 0.5, py: 0.5 };
const CATS = [['Attaque', t => t.startsWith('ATTACK') || t === 'CANCEL_ATTACK', '#ff7a88'], ['Mer', t => t === 'BOAT' || t === 'CANCEL_BOAT' || t === 'MOVE_WARSHIPS' || t === 'BUILD_Warship', '#7db9ff'], ['Construction', t => t.startsWith('BUILD_') && t !== 'BUILD_Warship' || t === 'UPGRADE', '#f5b955'],
  ['Nucléaire', t => t.startsWith('NUKE_'), '#b8a1ff'], ['Diplomatie', t => t.startsWith('ALLY_') || t.startsWith('EMBARGO') || t === 'TARGET_PLAYER' || t.startsWith('DONATE') || t === 'EMOJI', '#4ade9a'], ['Autre', () => true, '#7a8a9d']];
const catOf = t => CATS.findIndex(c => c[1](t));
const STATUS = { accepte: ['accepté', 'ok'], rejete: ['rejeté', 'err'], inconnu: ['inconnu', ''], non_transmis: ['non transmis', 'warn'] };
const cache = new Map(), decoded = new Map();
async function traceFile(sha) { if (!cache.has(sha)) cache.set(sha, await api('/api/v1/artifacts/' + sha).catch(() => null)); return cache.get(sha) }
const fr = (tr, t, p) => tr.fraction_types?.includes(t) ? Math.round(tr.fracs[p] * 100) + ' %' : t === 'EMOJI' ? 'emoji ' + p : '';
export const describe = (tr, a) => { const t = tr.types[a[0]] || ('type ' + a[0]), f = fr(tr, t, a[2]); return t.replaceAll('_', ' ') + (a[1] ? ' · cible #' + a[1] : '') + (f ? ' · ' + f : '') };
/** Premiere decision (indice) ou les deux agents divergent ; null si identiques sur la partie commune. Fonction pure, testee. */
export function firstDivergence(sa, sb) {
  const n = Math.min(sa.length, sb.length);
  for (let i = 0; i < n; i++) if (sa[i][0] !== sb[i][0] || JSON.stringify(sa[i][2]) !== JSON.stringify(sb[i][2])) return i;
  return sa.length === sb.length ? null : n;
}
function timeline(el, tr, steps, color, cur) {
  const W = Math.max(360, el.clientWidth || 700), H = 150, L = 92, R = 12, T = 8, B = 22, max = Math.max(1, ...steps.map(s => s[0])), X = x => L + x / max * (W - L - R), rows = CATS.length, rh = (H - T - B) / rows;
  const ticks = [];
  for (const s of steps) for (const a of s[2]) { const c = catOf(tr.types[a[0]] || ''); ticks.push(`<line x1="${X(s[0]).toFixed(1)}" x2="${X(s[0]).toFixed(1)}" y1="${(T + c * rh + 2).toFixed(1)}" y2="${(T + (c + 1) * rh - 2).toFixed(1)}" stroke="${CATS[c][2]}" stroke-width="2"/>`) }
  const prog = steps.map(s => `${X(s[0]).toFixed(1)},${(H - B - s[1] * (H - T - B)).toFixed(1)}`).join(' ');
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Chronologie des décisions : ${steps.length} décisions, progression finale ${steps.length ? Math.round(steps.at(-1)[1] * 100) : 0} %" style="cursor:pointer">${CATS.map((c, i) => `<text x="${L - 8}" y="${T + i * rh + rh / 2 + 4}" text-anchor="end" font-size="11" fill="var(--fg3)">${c[0]}</text><line x1="${L}" x2="${W - R}" y1="${T + (i + 1) * rh}" y2="${T + (i + 1) * rh}" stroke="var(--line)"/>`).join('')}${ticks.join('')}<polyline points="${prog}" fill="none" stroke="var(--fg2)" stroke-width="1.5" stroke-dasharray="4 3" opacity=".8"/><line class="tl-cur" x1="${X(cur || 0)}" x2="${X(cur || 0)}" y1="${T}" y2="${H - B}" stroke="var(--fg)" stroke-width="1.5"/><text x="${L}" y="${H - 6}" font-size="11" fill="var(--fg3)">décision 0</text><text x="${W - R}" y="${H - 6}" text-anchor="end" font-size="11" fill="var(--fg3)">${max}</text></svg><div class="sub">Trait pointillé : progression mesurée (0 → 100 %). Chaque trait coloré = une action décidée. Cliquez pour placer le lecteur.</div>`;
  el._x = { L, R, W, max };
}
const tlMove = (el, d) => { const x = el?._x; if (!x) return; const l = el.querySelector('.tl-cur'); const v = (x.L + Math.min(d, x.max) / x.max * (x.W - x.L - x.R)).toFixed(1); l?.setAttribute('x1', v); l?.setAttribute('x2', v) };
const tlPick = (el, ev) => { const x = el._x, r = el.querySelector('svg').getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * x.W; return Math.max(0, Math.min(x.max, Math.round((px - x.L) / (x.W - x.L - x.R) * x.max))) };

/* ---------- replays : decodage et rendu (fonctions pures exportees, testees sous Node) ---------- */
/** Image compacte (base64 de zlib de paires uint16 LE (longueur, code)) -> Uint16Array gw*gh de codes (0 eau, 1 terre libre, k>=2 joueur smallID k-2). */
export async function decodeOwners(b64, gw, gh) {
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const rawb = new Uint8Array(await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
  const out = new Uint16Array(gw * gh), dv = new DataView(rawb.buffer); let o = 0;
  for (let i = 0; i + 3 < rawb.length; i += 4) { const n = dv.getUint16(i, true); out.fill(dv.getUint16(i + 2, true), o, o + n); o += n }
  if (o !== gw * gh) throw new Error(`image incohérente : ${o} ≠ ${gw}×${gh}`);
  return out;
}
/** Indice de la derniere image prise a la decision d ou avant (0 si aucune). */
export function frameAt(frames, d) { let lo = 0, hi = frames.length - 1, r = 0; while (lo <= hi) { const m = (lo + hi) >> 1; if (frames[m].d <= d) { r = m; lo = m + 1 } else hi = m - 1 } return r }
export function colorOf(code, self) {
  if (code === 0) return [22, 44, 72]; if (code === 1) return [78, 86, 76]; if (code === self) return [255, 212, 60];
  const hue = (code * 137.508) % 360, s = .55, l = .52, k = n => (n + hue / 30) % 12, a = s * Math.min(l, 1 - l), f = n => Math.round(255 * (l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))));
  return [f(0), f(8), f(4)];
}
async function ownersOf(key, f, rp) { const k = key + '|' + f.d + '|' + f.t; if (!decoded.has(k)) decoded.set(k, decodeOwners(f.own, rp.gw, rp.gh)); return decoded.get(k) }

function player(view) {
  /* view = { cv, tip, rp, key, name } ; rend l'image courante avec zoom/deplacement ; survol = joueur sous le curseur. */
  const { cv, rp } = view, ctx = cv.getContext('2d'), off = document.createElement('canvas'); off.width = rp.gw; off.height = rp.gh; const octx = off.getContext('2d'), img = octx.createImageData(rp.gw, rp.gh);
  let owners = null, frame = null, seq = 0;
  async function show(d) {
    const s = ++seq, fi = frameAt(rp.frames, d), f = rp.frames[fi]; if (!f) return; const o = await ownersOf(view.key, f, rp).catch(() => null); if (s !== seq || !o) return;
    owners = o; frame = f; const px = img.data, cols = new Map();
    for (let i = 0; i < o.length; i++) { const c = o[i]; let col = cols.get(c); if (!col) { col = colorOf(c, rp.self); cols.set(c, col) } px[i * 4] = col[0]; px[i * 4 + 1] = col[1]; px[i * 4 + 2] = col[2]; px[i * 4 + 3] = 255 }
    octx.putImageData(img, 0, 0); paint(); view.onFrame?.(f, fi);
  }
  function geom() { const W = cv.width, H = cv.height, s = Math.min(W / rp.gw, H / rp.gh) * ui.zoom, ox = W / 2 - ui.px * rp.gw * s, oy = H / 2 - ui.py * rp.gh * s; return { s, ox, oy } }
  function paint() {
    const { s, ox, oy } = geom(); ctx.fillStyle = '#0d1826'; ctx.fillRect(0, 0, cv.width, cv.height); ctx.imageSmoothingEnabled = false; ctx.drawImage(off, ox, oy, rp.gw * s, rp.gh * s);
    if (!frame) return; const sx = rp.gw / rp.W, sy = rp.gh / rp.H, ut = view.unitTypes || [];
    for (const [code, t, x, y] of frame.u) {
      const X = ox + (x * sx + .5) * s, Y = oy + (y * sy + .5) * s, name = ut[t] || '', sea = name === 'Transport' || name === 'Warship', bomb = /Bomb|MIRV/.test(name), r = Math.max(2, Math.min(6, s * .9));
      ctx.fillStyle = bomb ? '#ff4d6d' : sea ? '#e8f4ff' : 'rgba(20,20,20,.75)'; ctx.strokeStyle = code === rp.self ? '#ffd43c' : '#000'; ctx.lineWidth = 1;
      ctx.beginPath(); if (sea) { ctx.moveTo(X, Y - r); ctx.lineTo(X + r, Y + r); ctx.lineTo(X - r, Y + r) } else ctx.rect(X - r / 2, Y - r / 2, r, r); ctx.closePath(); ctx.fill(); ctx.stroke();
    }
  }
  function cellAt(ev) { const r = cv.getBoundingClientRect(), { s, ox, oy } = geom(), x = Math.floor(((ev.clientX - r.left) * cv.width / r.width - ox) / s), y = Math.floor(((ev.clientY - r.top) * cv.height / r.height - oy) / s); return x >= 0 && y >= 0 && x < rp.gw && y < rp.gh ? [x, y] : null }
  let drag = null;
  cv.onmousemove = ev => {
    if (drag) { const { s } = geom(); ui.px = drag[2] - (ev.clientX - drag[0]) * cv.width / cv.getBoundingClientRect().width / (rp.gw * s); ui.py = drag[3] - (ev.clientY - drag[1]) * cv.height / cv.getBoundingClientRect().height / (rp.gh * s); view.repaintAll(); return }
    const c = cellAt(ev); if (!c || !owners || !frame) { view.tip.hidden = true; return } const code = owners[c[1] * rp.gw + c[0]];
    const p = frame.p.find(r => r[0] === code); view.tip.hidden = false; view.tip.textContent = code === 0 ? 'Eau' : code === 1 ? 'Terre sans propriétaire' : `${rp.names[code] || 'joueur ' + (code - 2)}${code === rp.self ? ' (agent)' : ''}${p ? ` · ${num(p[1])} cases · ${num(p[2])} troupes · ${num(p[3])} or${p[5] ? ' · allié' : ''}${p[4] ? '' : ' · éliminé'}` : ''}`;
    view.tip.dataset.code = code;
  };
  cv.onmouseleave = () => { view.tip.hidden = true; drag = null };
  cv.onmousedown = ev => { drag = [ev.clientX, ev.clientY, ui.px, ui.py] }; cv.onmouseup = () => { drag = null };
  cv.onwheel = ev => { ev.preventDefault(); ui.zoom = Math.max(1, Math.min(12, ui.zoom * (ev.deltaY < 0 ? 1.25 : 0.8))); view.repaintAll() };
  return { show, paint, cellAt, get owners() { return owners } };
}

function inspectCell(ins) {
  if (!ins) return h`<span class="badge">inconnu</span> <span class="dim">trace sans inspecteur (format 1)</span>`;
  const [lab, cls] = STATUS[ins.s] || [ins.s, ''], it = ins.it || {}, fx = ins.fx || {}, bits = [];
  if (it.troops != null) bits.push(`troupes demandées ${num(it.troops)}`); if (it.gold != null) bits.push(`or ${num(it.gold)}`);
  if (fx.troupes_observees != null) bits.push(`troupes observées ${num(fx.troupes_observees)}`); if (fx.renfort_observe != null) bits.push(`renfort observé ${num(fx.renfort_observe)}`);
  if (fx.transport != null) bits.push(`transport #${fx.transport} lancé en (${fx.position})`); if (fx.unite != null) bits.push(`${fx.type} #${fx.unite} en (${fx.position})`);
  if (fx.niveau) bits.push(`niveau ${fx.niveau.join(' → ')}`); if (fx.alliance) bits.push('alliance formée'); if (fx.bateaux) bits.push(`bateaux ${fx.bateaux.join(' → ')}`);
  const tgt = it.targetID !== undefined ? (it.targetID ? 'joueur ' + it.targetID : 'terre neutre') : it.recipient || it.target || '';
  return h`<span class="badge ${cls}" title="${ins.tx ? 'transmis au moteur' : 'non transmis'}">${lab}</span> <span class="mono">${it.type || ''}${tgt ? ' → ' + tgt : ''}</span> <span class="dim">${bits.join(' · ')}${bits.length ? ' — ' : ''}${ins.why || ''}</span>`;
}

function tournaments(el, tasks) {
  const paired = tasks.filter(t => t.kind === 'paired_eval');
  api('/api/v1/x/arena/tournaments').then(r => {
    const ts = r.tournaments || [];
    el.innerHTML = String(h`<div class="card-h"><h2>Duels et tournois</h2><span class="sub">round-robin depuis une évaluation appariée existante · classement calculé uniquement sur les duels terminés</span></div>
      ${ts.length ? ts.map(t => h`<div style="margin-bottom:12px"><b>${t.name}</b> <span class="sub">${t.termines}/${t.duels.length} duels terminés · base ${t.base_task}</span>
        <div class="tbl-wrap"><table class="t"><thead><tr><th>Rang</th><th>Agent</th><th>Points</th><th>G/N/P</th><th>Victoires appariées</th><th>En attente</th></tr></thead><tbody>${t.classement.map(x => h`<tr><td>${x.rang ?? '—'}</td><td class="mono">${x.agent}</td><td>${x.points}</td><td>${x.gagnes}/${x.nuls}/${x.perdus}</td><td>${x.parties ? `${x.victoires}/${x.parties}` : '—'}</td><td>${x.en_attente}</td></tr>`)}</tbody></table></div></div>`) : h`<p class="sub">Aucun tournoi.</p>`}
      ${session.write && paired.length ? h`<div class="ff"><label class="f">Évaluation de base<select id="tb">${paired.map(t => h`<option value="${t.id}">${t.name || t.id}</option>`)}</select></label><label class="f">Agents (séparés par des virgules : teacher, random, empreinte de checkpoint)<input id="tg" value="teacher,random"></label><label class="f">Nom<input id="tn" value="Tournoi"></label><button class="btn" id="tc">${icon('plus')}Créer le tournoi</button></div>` : ''}`);
    el.querySelector('#tc')?.addEventListener('click', async () => {
      try { const agents = el.querySelector('#tg').value.split(',').map(s => s.trim()).filter(Boolean); const r = await api('/api/v1/x/arena/tournaments', { name: el.querySelector('#tn').value, base_task: el.querySelector('#tb').value, agents }); toast(`${r.duels} duel(s) créé(s).`, 'ok'); tournaments(el, tasks) } catch (e) { toast(e.message, 'err') }
    });
  }).catch(() => { el.innerHTML = '' });
}


/* ---- Spectateur en direct (ext_live.py) : derniere image d'une evaluation tracee EN COURS (sondage 5 s ; la demande expire sans spectateur) ---- */
const lv = { task: '', timer: null, rp: null, view: null, p: null, n: 0 };
const liveAge = a => a == null ? '' : a < 60 ? Math.round(a) + ' s' : Math.round(a / 60) + ' min';
function liveSection(el, tasks) {
  const running = tasks.filter(t => ['eval', 'paired_eval'].includes(t.kind) && ['leased', 'running'].includes(t.status) && +(t.params?.trace || 0) > 0);
  if (lv.task && !running.some(t => t.id === lv.task)) liveStop(el, false);
  if (!running.length && !lv.task) { el.hidden = true; el.innerHTML = ''; return }
  el.hidden = false;
  if (!el.querySelector('#lvb')) el.innerHTML = `<div class="card-h"><h2>En direct</h2><span class="sub">dernière image de la partie tracée, au plus une toutes les ~10 s ; rien n’est envoyé tant que personne ne regarde</span></div><div id="lvb" class="row" style="gap:8px;flex-wrap:wrap"></div><div id="lvs" hidden><div class="row" style="gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0"><span class="badge" id="lvf" role="status">en attente de la première image…</span><span class="sub" id="lvi"></span></div><div style="position:relative"><canvas id="lvc" width="640" height="400" style="width:100%;border-radius:6px;background:#0d1826;touch-action:none"></canvas><div class="rpt mono" id="lvt" hidden style="position:absolute;left:8px;bottom:8px;background:var(--bg2);padding:3px 6px;border-radius:4px;font-size:12px;max-width:95%"></div></div></div>`;
  el.querySelector('#lvb').innerHTML = String(h`${running.map(t => h`<button class="btn sm lvgo" data-t="${t.id}" ${session.write ? '' : raw('disabled title="Réservé aux administrateurs"')} aria-pressed="${t.id === lv.task}">${icon('play')} ${t.id === lv.task ? 'En direct : ' : 'Regarder en direct : '}${t.name || t.id}</button>`)}${lv.task ? h`<button class="btn sm" id="lvx">Arrêter le direct</button>` : ''}`);
  el.querySelectorAll('.lvgo').forEach(b => b.onclick = () => liveStart(el, b.dataset.t)); el.querySelector('#lvx')?.addEventListener('click', () => liveStop(el, true));
}
async function liveStart(el, id) {
  try { await api(`/api/v1/x/live/${id}/start`, {}) } catch (e) { toast(e.message, 'err'); return }
  lv.task = id; lv.rp = null; lv.p = null; lv.n = 0; el.querySelector('#lvs').hidden = false; clearInterval(lv.timer); lv.timer = setInterval(() => livePoll(el), 5000); livePoll(el);
  el.querySelectorAll('.lvgo').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.t === id)));
  if (!el.querySelector('#lvx')) { const x = document.createElement('button'); x.className = 'btn sm'; x.id = 'lvx'; x.textContent = 'Arrêter le direct'; x.onclick = () => liveStop(el, true); el.querySelector('#lvb').append(x) }
}
async function liveStop(el, tell) {
  clearInterval(lv.timer); lv.timer = null; const id = lv.task; lv.task = ''; lv.rp = null; lv.p = null; if (id && tell) api(`/api/v1/x/live/${id}/stop`, {}).catch(() => { });
  const s = el.querySelector('#lvs'); if (s) s.hidden = true; el.querySelectorAll('.lvgo').forEach(b => b.setAttribute('aria-pressed', 'false')); el.querySelector('#lvx')?.remove();
}
async function livePoll(el) {
  const id = lv.task; if (!id) return; let r; const fb = el.querySelector('#lvf'), info = el.querySelector('#lvi');
  try { r = await api(`/api/v1/x/live/${id}`) } catch (e) { fb.textContent = 'coordinateur injoignable'; fb.className = 'badge err'; return }
  if (id !== lv.task) return;
  if (!r.running) { fb.textContent = 'tâche terminée'; fb.className = 'badge'; info.textContent = 'Le direct s’arrête avec la tâche ; le replay complet sera disponible plus bas.'; clearInterval(lv.timer); lv.timer = null; return }
  const f = r.frame; if (!f) { fb.textContent = 'en attente de la première image…'; fb.className = 'badge warn'; return }
  const age = r.age_s, stale = age > (r.stale_after_s || 40); fb.textContent = (stale ? 'image ancienne : ' : 'à jour : ') + 'il y a ' + liveAge(age); fb.className = 'badge ' + (stale ? 'warn' : 'ok');
  if (f.too_big) { info.textContent = `Image trop volumineuse pour le direct (${f.too_big} octets > 16 Ko) : non envoyée.`; return }
  const rp = { gw: f.gw, gh: f.gh, W: f.W, H: f.H, self: f.self, names: f.names, frames: [{ ...f.frame, d: 0 }] }; const cv = el.querySelector('#lvc');
  cv.height = Math.round(640 * Math.min(1.2, Math.max(.35, f.gh / f.gw)));
  if (!lv.p || lv.rp?.gw !== rp.gw || lv.rp?.gh !== rp.gh) { lv.rp = rp; lv.view = { cv, tip: el.querySelector('#lvt'), rp, key: 'live', unitTypes: f.unit_types, repaintAll: () => lv.p?.paint() }; lv.p = player(lv.view) } else Object.assign(lv.rp, rp);
  lv.view.key = 'live|' + id + '|' + (++lv.n); for (const k of [...decoded.keys()]) if (k.startsWith('live|')) decoded.delete(k);
  await lv.p.show(0).catch(() => { }); const me = f.frame.p.find(q => q[0] === f.self);
  info.textContent = `partie #${f.game ?? '?'} · décision ${f.frame.d} · tick ${f.frame.t}${me ? ` · agent : ${num(me[1])} cases, ${num(me[2])} troupes, ${num(me[3])} or` : ''} · ${f.frame.u.length} unités visibles · reçue ${new Date(r.received * 1000).toLocaleTimeString()}`;
}

export function mount(root) {
  root.innerHTML = `<section class="card" id="alive" hidden></section><div class="card" id="ah"></div><div id="av" class="grid" style="gap:14px"></div><section class="card" id="atn" style="margin-top:14px"></section>`;
  const q = s => root.querySelector(s); let tasks = [], arts = [], busy = 0, timer = null, views = [], seek = () => { };
  async function load() { try { [tasks, arts] = await Promise.all([api('/api/v1/tasks?limit=500'), api('/api/v1/artifacts')]) } catch (e) { q('#ah').innerHTML = `<p class="err">${esc(e.message)}</p>`; return } liveSection(q('#alive'), tasks); draw(); tournaments(q('#atn'), tasks) }
  async function draw() {
    const v = ++busy, withTrace = tasks.filter(t => ['eval', 'paired_eval'].includes(t.kind) && arts.some(a => a.task_id === t.id && a.kind === 'trace'));
    if (!withTrace.length) { q('#ah').innerHTML = String(h`<div class="card-h"><h2>Parties et décisions</h2></div>${empty('Aucune partie enregistrée. Créez une évaluation avec « Parties dont les décisions sont enregistrées » > 0 : le worker remonte alors la suite exacte des décisions de ces parties, des images de la carte et l’inspecteur d’actions.', 'flask')}`); q('#av').innerHTML = ''; return }
    if (!withTrace.some(t => t.id === ui.task)) ui.task = withTrace[0].id; const task = withTrace.find(t => t.id === ui.task);
    const files = []; for (const a of arts.filter(a => a.task_id === task.id && a.kind === 'trace')) { const d = await traceFile(a.sha); if (d) files.push({ name: (a.name || '').replace(/^trace_|\.json$/g, ''), d, sha: a.sha }) }
    if (v !== busy) return; files.sort((x, y) => x.name.localeCompare(y.name));
    const A = files[0]; if (!A) { q('#ah').innerHTML = '<p class="err">Fichier de traces illisible.</p>'; return }
    const ids = Object.keys(A.d.games); if (!ids.includes(ui.game)) { ui.game = ids[0]; ui.cur = 0 } const g = A.d.games[ui.game], B = files.find(f => f !== A && f.d.games[ui.game]);
    q('#ah').innerHTML = String(h`<div class="card-h"><h2>Parties et décisions</h2><span class="sub">traces enregistrées par le worker · ${ids.length} partie(s) par agent · format ${A.d.format || 1}</span></div><div class="ff"><label class="f">Évaluation<select id="at">${withTrace.map(t => h`<option value="${t.id}" ${t.id === ui.task ? raw('selected') : ''}>${t.name || t.id}</option>`)}</select></label><label class="f">Partie<select id="ag">${ids.map(i => { const x = A.d.games[i]; return h`<option value="${i}" ${i === ui.game ? raw('selected') : ''}>#${i} · ${x.cfg.map} · ${x.cfg.difficulty} · ${x.win ? 'victoire' : 'défaite'}</option>` })}</select></label></div>`);
    const steps = g.steps, ins = g.inspect || null, flat = steps.flatMap((s, si) => s[2].map((a, ai) => ({ step: s[0], prog: s[1], a, label: describe(A.d, a), type: A.d.types[a[0]], ins: ins ? ins[si]?.[0]?.[ai] : undefined, ctx: ins ? ins[si]?.[1] : null })));
    const types = [...new Set(flat.map(x => x.type))].sort(), counts = Object.fromEntries(types.map(t => [t, flat.filter(x => x.type === t).length])), needle = ui.q.toLowerCase(), rows = flat.filter(x => (!ui.type || x.type === ui.type) && (!needle || x.label.toLowerCase().includes(needle)));
    const div = B ? firstDivergence(steps, B.d.games[ui.game].steps) : undefined, gB = B?.d.games[ui.game], reps = [[A, g], ...(B && gB.replay ? [[B, gB]] : [])].filter(x => x[1].replay?.frames?.length);
    const scount = ins ? Object.fromEntries(Object.keys(STATUS).map(k => [k, flat.filter(x => x.ins?.s === k).length])) : null, maxD = Math.max(1, ...steps.map(s => s[0]), ...reps.flatMap(r => r[1].replay.frames.map(f => f.d)));
    q('#av').innerHTML = String(h`<section class="card"><div class="card-h"><h2>Partie #${ui.game}</h2><span class="badge ${g.win ? 'ok' : ''}">${g.win ? 'victoire' : 'défaite'}</span><span class="sub">${g.cfg.map} · ${g.cfg.difficulty} · ${g.cfg.bots} bots · issue : ${g.end || 'indisponible'} · progression finale ${g.progress == null ? 'indisponible' : Math.round(g.progress * 100) + ' %'} · ${steps.length} décisions</span></div>
      <div class="chart" id="tl"></div><div class="row" style="margin-top:8px">${raw(CATS.map(c => `<span class="badge"><span style="color:${c[2]}">━</span> ${esc(c[0])} ${flat.filter(x => catOf(x.type) === CATS.indexOf(c)).length}</span>`).join(''))}</div></section>
      <section class="card" id="rp"><div class="card-h"><h2>Replay</h2><span class="sub">${reps.length ? `images réelles de la carte (propriétaire par bloc, ${reps[0][1].replay.gw}×${reps[0][1].replay.gh}) · ${reps.map(r => `${r[0].name} : ${r[1].replay.frames.length} images`).join(' · ')}` : ''}</span></div>
        ${reps.length ? h`<div class="row" style="gap:8px;align-items:center;flex-wrap:wrap"><button class="btn sm" id="rpp" aria-label="Lecture / pause">${icon(ui.playing ? 'pause' : 'play')}</button><input type="range" id="rps" min="0" max="${maxD}" value="${Math.min(ui.cur, maxD)}" style="flex:1;min-width:160px" aria-label="Décision"><span class="mono" id="rpd"></span><select id="rpv" aria-label="Vitesse">${[0.5, 1, 2, 4].map(x => h`<option value="${x}" ${x === ui.speed ? raw('selected') : ''}>×${x}</option>`)}</select><button class="btn sm" id="rzi" aria-label="Zoom avant">+</button><button class="btn sm" id="rzo" aria-label="Zoom arrière">−</button><button class="btn sm" id="rz0">1:1</button></div>
          <div class="grid ${reps.length > 1 ? 'g2' : ''}" style="margin-top:10px">${reps.map((r, i) => h`<div style="position:relative"><div class="sub">${r[0].name}${r[1].win ? ' · victoire' : ''}</div><canvas class="rpc" data-i="${i}" width="640" height="${Math.round(640 * Math.min(1.2, Math.max(.35, r[1].replay.gh / r[1].replay.gw)))}" style="width:100%;border-radius:6px;background:#0d1826;touch-action:none"></canvas><div class="rpt mono" hidden style="position:absolute;left:8px;bottom:8px;background:var(--bg2);padding:3px 6px;border-radius:4px;font-size:12px;max-width:95%"></div><div class="sub rpi"></div></div>`)}</div>
          <p class="sub">Jaune : l’agent. Triangles clairs : transports et navires de guerre ; carrés : structures ; rouge : bombes. Molette : zoom, glisser : déplacer. Navires marchands et trains exclus pour borner la taille. ${reps[0][0].d.replay_meta?.surcout ? `Surcoût de capture mesuré : ${reps[0][0].d.replay_meta.surcout.ms_par_image} ms/image, ${Math.round(reps[0][0].d.replay_meta.surcout.part_du_temps_mur * 1000) / 10} % du temps de l’évaluation.` : ''}</p>`
        : h`<p class="sub">Pas d’images dans cette trace (format ${A.d.format || 1}) : les traces produites par un worker à jour (eval2 --trace N, images toutes les 5 décisions par défaut) contiennent le replay.</p>`}</section>
      ${B ? h`<section class="card"><div class="card-h"><h2>Comparaison des deux agents sur la même partie</h2><span class="sub">${A.name} contre ${B.name}</span></div><div class="grid g2"><div><div class="sub">${A.name}</div><div class="chart" id="tla"></div></div><div><div class="sub">${B.name}</div><div class="chart" id="tlb"></div></div></div>
        <p style="margin-top:10px">${div == null ? 'Les deux agents ont pris exactement les mêmes décisions.' : h`Première divergence à la décision <b>${steps[div]?.[0] ?? gB.steps[div]?.[0]}</b> : <span class="mono">${steps[div] ? steps[div][2].map(a => describe(A.d, a)).join(' + ') || 'aucune action' : 'fin de partie'}</span> contre <span class="mono">${gB.steps[div] ? gB.steps[div][2].map(a => describe(B.d, a)).join(' + ') || 'aucune action' : 'fin de partie'}</span>.`}</p>
        <p class="sub">Les parties sont jouées sur la même carte, la même graine et les mêmes bots ; après la première divergence les états diffèrent, la suite n’est plus comparable décision par décision.</p></section>` : ''}
      <section class="card"><div class="card-h"><h2>Décisions</h2><span class="sub">${rows.length} action(s) sur ${flat.length}${scount ? ` · accepté ${scount.accepte} · rejeté ${scount.rejete} · inconnu ${scount.inconnu} · non transmis ${scount.non_transmis}` : ''}</span></div><div class="bar-tools" style="margin-bottom:10px"><div class="seg" id="ty" role="group" aria-label="Type d’action"><button data-t="" aria-pressed="${ui.type === ''}">Tous</button>${types.map(t => `<button data-t="${esc(t)}" aria-pressed="${ui.type === t}">${esc(t.replaceAll('_', ' '))} <span class="dim">${counts[t]}</span></button>`).join('')}</div><input id="aq" type="search" placeholder="Filtrer…" value="${esc(ui.q)}" style="max-width:220px" aria-label="Filtrer"><span class="sp"></span><button class="btn sm" id="ax">${icon('down')}CSV</button></div>
        <div class="tbl-wrap" style="max-height:48vh"><table class="t"><thead><tr><th>Décision</th><th>Progression</th><th>Action proposée</th><th>Transmis · verdict · effet observé</th></tr></thead><tbody id="arows">${rows.slice(0, ui.max).map(x => h`<tr data-d="${x.step}" style="cursor:pointer"><td>${x.step}</td><td>${Math.round(x.prog * 100)} %</td><td>${x.label}</td><td>${inspectCell(x.ins)}${x.ctx ? h` <span class="dim">(ΔT ${num(x.ctx.dT)} · Δor ${num(x.ctx.dG)} · Δcases ${num(x.ctx.dC)})</span>` : ''}</td></tr>`)}</tbody></table></div>${rows.length > ui.max ? h`<div class="row" style="margin-top:8px"><button class="btn sm" id="am">Afficher plus</button></div>` : ''}<p class="sub" style="margin-top:6px">« Accepté » = effet attendu OBSERVÉ dans l’état du moteur après la fenêtre de décision (le moteur ne renvoie aucun accusé par ordre) ; « inconnu » = non observable ; « rejeté » = refus exposé par le moteur ; « non transmis » = action proposée non convertible en ordre. La cible est l’indice du candidat légal proposé à cette décision.</p></section>`);
    const tls = [[q('#tl'), A.d, steps]]; if (B) tls.push([q('#tla'), A.d, steps], [q('#tlb'), B.d, gB.steps]);
    for (const [el, tr, st] of tls) { timeline(el, tr, st, null, ui.cur); el.onclick = ev => seek(tlPick(el, ev)) }
    views = [...root.querySelectorAll('canvas.rpc')].map(cv => { const [F, G] = reps[+cv.dataset.i], vw = { cv, tip: cv.parentElement.querySelector('.rpt'), rp: G.replay, key: F.sha + '|' + ui.game, unitTypes: F.d.replay_meta?.unit_types, repaintAll: () => views.forEach(x => x.p.paint()) };
      vw.onFrame = (f) => { const me = f.p.find(r => r[0] === G.replay.self); cv.parentElement.querySelector('.rpi').textContent = `image décision ${f.d} · tick ${f.t}${f.fin ? ' (finale)' : ''}${me ? ` · agent : ${num(me[1])} cases, ${num(me[2])} troupes, ${num(me[3])} or` : ''} · ${f.u.length} unités visibles` }; vw.p = player(vw); return vw });
    seek = d => { ui.cur = Math.max(0, Math.min(maxD, d)); const s = q('#rps'); if (s) s.value = ui.cur; const lab = q('#rpd'); if (lab) lab.textContent = `décision ${ui.cur} / ${maxD}`; views.forEach(x => x.p.show(ui.cur)); tls.forEach(([el]) => tlMove(el, ui.cur));
      root.querySelectorAll('#arows tr').forEach(tr => { tr.style.background = +tr.dataset.d === ui.cur ? 'rgba(255,212,60,.14)' : '' }) };
    seek(ui.cur);
    const play = on => { ui.playing = on; clearInterval(timer); const b = q('#rpp'); if (b) b.innerHTML = String(icon(on ? 'pause' : 'play')); if (!on || !reps.length) return; const fr0 = reps[0][1].replay.frames;
      timer = setInterval(() => { const i = frameAt(fr0, ui.cur), nx = fr0[i + 1]; if (!nx) { play(false); return } seek(nx.d) }, 500 / ui.speed) };
    q('#rpp')?.addEventListener('click', () => play(!ui.playing)); q('#rps')?.addEventListener('input', e => seek(+e.target.value)); q('#rpv')?.addEventListener('change', e => { ui.speed = +e.target.value; if (ui.playing) play(true) });
    const zoom = z => { ui.zoom = z; if (z === 1) { ui.px = .5; ui.py = .5 } views.forEach(x => x.p.paint()) };
    q('#rzi')?.addEventListener('click', () => zoom(Math.min(12, ui.zoom * 1.5))); q('#rzo')?.addEventListener('click', () => zoom(Math.max(1, ui.zoom / 1.5))); q('#rz0')?.addEventListener('click', () => zoom(1));
    if (ui.playing) play(true);
    q('#arows').onclick = e => { const tr = e.target.closest('tr[data-d]'); if (tr) seek(+tr.dataset.d) };
    q('#at').onchange = e => { ui.task = e.target.value; ui.game = ''; draw() }; q('#ag').onchange = e => { ui.game = e.target.value; ui.max = 120; ui.cur = 0; draw() };
    q('#ty').onclick = e => { const b = e.target.closest('[data-t]'); if (b) { ui.type = b.dataset.t; draw() } }; q('#aq').onchange = e => { ui.q = e.target.value; draw() }; q('#am')?.addEventListener('click', () => { ui.max += 400; draw() });
    q('#ax').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([toCsv(rows.map(x => ({ partie: ui.game, decision: x.step, progression: x.prog, type: x.type, cible: x.a[1], parametre: x.a[2], libelle: x.label, statut: x.ins?.s ?? 'inconnu', transmis: x.ins ? x.ins.tx : '', effet: x.ins?.fx ? JSON.stringify(x.ins.fx) : '', explication: x.ins?.why ?? '' })), ['partie', 'decision', 'progression', 'type', 'cible', 'parametre', 'libelle', 'statut', 'transmis', 'effet', 'explication'])], { type: 'text/csv' })); a.download = `partie-${ui.game}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000) };
  }
  load(); let t = null; return { update(w) { if (w === 'refresh') { clearTimeout(t); t = setTimeout(load, 900) } }, destroy() { clearTimeout(t); clearInterval(timer); clearInterval(lv.timer); lv.timer = null; if (lv.task) { api(`/api/v1/x/live/${lv.task}/stop`, {}).catch(() => { }); lv.task = '' } } };
}
