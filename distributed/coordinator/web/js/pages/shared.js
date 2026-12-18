/* Briques partagees entre pages : badges d'etat, progression de tache, carte machine. */
import { esc, h, raw, icon, glyph, num, ago, dur } from '../util.js';
import { STATUS, STATUS_GLYPH, KINDS, PC_STATES, PC_GLYPH, pcState, pcWord, ACTIVE } from '../labels.js';
import { gauge } from '../charts.js';
import { loadOf } from '../api.js';
import { star } from '../util.js';

/* pastille d'etat : forme (glyphe) + mot, couleur en renfort seulement */
export const badge = (s, label) => { const [t, k] = STATUS[s] || [s, '']; return raw(`<span class="badge ${k}">${glyph(STATUS_GLYPH[s] || (k === 'err' ? 'failed' : k === 'warn' ? 'warn' : 'pending')).s}${esc(label || t)}</span>`) };
export function progressOf(t) {
  const p = t.progress || {}, md = t.kind === 'ppo_train' ? Number(t.params?.max_decisions || 0) : 0;
  if (md > 0 && typeof p.env_steps === 'number') return { step: p.env_steps, total: md, frac: Math.min(1, p.env_steps / md), unit: 'décisions' };   // budget en decisions : vraie progression
  const step = p.update ?? p.step;
  const total = p.total ?? p.total_steps ?? p.limit ?? (t.kind === 'ppo_train' ? t.params?.updates : t.kind === 'synthetic' ? t.params?.steps : undefined);
  return { step: typeof step === 'number' ? step : null, total: typeof total === 'number' && total > 0 ? total : null, frac: typeof step === 'number' && typeof total === 'number' && total > 0 ? Math.min(1, step / total) : null };
}
export function progressBar(t, compact = false) {
  if (t.status === 'succeeded') return raw(`<div class="bar ok" title="Terminée"><i style="width:100%"></i></div>`);
  const p = progressOf(t);
  if (p.frac == null) return raw(`<span class="dim">${p.step != null ? 'Étape ' + esc(p.step) : '—'}</span>`);
  const n = v => Number(v).toLocaleString('fr-FR');
  return raw(`<div style="display:grid;gap:3px;min-width:${compact ? 90 : 130}px"><div class="bar"><i style="width:${(p.frac * 100).toFixed(1)}%"></i></div><span class="sub">${esc(n(p.step))} / ${esc(n(p.total))}${p.unit ? ' ' + esc(p.unit) : ''} · ${Math.round(p.frac * 100)} %</span></div>`);
}
export const taskLabel = t => t.name || t.id;
export const kindLabel = k => KINDS[k] || k;
/* Etat du moteur (runtime) et du demarrage automatique tels que la machine les RAPPORTE (ext_runtime) ; « inconnu » si l'agent ne les envoie pas. */
export const RT_ACTIVE = ['pending', 'sent', 'running'];
export function runtimeState(w) {
  const j = w.runtime_job, s = w.system, r = s?.runtime;
  if (j && RT_ACTIVE.includes(j.status)) return { k: 'warn', label: j.status === 'running' ? `installation en cours${j.step ? ' (étape ' + j.step + ')' : ''}` : 'installation demandée (en attente de la machine)', detail: j.last || '', active: true };
  if (j && ['failed', 'expired', 'refused'].includes(j.status) && (!s || j.updated >= (s.t || 0) - 5)) return { k: 'err', label: j.status === 'refused' ? 'installation refusée' : j.status === 'expired' ? 'installation expirée' : 'échec de l’installation', detail: j.error || '' };
  if (j && j.status === 'degraded' && j.warning) return { k: 'warn', label: 'installé avec réserve' + (r?.variant ? ' (' + r.variant + (r.torch ? ', torch ' + r.torch : '') + ')' : ''), detail: j.warning };
  if (r && r.present && !r.cuda && (s.gpus || []).length && w.limits?.use_gpu !== false) return { k: 'warn', label: `installé en CPU (${[r.variant || 'cpu', r.torch ? 'torch ' + r.torch : ''].filter(Boolean).join(', ')}) · GPU NVIDIA inutilisé`, detail: (s.gpus[0].name || 'GPU') + (s.gpus[0].driver ? ' · pilote ' + s.gpus[0].driver : '') + ' : mettez à jour le pilote NVIDIA puis « Installer le moteur » (variante automatique).' };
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
/* debit de parties (ext_gph) : parties terminees sur 60 min (gph), sur 15 min x 4, depuis minuit (Paris), en parallele maintenant */
const fr1 = x => (Math.round((x || 0) * 10) / 10).toLocaleString('fr-FR');
export function gamesLine(w) {
  if (w.gph == null) return '';
  if (!w.gph && !w.today && !w.running) return h`<div class="sub" data-gph="${w.id}">Parties : aucune terminée aujourd’hui</div>`;
  return h`<div class="sub" data-gph="${w.id}" title="Parties terminées : 60 dernières minutes ; 15 dernières minutes × 4 ; depuis minuit (heure de Paris) ; jouées en parallèle maintenant">Parties : <b>${fr1(w.gph)}/h</b> · 15 min : ${fr1(w.gph15)}/h · aujourd’hui ${w.today}${w.running ? ' · ' + w.running + ' en parallèle' : ''}${w.last_game ? ' · dernière ' + ago(w.last_game) : ''}</div>`;
}
const stFam = st => st === 'offline' ? '' : st === 'paused' || st === 'stopping' ? 'w-warn' : st === 'busy' || st === 'partial' ? '' : 'w-ac';
/* Tuile machine : etat (forme + mot), interrupteur de pause, nom, raison, jauges, tache en cours. Le « … » ouvre le menu (data-act=pc-menu), l'interrupteur appelle workerControl via app.js (data-act=pc-sw). */
export function machineCard(w, { full = false, write = false } = {}) {
  const st = pcState(w), hw = w.hw || {}, lv = w.live || {}, gpu = hw.gpus?.[0], ramTot = hw.ram_gb, ramUsed = ramTot && lv.ram_avail_gb != null ? 1 - lv.ram_avail_gb / ramTot : null;
  const gu = Array.isArray(lv.gpu_util) ? lv.gpu_util[0] : null, vf = Array.isArray(lv.vram_free_gb) ? lv.vram_free_gb[0] : null, vt = gpu?.vram_gb;
  const online = w.online, on = online && !w.paused && !w.stopping;
  const g = online ? [
    gauge('Processeur', lv.cpu_pct != null ? lv.cpu_pct / 100 : lv.load1 == null ? null : loadOf(w), lv.cpu_pct != null ? Math.round(lv.cpu_pct) + ' %' : lv.load1 == null ? '' : Math.round(loadOf(w) * 100) + ' %', { title: lv.cpu_pct != null ? 'Utilisation du processeur mesurée par le PC' : 'Charge moyenne sur 1 min ÷ cœurs logiques' }),
    gauge('Mémoire', ramUsed, ramUsed == null ? '' : num(ramTot * ramUsed) + ' / ' + num(ramTot) + ' Go'),
    gpu ? gauge('GPU', gu == null ? null : gu / 100, gu == null ? '' : Math.round(gu) + ' %') : '',
    gpu && vt ? gauge('VRAM', vf == null ? null : 1 - vf / vt, vf == null ? '' : num(vt - vf) + ' / ' + num(vt) + ' Go') : '',
    lv.disk_free_gb != null ? gauge('Disque', lv.disk_free_gb < 5 ? .95 : .3, num(lv.disk_free_gb) + ' Go libres', { warn: .9, err: .94 }) : '',
  ].join('') : '';
  const t = w.task, reason = t ? '' : online ? (w.paused ? '' : (w.idle_reason || 'aucune tâche compatible')) : (w.last_seen ? 'vue ' + ago(w.last_seen) : 'jamais vue');
  return h`<article class="card pc" data-machine="${w.id}" data-state="${st}">
    <div class="pc-top"><span class="stw ${stFam(st)}">${glyph(PC_GLYPH[st])}${pcWord(w)}</span>
      ${online ? h`<button class="sw admin-only ${on ? 'on' : ''}" role="switch" aria-checked="${on}" data-act="pc-sw" data-id="${w.id}" data-on="${on ? 1 : 0}" data-k="sw-${w.id}" aria-label="Recevoir des tâches : ${w.name}" ${w.stopping ? raw('disabled') : ''}><span class="sw-k"></span></button>` : ''}</div>
    <h3><span class="nm">${w.name}</span><span class="row" style="gap:0;flex-wrap:nowrap;flex:none">${star("machines", w.id)}<button class="btn ghost sm ic" data-act="pc-menu" data-id="${w.id}" data-k="m-${w.id}" aria-label="Actions pour ${w.name}" aria-haspopup="menu">${icon('more')}</button></span></h3>
    ${reason ? h`<div class="why">${reason}</div>` : ''}
    <div class="meta">${hw.cpu_model || 'Processeur non détecté'} · ${hw.cores ?? '—'} cœurs · ${ramTot ?? '—'} Go de RAM${gpu ? raw(' · ' + esc(gpu.name) + (gpu.vram_gb ? ' ' + esc(gpu.vram_gb) + ' Go' : '')) : ''}</div>
    <div class="tags">${hw.cuda ? raw('<span class="badge acc">CUDA</span>') : raw('<span class="badge">CPU</span>')}${hw.engine ? '' : raw('<span class="badge err">Moteur absent</span>')}${w.canary ? raw('<span class="badge info">Versions en essai</span>') : ''}${w.agent ? raw(`<span class="badge">agent ${esc(w.agent)}</span>`) : ''}</div>
    ${raw(g)}
    ${t ? h`<button class="task-line" data-act="task" data-id="${t.id}" data-k="tl-${w.id}"><span class="row" style="justify-content:space-between;flex-wrap:nowrap"><span class="nm">${t.name || t.id}</span>${badge(t.status)}</span>${progressBar(t, true)}</button>` : ''}
    ${gamesLine(w)}
    ${full ? runtimeLines(w) : ''}
    ${full ? h`<div class="sub">Vu ${ago(w.last_seen)}${w.enroll_label ? ' · jeton « ' + w.enroll_label + ' »' : ''} · <span class="mono">${w.id}</span></div>` : ''}
  </article>`;
}
export const empty = (msg, ic = 'info', action = '') => raw(`<div class="empty">${icon(ic).s}<div>${esc(msg)}</div>${action}</div>`);   // un seul message court, jamais de paragraphe d'aide

const PERF_SHORT = { eco: 'Éco', balanced: 'Équilibré', high: 'Élevé', extreme: 'Extrême', night: 'Nuit/jour', custom: 'Personnalisé', legacy: 'par défaut' };
export function perfLine(w) {
  const e = w.system?.profile || {}; if (!e.profile) return '';
  return h`<div class="sub">Mode : ${PERF_SHORT[e.profile] || e.profile}${e.requested && e.requested !== e.profile ? ' (demandé : ' + (PERF_SHORT[e.requested] || e.requested) + ')' : ''} · ${e.cores ?? '?'} cœurs · GPU ${e.use_gpu ? 'oui' : 'non'} · ${e.slots ?? 1} emplacement(s)${e.reduced ? h` · <span class="warn">réduit : ${(e.reasons || []).join(', ')}</span>` : ''}</div>`;
}

/* ---------- explication en clair d'une tache : but, reglages, etat EN CE MOMENT interprete, evolution ---------- */
// [libelle, explication, format] ; format : pct (0..1 -> %), num, int, dur (s), score
export const METRIC_FR = {
  recent200_winrate: ['Taux de victoire (200 dernières parties)', 'part des parties gagnées ; c’est LE chiffre qui doit monter', 'pct'],
  recent200_mean_return: ['Score moyen de récompense', 'note interne que l’IA cherche à augmenter (négatif = elle perd encore souvent / meurt tôt)', 'score'],
  recent200_progress: ['Avancée moyenne dans la partie', 'jusqu’où elle survit / s’étend avant la fin', 'pct'],
  env_steps: ['Décisions jouées', 'expérience accumulée depuis le début', 'int'], decisions_per_s: ['Vitesse (décisions/s)', 'nombre de décisions jouées chaque seconde sur ce PC', 'num'],
  episodes_finished: ['Parties terminées (dernier lot)', '', 'int'], wins: ['Victoires (dernier lot)', '', 'int'],
  entropy: ['Exploration (entropie)', 'haute = elle essaie encore beaucoup de choses au hasard ; doit baisser doucement quand elle apprend', 'num'],
  pg_loss: ['Perte de la politique', 'indicateur technique', 'num'], v_loss: ['Erreur de prédiction du score', 'doit baisser : elle comprend mieux ce qui mène à la victoire', 'num'],
  approx_kl: ['Ampleur des changements', 'trop haut (> 0,05) = apprentissage instable', 'num'], clipfrac: ['Mises à jour bridées', 'trop haut (> 30 %) = pas d’apprentissage trop grand', 'pct'],
  grad_norm: ['Norme du gradient', 'technique', 'num'], invalid_exec_frac: ['Actions refusées par le jeu', 'ordres impossibles ; doit rester sous quelques %', 'pct'],
  stage: ['Niveau du programme d’entraînement', 'commence contre peu de bots (niveau 0 : 20–50 bots) ; monte quand elle survit assez souvent (jusqu’au niveau 4 : 400 bots)', 'stage'],
  wall_s: ['Durée écoulée', '', 'dur'], elapsed_s: ['Durée écoulée', '', 'dur'], cpu_pct: ['Processeur', '', 'pctraw'], load1: ['Charge du PC', '', 'num'], ram_avail_gb: ['RAM libre (Go)', '', 'num'], gpu_util_0: ['GPU', '', 'pctraw'],
  winrate: ['Taux de victoire', '', 'pct'], ticks_per_s: ['Vitesse du moteur (ticks/s)', '', 'num'],
};
const STAGE_BOTS = ['20 à 50', '50 à 100', '100 à 200', '200 à 400', '400'];
export function fmtMetric(k, v) {
  if (typeof v !== 'number') return v == null ? '—' : String(v);
  const f = METRIC_FR[k]?.[2] || 'num', n = (x, d = 2) => Number(x).toLocaleString('fr-FR', { maximumFractionDigits: d });
  if (f === 'pct') return n(v * 100, 1) + ' %'; if (f === 'pctraw') return n(v, 0) + ' %'; if (f === 'int') return n(v, 0);
  if (f === 'dur') return v < 90 ? n(v, 0) + ' s' : v < 5400 ? n(v / 60, 0) + ' min' : n(v / 3600, 1) + ' h';
  if (f === 'stage') return 'niveau ' + v + (STAGE_BOTS[v] ? ' (' + STAGE_BOTS[v] + ' bots)' : '');
  return n(v, Math.abs(v) < 10 ? 3 : 1);
}
/* interpretation : [classe css, phrase] ; seulement des seuils simples et explicites (aucune conclusion scientifique : voir les evaluations appariees) */
function judge(k, v, t) {
  const steps = t.progress?.env_steps || 0;
  if (k === 'recent200_winrate') return v == null ? null : v === 0 ? (steps < 200000 ? ['', 'normal au début : elle apprend d’abord à survivre'] : ['warn', 'toujours aucune victoire après beaucoup de décisions : à surveiller']) : v < 0.2 ? ['', 'quelques victoires : elle progresse'] : v < 0.5 ? ['ok', 'gagne régulièrement'] : ['ok', 'gagne la majorité de ses parties à ce niveau'];
  if (k === 'invalid_exec_frac') return v > 0.1 ? ['warn', 'beaucoup d’ordres refusés'] : ['ok', 'faible : correct'];
  if (k === 'entropy') return null;
  if (k === 'approx_kl') return v > 0.05 ? ['warn', 'changements trop brusques'] : ['ok', 'stable'];
  if (k === 'decisions_per_s') return v < 20 ? ['warn', 'lent pour ce PC'] : null;
  return null;
}
const DIFF = { Easy: 'facile', Medium: 'moyenne', Hard: 'difficile', Impossible: 'impossible' };
const AGENT = a => !a ? 'l’agent' : typeof a === 'object' ? (a.from_task ? 'le modèle produit par la tâche ' + a.from_task : a.sha ? 'le modèle ' + String(a.sha).slice(0, 10) : 'un modèle') : { teacher: 'le « professeur » (IA scriptée de référence)', random: 'un joueur aléatoire' }[a] || 'le modèle ' + a;
export function explainTask(t) {
  const p = t.params || {}, pr = t.progress || {};
  let what = '', goal = '', next = '', settings = [];
  if (t.kind === 'ppo_train') {
    what = `L’IA joue des parties d’OpenFront contre des bots (${p.envs || 'plusieurs'} en même temps). Après chaque lot de décisions, elle corrige son réseau de neurones pour refaire plus souvent ce qui a mené à de bons résultats (méthode PPO, apprentissage par renforcement).${p.init_from || t.init_from ? ' Elle repart d’un modèle déjà entraîné.' : ' Elle part de zéro.'}`;
    goal = 'Objectif : survivre puis gagner contre de plus en plus de bots. Elle commence contre 20–50 bots ; quand elle survit assez souvent, le programme passe au niveau suivant (jusqu’à 400 bots).';
    next = `À la fin${p.max_decisions ? ' (budget de ' + Number(p.max_decisions).toLocaleString('fr-FR') + ' décisions)' : ''}, elle produit un modèle (checkpoint). Ce modèle sera évalué sur des cartes qu’elle n’a jamais vues, puis comparé partie par partie au meilleur modèle actuel (« champion ») : il ne le remplace que si la différence est statistiquement fiable. « Meilleur » = gagne plus souvent sur les mêmes parties.`;
    settings = [p.max_decisions && ['Budget', `${Number(p.max_decisions).toLocaleString('fr-FR')} décisions puis arrêt`], p.envs && ['Parties en parallèle', p.envs], p.lr && ['Vitesse d’apprentissage', p.lr + ' (plus haut = apprend plus vite mais plus instable)'],
      p.device && ['Matériel', p.device === 'cuda' ? 'carte graphique (CUDA)' : p.device], p.T && ['Décisions par lot et par partie', p.T], p.max_steps && ['Durée max d’une partie', p.max_steps + ' pas de jeu'], p.seed != null && ['Graine (reproductibilité)', p.seed]].filter(Boolean);
  } else if (t.kind === 'eval' || t.kind === 'paired_eval') {
    what = t.kind === 'eval' ? `Mesure le niveau de ${AGENT(p.agent)} : il joue une série de parties contre des bots et on compte les victoires. Aucun apprentissage ici.`
      : `Compare ${AGENT(p.agent_a)} et ${AGENT(p.agent_b)} sur EXACTEMENT les mêmes parties (mêmes cartes, mêmes graines), pour savoir lequel est meilleur sans que la chance fausse le résultat.`;
    goal = t.kind === 'eval' ? 'But : connaître son taux de victoire réel, sur des cartes de validation qu’il n’a jamais vues à l’entraînement.' : 'But : décider, avec un test statistique (McNemar), si le nouveau modèle bat vraiment l’ancien.';
    next = t.kind === 'eval' ? 'Le résultat (taux de victoire et intervalle de confiance) sert à choisir quel modèle comparer au champion.' : 'Si la différence est fiable, le nouveau modèle peut être promu champion ; sinon on garde l’ancien.';
    settings = [p.maps && ['Cartes', p.maps === 'heldout' ? 'cartes de validation (jamais vues à l’entraînement)' : p.maps], p.difficulties && ['Difficulté des bots', String(p.difficulties).split(',').map(d => DIFF[d] || d).join(', ')],
      p.per && ['Parties par difficulté et par carte', p.per], p.bots && ['Nombre de bots', p.bots], p.envs && ['Parties en parallèle', p.envs], p.sample && ['Politique', 'avec une part de hasard (échantillonnée)']].filter(Boolean);
  } else if (t.kind === 'selftest') { what = 'Vérifie que le moteur OpenFront et PyTorch fonctionnent sur le PC (une courte vraie partie).'; goal = 'But : valider une version du code avant de la distribuer à tous les PC.' }
  else if (t.kind === 'synthetic') what = 'Tâche de diagnostic sans calcul réel (vérifie le worker, les checkpoints et la reprise).';
  else if (t.kind === 'script') what = `Exécute le script du projet « ${p.script || '?'} ».`;
  const now = [];
  for (const k of ['recent200_winrate', 'stage', 'recent200_mean_return', 'recent200_progress', 'env_steps', 'decisions_per_s', 'entropy', 'invalid_exec_frac', 'wall_s', 'elapsed_s']) {
    if (pr[k] == null || typeof pr[k] === 'object' || (k === 'elapsed_s' && pr.wall_s != null)) continue;
    now.push({ k, label: METRIC_FR[k]?.[0] || k, value: fmtMetric(k, pr[k]), why: METRIC_FR[k]?.[1] || '', judge: judge(k, pr[k], t) });
  }
  const pg = progressOf(t); let eta = null;
  if (pg.frac && pg.frac > 0.01 && pg.frac < 1 && (pr.wall_s || pr.elapsed_s)) eta = (pr.wall_s || pr.elapsed_s) * (1 - pg.frac) / pg.frac;
  return { what, goal, next, settings, now, eta };
}
/* evolution depuis le debut (premier point des metriques) : rempli par le tiroir de la tache */
export function trendText(k, first, last) {
  if (typeof first !== 'number' || typeof last !== 'number') return '';
  const d = last - first, f = METRIC_FR[k]?.[2]; if (Math.abs(d) < 1e-9) return 'stable depuis le début';
  return (d > 0 ? '↑ ' : '↓ ') + (f === 'pct' ? (Math.abs(d) * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' points' : fmtMetric(k, Math.abs(d)).replace(' %', '')) + ' depuis le début';
}
export function explainCard(t, trend = {}) {
  const x = explainTask(t), hm = s => s < 90 ? Math.round(s) + ' s' : s < 5400 ? Math.round(s / 60) + ' min' : (s / 3600).toFixed(1) + ' h';
  if (!x.what) return '';
  return h`<details class="card"><summary><h3>Ce que fait cette tâche</h3></summary><p>${x.what}</p>${x.goal ? h`<p><b>${x.goal}</b></p>` : ''}${x.next ? h`<p class="sub">Et ensuite : ${x.next}</p>` : ''}
    ${x.settings.length ? h`<dl class="facts">${x.settings.map(([k, v]) => h`<dt>${k}</dt><dd>${String(v)}</dd>`)}</dl>` : ''}</details>
    ${x.now.length || x.eta ? h`<div class="card"><div class="card-h"><h3>En ce moment</h3>${x.eta ? h`<span class="sub">fin estimée dans ~${hm(x.eta)}</span>` : ''}</div><dl class="facts">${x.now.map(m => h`<dt title="${m.why}">${m.label}</dt><dd><b>${m.value}</b>${m.judge ? h` <span class="${m.judge[0]}">· ${m.judge[1]}</span>` : ''}${trend[m.k] ? h` <span class="sub">· ${trend[m.k]}</span>` : ''}</dd>`)}</dl></div>` : ''}`;
}
