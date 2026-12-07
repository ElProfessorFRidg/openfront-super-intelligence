/* Vue d'ensemble du parc (page Machines) : une ligne par machine, lisible d'un coup d'œil — en ligne / hors ligne DEPUIS quand, GPU et VRAM, charge,
   tâche(s) en cours, quarantaine (disjoncteur) et échecs des dernières 24 h ; plus l'historique matériel d'une machine (tiroir de détail).
   Données : /api/v1/x/machines/overview et /api/v1/x/machines/<id>/hw-history (ext_training.py). */
import { api } from '../api.js';
import { h, raw, esc, num, dur, ago, paint } from '../util.js';
import { lineChart } from '../charts.js';
import { empty } from './shared.js';

const ST = { occupe: ['Occupée', 'info', 'ok live'], libre: ['Libre', 'ok', 'ok live'], quarantaine: ['En quarantaine', 'err', 'warn'], pause: ['En pause', 'warn', 'warn'], arret: ['Arrêt demandé', 'warn', 'warn'], hors_ligne: ['Hors ligne', '', ''] };
const meter = (frac, txt, title = '') => frac == null ? raw(`<span class="dim">${esc(txt || 'n/d')}</span>`) : raw(`<div class="ov-m" title="${esc(title)}"><div class="bar ${frac >= .9 ? 'err' : frac >= .7 ? 'warn' : 'ok'}"><i style="width:${(Math.max(0, Math.min(1, frac)) * 100).toFixed(1)}%"></i></div><span class="sub">${esc(txt)}</span></div>`);

function row(m) {
  const [label, tone, dot] = ST[m.state] || [m.state, '', ''], g = m.gpus[0];
  const since = m.online ? `depuis ${dur(m.since_s)}` : m.since ? `depuis ${dur(m.since_s)}` : 'jamais vue';
  const gpu = g ? h`<div class="nm" style="font-size:13px">${g.name}</div>${meter(g.util == null ? null : g.util / 100, g.util == null ? 'utilisation n/d' : 'calcul ' + Math.round(g.util) + ' %')}${meter(g.vram_free_gb == null || !g.vram_gb ? null : 1 - g.vram_free_gb / g.vram_gb, g.vram_free_gb == null ? 'VRAM n/d' : 'VRAM ' + num(g.vram_gb - g.vram_free_gb) + ' / ' + num(g.vram_gb) + ' Go')}` : raw('<span class="dim">sans GPU</span>');
  const tasks = m.tasks.length ? h`${m.tasks.map(t => h`<div><a href="${t.kind === 'ppo_train' ? '#/entrainements?t=' + encodeURIComponent(t.id) : '#/taches/' + encodeURIComponent(t.id)}">${t.name || t.id}</a> <span class="sub">${t.kind}</span></div>`)}` : raw(`<span class="dim">${esc(m.online ? (m.idle_reason || 'aucune') : '—')}</span>`);
  const fails = Object.entries(m.failures_24h || {});
  return h`<tr data-machine-row="${m.id}" tabindex="0" data-k="ov-${m.id}">
    <td><div class="row" style="flex-wrap:nowrap;gap:8px"><span class="dot ${dot}"></span><div><div class="nm">${m.name}</div><div class="sub">${m.cores ?? '?'} cœurs · ${m.ram_gb ?? '?'} Go${m.agent ? ' · agent ' + m.agent : ''}</div></div></div></td>
    <td><span class="badge ${tone}">${label}</span><div class="sub">${since}</div>${m.quarantine_left_s ? h`<div class="sub err">encore ${dur(m.quarantine_left_s)} (déclenchement n° ${m.trips})</div>` : ''}</td>
    <td>${gpu}</td>
    <td>${m.online ? meter(m.load_frac, m.load1 == null ? 'n/d' : 'charge ' + Math.round((m.load_frac || 0) * 100) + ' %', 'Charge moyenne 1 min ÷ cœurs logiques') : raw('<span class="dim">—</span>')}${m.online && m.ram_avail_gb != null ? h`<div class="sub">RAM libre ${num(m.ram_avail_gb)} Go</div>` : ''}</td>
    <td>${tasks}${m.slots > 1 ? h`<div class="sub">${m.slots - m.free_slots}/${m.slots} emplacements</div>` : ''}</td>
    <td>${fails.length ? fails.map(([c, n]) => h`<span class="badge err" title="échecs des dernières 24 h">${c} × ${n}</span> `) : raw('<span class="dim">aucun</span>')}</td></tr>`;
}

export async function drawOverview(el, onOpen) {
  let D; try { D = await api('/api/v1/x/machines/overview') } catch (e) { el.hidden = true; return }       // coordinateur plus ancien : la vue est simplement absente
  el.hidden = false; const M = D.machines, on = M.filter(m => m.online).length, q = M.filter(m => m.state === 'quarantaine').length;
  paint(el, h`<div class="card-h"><h3>Vue d’ensemble</h3><span class="sub">${on}/${M.length} en ligne${q ? raw(` · <b class="err">${q} en quarantaine</b>`) : ''}${D.revoked ? ` · ${D.revoked} révoquée(s) masquée(s)` : ''}</span></div>
    ${M.length ? h`<div class="tbl-wrap"><table class="t ov"><thead><tr><th>Machine</th><th>État</th><th>GPU</th><th>Charge</th><th>Tâche en cours</th><th>Échecs 24 h</th></tr></thead><tbody>${M.map(row)}</tbody></table></div>` : empty('Aucune machine enrôlée.', 'server')}`.s);
  if (!el.dataset.bound) {
    el.dataset.bound = '1';
    const open = e => { if (e.target.closest('a')) return; const r = e.target.closest('[data-machine-row]'); if (r && onOpen) onOpen(r.dataset.machineRow) };
    el.addEventListener('click', open); el.addEventListener('keydown', e => { if (e.key === 'Enter') open(e) });
  }
}

export async function hwPanel(el, wid, hours = 24) {
  let D; try { D = await api(`/api/v1/x/machines/${encodeURIComponent(wid)}/hw-history?hours=${hours}`) } catch { el.hidden = true; return }
  const P = D.points; el.hidden = false;
  if (!P.length) { el.innerHTML = String(h`<div class="card-h"><h3>Historique matériel</h3></div>${empty('Aucun échantillon enregistré (machine hors ligne, ou coordinateur mis à jour récemment).', 'server')}`); return }
  const now = Date.now() / 1000, defs = [['GPU · utilisation (%)', 'var(--acc)', p => p.gpu_util?.[0]], ['GPU · VRAM libre (Go)', 'var(--vio)', p => p.vram_free_gb?.[0]], ['Charge (1 min)', 'var(--info)', p => p.load1], ['RAM libre (Go)', 'var(--warn)', p => p.ram_avail_gb]]
    .filter(d => P.some(p => typeof d[2](p) === 'number'));
  el.innerHTML = String(h`<div class="card-h"><h3>Historique matériel (${hours} h)</h3><span class="sub">${P.length} échantillons · dernier ${ago(P.at(-1).t)}</span></div>`) + defs.map((d, i) => `<div class="sub" style="margin-top:6px"><b>${esc(d[0])}</b></div><div class="chart" data-hw="${i}"></div>`).join('');
  defs.forEach((d, i) => lineChart(el.querySelector(`[data-hw="${i}"]`), P.map(p => [-Math.round((now - p.t) / 60), d[2](p)]).filter(x => typeof x[1] === 'number'), { xLabel: 'min (0 = maintenant)', yLabel: d[0], color: d[1], height: 120 }));
}
