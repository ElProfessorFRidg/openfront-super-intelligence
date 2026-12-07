/* Briques partagees entre pages : badges d'etat, progression de tache, carte machine. */
import { esc, h, raw, icon, num, ago, dur } from '../util.js';
import { STATUS, KINDS, PC_STATES, pcState, ACTIVE } from '../labels.js';
import { gauge } from '../charts.js';
import { loadOf } from '../api.js';
import { star } from '../util.js';

export const badge = (s, label) => { const [t, k] = STATUS[s] || [s, '']; return raw(`<span class="badge ${k}">${esc(label || t)}</span>`) };
export function progressOf(t) {
  const p = t.progress || {};
  if (t.kind === 'ppo_train' && t.params?.max_decisions > 0 && typeof p.env_steps === 'number')      // cible en decisions (max_decisions) : avancement = env_steps
    return { step: p.env_steps, total: t.params.max_decisions, frac: Math.min(1, p.env_steps / t.params.max_decisions), unit: 'décisions' };
  const step = p.update ?? p.step;
  const total = p.total ?? p.total_steps ?? p.limit ?? (t.kind === 'ppo_train' ? t.params?.updates : t.kind === 'synthetic' ? t.params?.steps : undefined);
  return { step: typeof step === 'number' ? step : null, total: typeof total === 'number' && total > 0 ? total : null, frac: typeof step === 'number' && typeof total === 'number' && total > 0 ? Math.min(1, step / total) : null };
}
export function progressBar(t, compact = false) {
  if (t.status === 'succeeded') return raw(`<div class="bar ok" title="Terminée"><i style="width:100%"></i></div>`);
  const p = progressOf(t);
  if (p.frac == null) return raw(`<span class="dim">${p.step != null ? 'Étape ' + esc(p.step) : '—'}</span>`);
  return raw(`<div style="display:grid;gap:3px;min-width:${compact ? 90 : 130}px"><div class="bar"><i style="width:${(p.frac * 100).toFixed(1)}%"></i></div><span class="sub">${esc(num(p.step))} / ${esc(num(p.total))}${p.unit ? ' ' + p.unit : ''} · ${Math.round(p.frac * 100)} %</span></div>`);
}
export const taskLabel = t => t.name || t.id;
export const kindLabel = k => KINDS[k] || k;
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
    ${full ? h`<div class="sub">Vu ${ago(w.last_seen)}${w.enroll_label ? ' · jeton « ' + w.enroll_label + ' »' : ''} · <span class="mono">${w.id}</span></div>` : ''}
  </article>`;
}
export const empty = (msg, ic = 'info', action = '') => raw(`<div class="empty">${icon(ic).s}<div>${esc(msg)}</div>${action}</div>`);
