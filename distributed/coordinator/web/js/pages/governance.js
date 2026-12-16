/* Suivi : lots de livraison par catégorie et état (lecture seule, docs/governance/delivery.json), registre ADR, suggestions d'IA (append-only, jamais exécutées). */
import { api, session } from '../api.js';
import { esc, toast, paint } from '../util.js';
import { empty } from './shared.js';

const ETAT_CLASS = { 'proposé': '', 'en cours': 'info', 'livré': 'ok', 'validé': 'ok' };

export function mount(root) {
  root.innerHTML = `<div class="grid g3 kpis" id="gk"></div>
  <section class="card"><div class="card-h"><h2>Lots de livraison</h2><span class="sub">« livré » = code et tests présents, pas une validation</span></div>
    <div class="row" style="gap:8px;flex-wrap:wrap;padding:8px 0"><label>Catégorie <select id="gc"><option value="">toutes</option></select></label>
    <label>État <select id="ge"><option value="">tous</option></select></label></div>
    <div class="tbl-wrap"><table class="t"><thead><tr><th>Lot</th><th>Catégorie</th><th>État</th><th>Dépendances</th><th>Tests liés</th><th>Résultats négatifs</th></tr></thead><tbody id="gb"></tbody></table></div></section>
  <div class="grid g2"><section class="card"><div class="card-h"><h2>Registre ADR</h2></div><div id="ga"></div></section>
  <section class="card"><div class="card-h"><h2>Suggestions</h2><span class="sub">proposées, jamais exécutées</span></div>
    <div id="gf"></div><div id="gs"></div></section></div>`;
  const q = s => root.querySelector(s);
  let data = null;

  async function load() {
    try { data = await api('/api/v1/x/governance') } catch (e) { q('#gb').innerHTML = `<tr><td colspan="6" class="err">${esc(e.message)}</td></tr>`; return }
    fillFilters(); draw(); drawSide();
  }

  function fillFilters() {
    const cats = [...new Set(data.lots.map(l => l.categorie))].sort();
    const etats = data.etats || [];
    q('#gc').innerHTML = '<option value="">toutes</option>' + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
    q('#ge').innerHTML = '<option value="">tous</option>' + etats.map(e => `<option value="${esc(e)}">${esc(e)}</option>`).join('');
  }

  function draw() {
    if (!data) return;
    const pe = data.compte.par_etat;
    paint(q('#gk'), Object.entries(pe).map(([e, n]) => `<div class="card kpi"><span class="l">${esc(e)}</span><span class="v ${ETAT_CLASS[e] || ''}">${n}</span><span class="s">lots</span></div>`).join(''));
    const cat = q('#gc').value, et = q('#ge').value;
    const rows = data.lots.filter(l => (!cat || l.categorie === cat) && (!et || l.etat === et));
    paint(q('#gb'), rows.length ? rows.map(l => `<tr>
        <td><div class="nm">${esc(l.id)} · ${esc(l.titre)}</div><div class="sub">${esc(l.responsable || 'À attribuer')}</div></td>
        <td>${esc(l.categorie)}</td>
        <td><span class="badge ${ETAT_CLASS[l.etat] || ''}">${esc(l.etat)}</span>${l.validation_independante ? '' : '<div class="sub">non validé</div>'}</td>
        <td class="sub mono">${(l.dependances || []).map(esc).join(', ') || '—'}</td>
        <td class="sub mono" style="overflow-wrap:anywhere">${(l.tests || []).map(t => esc(t.split('/').pop())).join('<br>') || '<span class="sub">aucun</span>'}</td>
        <td class="sub">${(l.resultats_negatifs || []).map(r => '• ' + esc(r)).join('<br>') || '—'}</td></tr>`).join('')
      : `<tr><td colspan="6">${empty('Aucun lot pour ce filtre.', 'info')}</td></tr>`);
    if (data.erreur) toast(data.erreur, 'err');
  }

  function drawSide() {
    const adr = data.adr || {};
    const st = Object.entries(adr.par_statut || {}).map(([s, n]) => `${esc(s)} : ${n}`).join(' · ') || '—';
    paint(q('#ga'), `<p><b>${adr.total || 0}</b> décisions enregistrées</p><p class="sub">${st}</p><p class="sub mono">docs/governance/ADR.md</p>`);
    const sug = data.suggestions || [];
    paint(q('#gs'), sug.length ? sug.map(s => `<div class="row" style="justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--line)"><span><b>${esc(s.titre)}</b>
        <div class="sub">${esc(s.auteur)}${s.categorie ? ' · cat. ' + esc(s.categorie) : ''}${s.lot ? ' · lot ' + esc(s.lot) : ''}</div>
        <div class="sub">${esc(s.texte)}</div></span><span class="badge">${esc(s.statut)}</span></div>`).join('') : String(empty('Aucune suggestion.', 'info')));
    const form = q('#gf');
    if (!session.write) { form.innerHTML = '<p class="sub">Dépôt de suggestion réservé à l’administrateur.</p>'; return }
    form.innerHTML = `<form id="gfo" class="col" style="gap:6px;margin-bottom:12px">
      <input name="titre" maxlength="200" required placeholder="Titre" aria-label="Titre de la suggestion">
      <textarea name="texte" maxlength="5000" required rows="3" placeholder="Texte (la suggestion ne sera pas exécutée)" aria-label="Texte de la suggestion"></textarea>
      <div class="row" style="gap:8px"><input name="categorie" maxlength="2" placeholder="Catégorie (01-09)" aria-label="Catégorie"><input name="lot" maxlength="8" placeholder="Lot (ex. 03-A)" aria-label="Lot"></div>
      <button class="btn" type="submit">Déposer la suggestion</button></form>`;
    q('#gfo').addEventListener('submit', async e => {
      e.preventDefault(); const f = e.target; const b = Object.fromEntries(new FormData(f));
      try { await api('/api/v1/x/governance/suggestions', b); toast('Suggestion déposée (statut proposé).'); f.reset(); await load() }
      catch (err) { toast(err.message, 'err') }
    });
  }

  q('#gc').addEventListener('change', draw);
  q('#ge').addEventListener('change', draw);
  load();
}
