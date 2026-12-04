/* Briques partagees entre pages : badges d'etat, progression de tache, carte machine. */
import { esc, h, raw, icon, num, ago, dur } from '../util.js';
import { STATUS, KINDS, PC_STATES, pcState, ACTIVE } from '../labels.js';
import { gauge } from '../charts.js';
import { loadOf } from '../api.js';
import { star } from '../util.js';

export const badge = (s, label) => { const [t, k] = STATUS[s] || [s, '']; return raw(`<span class="badge ${k}">${esc(label || t)}</span>`) };
export function progressOf(t) {
  const p = t.progress || {}, step = p.update ?? p.step;
  const total = p.total ?? p.total_steps ?? p.limit ?? (t.kind === 'ppo_train' ? t.params?.updates : t.kind === 'synthetic' ? t.params?.steps : undefined);
  return { step: typeof step === 'number' ? step : null, total: typeof total === 'number' && total > 0 ? total : null, frac: typeof step === 'number' && typeof total === 'number' && total > 0 ? Math.min(1, step / total) : null };
}
export function progressBar(t, compact = false) {
  if (t.status === 'succeeded') return raw(`<div class="bar ok" title="Terminée"><i style="width:100%"></i></div>`);
  const p = progressOf(t);
  if (p.frac == null) return raw(`<span class="dim">${p.step != null ? 'Étape ' + esc(p.step) : '—'}</span>`);
  return raw(`<div style="display:grid;gap:3px;min-width:${compact ? 90 : 130}px"><div class="bar"><i style="width:${(p.frac * 100).toFixed(1)}%"></i></div><span class="sub">${esc(p.step)} / ${esc(p.total)} · ${Math.round(p.frac * 100)} %</span></div>`);
}
export const taskLabel = t => t.name || t.id;
export const kindLabel = k => KINDS[k] || k;
/* Etat du moteur (runtime) et du demarrage automatique tels que la machine les RAPPORTE (ext_runtime) ; « inconnu » si l'agent ne les envoie pas. */
export const RT_ACTIVE = ['pending', 'sent', 'running'];
export function runtimeState(w) {
  const j = w.runtime_job, s = w.system, r = s?.runtime;
  if (j && RT_ACTIVE.includes(j.status)) return { k: 'warn', label: j.status === 'running' ? `installation en cours${j.step ? ' (étape ' + j.step + ')' : ''}` : 'installation demandée (en attente de la machine)', detail: j.last || '', active: true };
  if (j && ['failed', 'expired', 'refused'].includes(j.status) && (!s || j.updated >= (s.t || 0) - 5)) return { k: 'err', label: j.status === 'refused' ? 'installation refusée' : j.status === 'expired' ? 'installation expirée' : 'échec de l’installation', detail: j.error || '' };
  if (!r) return { k: '', label: w.hw?.torch_version ? 'PyTorch ' + w.hw.torch_version + (w.hw.engine ? ' · moteur détecté' : ' · moteur absent') + ' (statut détaillé inconnu : agent ancien)' : 'inconnu (agent trop ancien : mettez à jour le worker)', detail: '' };
  if (!r.present) return { k: 'err', label: 'absent', detail: s.engine?.error || '' };
  const test = r.smoke_ok === true ? 'test OK' : r.smoke_ok === false ? 'test en échec' : 'non testé';
  return { k: r.smoke_ok === false || !s.engine?.ok ? 'warn' : 'ok', label: `installé (${[r.variant || (r.cuda ? 'CUDA' : 'cpu'), r.torch ? 'torch ' + r.torch : '', test].filter(Boolean).join(', ')})${s.engine?.ok ? '' : ' · moteur OpenFront absent'}`, detail: s.engine?.ok ? '' : (s.engine?.error || '') };
}
const AS_SHORT = { task: 'activé (tous utilisateurs)', user: 'activé (ce compte)', none: 'désactivé' };
export function autostartShort(w) { const a = (w.autostart && w.autostart.mode ? w.autostart : w.system?.autostart) || {}, m = a.mode, d = a.detail ? ' : ' + String(a.detail).slice(0, 80) : ''; return AS_SHORT[m] ? AS_SHORT[m] + d : (m === 'unsupported' ? 'non pris en charge' + (d || ' (hors Windows)') : m === 'error' ? 'erreur' + d : 'inconnu') }
function runtimeLines(w) {
  const st = runtimeState(w), r = w.system?.runtime, lm = { service: 'service', tache: 'tâche planifiée / unité', console: 'console' }[w.system?.launch] || '';
  return h`<div class="rt-lines" data-rt="${w.id}"><div class="row" style="gap:6px;flex-wrap:wrap;align-items:baseline"><span class="dim">Moteur :</span> <span class="${st.k}" data-rt-state>${st.label}</span>
    <span style="margin-left:auto"></span>${!r && !st.active ? h`<span class="sub" title="L’installation à distance demande l’agent 1.8 ou plus récent">agent trop ancien : relancez OFSI-Setup sur le PC</span>` : h`<button class="btn sm admin-only" data-act="rt" data-id="${w.id}" data-k="rt-${w.id}">${st.active ? 'Suivre l’installation' : r?.present ? 'Réparer' : 'Installer le moteur'}</button>`}</div>
    ${st.detail ? h`<div class="sub mono" style="overflow-wrap:anywhere">${st.detail.slice(0, 160)}</div>` : ''}
    <div class="sub">Démarrage auto : ${autostartShort(w)}${lm ? ' · lancé en ' + lm : ''}</div>${perfLine(w)}</div>`;
}
const stDot = s => ({ free: 'ok live', busy: 'ok live', partial: 'ok live', paused: 'warn', stopping: 'warn', offline: '' }[s]);
export function machineCard(w, { full = false, write = false } = {}) {
  const st = pcState(w), hw = w.hw || {}, lv = w.live || {}, gpu = hw.gpus?.[0], ramTot = hw.ram_gb, ramUsed = ramTot && lv.ram_avail_gb != null ? 1 - lv.ram_avail_gb / ramTot : null;
  const gu = Array.isArray(lv.gpu_util) ? lv.gpu_util[0] : null, vf = Array.isArray(lv.vram_free_gb) ? lv.vram_free_gb[0] : null, vt = gpu?.vram_gb;
  const online = w.online;
  const g = online ? [
    gauge('Processeur', lv.load1 == null ? null : loadOf(w), lv.load1 == null ? 'n/d' : Math.round(loadOf(w) * 100) + ' %', { title: 'Charge moyenne sur 1 min ÷ cœurs logiques' }),
    gauge('Mémoire', ramUsed, ramUsed == null ? 'n/d' : num(ramTot * ramUsed) + ' / ' + num(ramTot) + ' Go'),
    gpu ? gauge('GPU', gu == null ? null : gu / 100, gu == null ? 'n/d' : Math.round(gu) + ' %') : '',
    gpu && vt ? gauge('VRAM', vf == null ? null : 1 - vf / vt, vf == null ? 'n/d' : num(vt - vf) + ' / ' + num(vt) + ' Go') : '',
    lv.disk_free_gb != null ? gauge('Disque', lv.disk_free_gb < 5 ? .95 : .3, num(lv.disk_free_gb) + ' Go libres', { warn: .9, err: .94 }) : '',
  ].join('') : '';
  const t = w.task;
  return h`<article class="card pc" data-machine="${w.id}">
    <h3><span class="dot ${stDot(st)}"></span><span class="nm" style="overflow-wrap:anywhere">${w.name}</span> <span class="badge ${st === 'free' || st === 'partial' ? 'ok' : st === 'busy' ? 'info' : st === 'offline' ? '' : 'warn'}">${PC_STATES[st]}${st === 'partial' ? ' · ' + (w.slots - w.free_slots) + '/' + w.slots : ''}</span>
      <span style="margin-left:auto"></span>${star("machines", w.id)}<button class="btn ghost sm ic" data-act="pc-menu" data-id="${w.id}" data-k="m-${w.id}" aria-label="Actions pour ${w.name}" aria-haspopup="menu">${icon('more')}</button></h3>
    <div class="meta">${hw.cpu_model || 'Processeur non détecté'} · ${hw.cores ?? '—'} cœurs · ${ramTot ?? '—'} Go de RAM${gpu ? raw(' · ' + esc(gpu.name) + (gpu.vram_gb ? ' ' + esc(gpu.vram_gb) + ' Go' : '')) : ''}</div>
    <div class="tags">${hw.cuda ? raw('<span class="badge acc">CUDA</span>') : raw('<span class="badge">CPU</span>')}${hw.engine ? raw('<span class="badge ok">moteur</span>') : raw('<span class="badge err">moteur absent</span>')}${w.canary ? raw('<span class="badge info">canari</span>') : ''}${w.agent ? raw(`<span class="badge">agent ${esc(w.agent)}</span>`) : ''}</div>
    ${raw(g)}
    ${t ? h`<button class="task-line" data-act="task" data-id="${t.id}" data-k="tl-${w.id}"><span class="row" style="justify-content:space-between"><span class="nm">${t.name || t.id}</span>${badge(t.status)}</span>${progressBar(t, true)}</button>` : h`<div class="sub">${online ? (w.paused ? 'En pause — ne prend pas de nouvelle tâche.' : (w.idle_reason || 'Disponible : aucune tâche attribuée.')) : 'Hors ligne depuis ' + ago(w.last_seen).replace('il y a ', '') + '.'}</div>`}
    ${full ? runtimeLines(w) : ''}
    ${full ? h`<div class="sub">Vu ${ago(w.last_seen)}${w.enroll_label ? ' · jeton « ' + w.enroll_label + ' »' : ''} · <span class="mono">${w.id}</span></div>` : ''}
  </article>`;
}
export const empty = (msg, ic = 'info', action = '') => raw(`<div class="empty">${icon(ic).s}<div>${esc(msg)}</div>${action}</div>`);

const PERF_SHORT = { eco: 'Éco', balanced: 'Équilibré', high: 'Élevé', extreme: 'Extrême', night: 'Nuit/jour', custom: 'Personnalisé', legacy: 'par défaut' };
export function perfLine(w) {
  const e = w.system?.profile || {}; if (!e.profile) return '';
  return h`<div class="sub">Mode : ${PERF_SHORT[e.profile] || e.profile}${e.requested && e.requested !== e.profile ? ' (demandé : ' + (PERF_SHORT[e.requested] || e.requested) + ')' : ''} · ${e.cores ?? '?'} cœurs · GPU ${e.use_gpu ? 'oui' : 'non'} · ${e.slots ?? 1} emplacement(s)${e.reduced ? h` · <span class="warn">réduit : ${(e.reasons || []).join(', ')}</span>` : ''}</div>`;
}
