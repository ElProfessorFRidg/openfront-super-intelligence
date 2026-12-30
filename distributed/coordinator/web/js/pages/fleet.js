/* Mesures détaillées d'une machine (onglet Performances de la fiche) : échecs des 24 dernières heures, quarantaine (disjoncteur), emplacements, et historique matériel.
   Données : /api/v1/x/machines/overview et /api/v1/x/machines/<id>/hw-history (ext_training.py). La liste n'a plus de « vue d'ensemble » : une seule vue par machine. */
import { api } from '../api.js';
import { h, esc, ago, dur, num, paint } from '../util.js';
import { lineChart } from '../charts.js';
import { empty } from './shared.js';

/** Table id → mesures du parc ; vide si le coordinateur est plus ancien (la fiche omet simplement ces lignes). */
export async function fetchOverview() {
  try { const D = await api('/api/v1/x/machines/overview'); return new Map(D.machines.map(m => [m.id, m])) } catch { return new Map() }
}

export async function hwPanel(el, wid, hours = 24) {
  let D; try { D = await api(`/api/v1/x/machines/${encodeURIComponent(wid)}/hw-history?hours=${hours}`) } catch { el.hidden = true; return }
  const P = D.points; el.hidden = false;
  if (!P.length) { el.innerHTML = String(h`<div class="card-h"><h3>Historique matériel</h3></div>${empty('Aucun échantillon enregistré.', 'server')}`); return }
  const now = Date.now() / 1000, defs = [['GPU · utilisation (%)', 'var(--s1)', p => p.gpu_util?.[0]], ['GPU · VRAM libre (Go)', 'var(--s2)', p => p.vram_free_gb?.[0]], ['Température (°C)', 'var(--s4)', p => p.temp_c], ['Charge (1 min)', 'var(--s3)', p => p.load1], ['RAM libre (Go)', 'var(--s6)', p => p.ram_avail_gb]]
    .filter(d => P.some(p => typeof d[2](p) === 'number'));
  el.innerHTML = String(h`<div class="card-h"><h3>Historique matériel (${hours} h)</h3><span class="sub">dernier échantillon ${ago(P.at(-1).t)}</span></div>`) + defs.map((d, i) => `<div class="mc-hw-t">${esc(d[0])}</div><div class="chart" data-hw="${i}"></div>`).join('');
  defs.forEach((d, i) => lineChart(el.querySelector(`[data-hw="${i}"]`), P.map(p => [-Math.round((now - p.t) / 60), d[2](p)]).filter(x => typeof x[1] === 'number'), { xLabel: 'min (0 = maintenant)', yLabel: d[0], color: d[1], height: 120 }));
}

/** Carte « Disponibilité » d'une machine (onglet Performances) : depuis quand, échecs des 24 h, quarantaine. Retourne la ligne du parc, ou null si la vue n'existe pas. */
export async function drawOverview(el, wid) {
  const o = (await fetchOverview()).get(wid); if (!o) { el.hidden = true; return null }
  const fails = Object.entries(o.failures_24h || {}), rows = [[o.online ? 'En ligne' : 'Hors ligne', o.since ? 'depuis ' + esc(dur(o.since_s)) : ''], ['Échecs 24 h', fails.length ? fails.map(([c, n]) => esc(c) + ' × ' + n).join(', ') : 'Aucun'],
    ['Quarantaine', o.quarantine_left_s ? 'encore ' + esc(dur(o.quarantine_left_s)) + ' (déclenchement n° ' + o.trips + ')' : ''], ['Charge (1 min)', o.online && o.load_frac != null ? Math.round(o.load_frac * 100) + ' %' : ''], ['RAM libre', o.online && o.ram_avail_gb != null ? esc(num(o.ram_avail_gb)) + ' Go' : '']].filter(r => r[1]);
  el.hidden = false; paint(el, `<div class="card-h"><h3>Disponibilité</h3></div><dl class="facts">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`); return o;
}
