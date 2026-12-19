/* Atelier : pages d'extension recues de /api/v1/extensions (Campagnes, Calcul, Suivi, Studio, Strategie, et toute page ajoutee par le serveur). */
import { api } from '../api.js';
import { h, icon, plural, paint } from '../util.js';
export function mount(root) {
  let alive = true;
  const draw = pages => paint(root, String(pages.length ? h`<div class="card cr-list">${pages.map(p => h`<a class="cr-row" href="#/${p.key}"><span class="cr-i">${icon(p.icon || 'info')}</span><span>${p.label}</span>${icon('chev', 'chev')}</a>`)}</div>` : h`<div class="card"><div class="empty">${icon('tool')}<div>Aucune page d’extension.</div></div></div>`));
  const known = (window.__ofsiExtPages || []); const labels = window.__ofsiExtMeta || [];
  draw(labels.length ? labels : known.map(k => ({ key: k, label: k })));
  api('/api/v1/extensions').then(r => { if (alive) draw((r.pages || []).filter(p => /^[a-z0-9-]+$/.test(p.key))) }).catch(() => { });
  return { update() { }, destroy() { alive = false } };
}
