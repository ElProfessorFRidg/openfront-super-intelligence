/* Suivi : lots de livraison par catégorie et état (lecture seule, docs/governance/delivery.json), registre ADR, suggestions d'IA (append-only, jamais exécutées). */
import { api, session } from '../api.js';
import { esc, toast, paint } from '../util.js';
import { empty } from './shared.js';

const ETAT_CLASS = { 'proposé': '', 'en cours': 'info', 'livré': 'ok', 'validé': 'ok' };

export function mount(root) {
  root.innerHTML = `<div class="mo-w mo-x"><div class="kpis mo-kpis" id="gk"></div>
  <h2 class="mo-sec">Lots de livraison</h2>
    <div class="mo-fields"><label class="f">Catégorie<select id="gc"><option value="">Toutes</option></select></label><label class="f">État<select id="ge"><option value="">Tous</option></select></label></div>
    <div class="card cr-list mo-lots" id="gb"></div>
  <h2 class="mo-sec">Registre ADR</h2><div class="card" id="ga"></div>
  <h2 class="mo-sec">Suggestions</h2><div id="gf"></div><div class="card" id="gs"></div></div>`;
  const q = s => root.querySelector(s);
  let data = null;

  async function load() {
    try { data = await api('/api/v1/x/governance') } catch (e) { q('#gb').innerHTML = `<p class="err">${esc(e.message)}</p>`; return }
    fillFilters(); draw(); drawSide();
  }

  function fillFilters() {
    const cats = [...new Set(data.lots.map(l => l.categorie))].sort();
    const etats = data.etats || [];
    q('#gc').innerHTML = '<option value="">Toutes</option>' + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
    q('#ge').innerHTML = '<option value="">Tous</option>' + etats.map(e => `<option value="${esc(e)}">${esc(e)}</option>`).join('');
  }

  function draw() {
    if (!data) return;
    const pe = data.compte.par_etat;
    paint(q('#gk'), Object.entries(pe).map(([e, n]) => `<div class="kpi"><span class="l">${esc(e)[0].toUpperCase() + esc(e).slice(1)}</span><span class="v ${ETAT_CLASS[e] || ''}">${n}</span></div>`).join(''));
    const cat = q('#gc').value, et = q('#ge').value;
    const rows = data.lots.filter(l => (!cat || l.categorie === cat) && (!et || l.etat === et));
    paint(q('#gb'), rows.length ? rows.map(l => `<div class="cr-row mo-lot"><span class="mr-t"><b>${esc(l.id)} · ${esc(l.titre)}</b><span>${esc(l.responsable || 'À attribuer')} · catégorie ${esc(l.categorie)}</span>
        ${(l.dependances || []).length ? `<span class="mono">Dépend de ${(l.dependances || []).map(esc).join(', ')}</span>` : ''}${(l.tests || []).length ? `<span class="mono">${(l.tests || []).map(t => esc(t.split('/').pop())).join(' · ')}</span>` : ''}
        ${(l.resultats_negatifs || []).length ? `<span>${(l.resultats_negatifs || []).map(r => '• ' + esc(r)).join('<br>')}</span>` : ''}</span><span class="badge ${ETAT_CLASS[l.etat] || ''}">${esc(l.etat)}${l.validation_independante ? '' : ' · non validé'}</span></div>`).join('') : String(empty('Aucun lot pour ce filtre', 'info')));
    if (data.erreur) toast(data.erreur, 'err');
  }

  function drawSide() {
    const adr = data.adr || {};
    const st = Object.entries(adr.par_statut || {}).map(([s, n]) => `${esc(s)} : ${n}`).join(' · ') || 'Aucun';
    paint(q('#ga'), `<dl class="facts mo-kv"><dt>Décisions</dt><dd>${adr.total || 0}</dd><dt>Statuts</dt><dd>${st}</dd></dl>`);
    const sug = data.suggestions || [];
    paint(q('#gs'), sug.length ? sug.map(s => `<div class="mo-line"><span class="mo-dt"><b>${esc(s.titre)}</b><span class="sub">${esc(s.auteur)}${s.categorie ? ' · catégorie ' + esc(s.categorie) : ''}${s.lot ? ' · lot ' + esc(s.lot) : ''}</span><span class="sub">${esc(s.texte)}</span></span><span class="badge">${esc(s.statut)}</span></div>`).join('') : String(empty('Aucune suggestion', 'info')));
    const form = q('#gf');
    if (!session.write) { form.innerHTML = ''; return }
    form.innerHTML = `<form id="gfo" class="card mo-form admin-only">
      <input name="titre" maxlength="200" required placeholder="Titre" aria-label="Titre de la suggestion">
      <textarea name="texte" maxlength="5000" required rows="3" placeholder="Texte de la suggestion" aria-label="Texte de la suggestion"></textarea>
      <div class="mo-fields"><input name="categorie" maxlength="2" placeholder="Catégorie, de 01 à 09" aria-label="Catégorie"><input name="lot" maxlength="8" placeholder="Lot, par exemple 03-A" aria-label="Lot"></div>
      <button class="btn pri admin-only" type="submit">Déposer la suggestion</button></form>`;
    q('#gfo').addEventListener('submit', async e => {
      e.preventDefault(); const f = e.target; const b = Object.fromEntries(new FormData(f));
      try { await api('/api/v1/x/governance/suggestions', b); toast('Suggestion déposée (statut proposé).'); f.reset(); await load() }
      catch (err) { toast(err.message, 'err') }
    });
  }

  q('#gc').addEventListener('change', draw);
  q('#ge').addEventListener('change', draw);
  load();
  return { update() { }, destroy() { } };
}
