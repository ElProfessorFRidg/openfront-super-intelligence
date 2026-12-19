/* Composants partagés : anneau, courbe, interrupteur, pastilles, listes, segments, calculs d'état. */
(function (NC) {
'use strict';
const { I, G, S, MACH, WORD, GLYPH } = NC;

/* ---------- Calculs d'état ---------- */
NC.isDesk = () => matchMedia('(min-width: 900px)').matches;
NC.ro = () => S.mode === 'horsligne' || S.mode === 'lecture';
NC.machines = () => NC.ORDER.filter((id) => !S.revoked.includes(id));
NC.comp = (id) => {
  const st = S.m[id];
  if (st === 'offline') return 'vue il y a 26 h';
  if (st === 'stopping') return 'arrêt à la fin de la tâche';
  if (st === 'paused') return 'depuis ' + (S.since[id] || '18:10');
  if (st === 'busy') return 'Entraînement PPO it5';
  if (id === 'msi' && S.ppo === 'suspended') return 'PPO it5 suspendu';
  return 'aucune tâche compatible';
};
NC.online = () => NC.machines().filter((k) => S.m[k] !== 'offline').length;
NC.todos = () => {
  const t = [];
  if (S.evalState === 'failed' && !S.evalLater) t.push('eval');
  if (S.m.pcsalon === 'offline' && !S.pcLater && !S.revoked.includes('pcsalon')) t.push('pcsalon');
  if (S.version === 'pending') t.push('version');
  return t;
};
NC.ppoWord = () => ({ running: 'En cours', suspended: 'Suspendue', cancelled: 'Annulée' })[S.ppo];
NC.ppoGlyph = () => ({ running: 'running', suspended: 'paused', cancelled: 'offline' })[S.ppo];
/* état courant d'une tâche */
NC.taskState = (t) => {
  if (t.id === 'ppo') return S.ppo === 'running' ? 'running' : S.ppo;
  if (t.id === 'eval') return ({ failed: 'failed', queued: 'ready', archived: 'archived' })[S.evalState];
  return t.state;
};
NC.allTasks = () => [...S.extra, ...NC.TASKS];
NC.task = (id) => NC.allTasks().find((t) => t.id === id);
NC.taskLine = (t) => {
  const st = NC.taskState(t);
  if (t.id === 'ppo') return 'MSI · <span class="mono">212/300</span> · 71 %';
  if (t.id === 'eval') return st === 'failed' ? 'cloud-ovh-1 · <span class="mono">3 sur 3</span>' : 'attend le moteur réparé';
  if (st === 'ready') return (t.machine || 'Aucune machine') + ' · ' + (t.why || NC.waitWhy());
  if (t.res) { const e = NC.EVALS.find((x) => x.id === t.res); if (e) return `${t.machine} · <span class="mono">${e.k}/${e.n}</span> · ${e.pct} %`; }
  if (t.id === 'pair') return 'MSI · Professeur meilleur';
  if (t.id === 'replay') return 'MSI · <span class="mono">4</span> paires';
  return t.machine || '';
};
NC.queued = () => NC.allTasks().filter((t) => NC.taskState(t) === 'ready').length;
NC.EXP_TASKS = ['ppo', 'lot1', 'lot2', 'lot3', 'eval'];
NC.GROUPS = [
  ['follow', 'À suivre', (st) => ['running', 'failed', 'ready', 'suspended', 'held'].includes(st)],
  ['running', 'En cours', (st) => st === 'running'],
  ['ready', 'En file', (st) => st === 'ready'],
  ['failed', 'Échecs', (st) => st === 'failed'],
  ['done', 'Terminées', (st) => ['done', 'cancelled', 'archived'].includes(st)],
  ['fav', 'Favoris', (st, t) => !!S.fav[t.id]],
  ['exp', 'Par expérience', () => true],
  ['all', 'Toutes', () => true]
];

/* ---------- Graphismes ---------- */
const WR = [0.31,0.33,0.32,0.36,0.38,0.37,0.41,0.43,0.42,0.46,0.47,0.49,0.48,0.51,0.53,0.52,0.55,0.56,0.58,0.57,0.60,0.61,0.62,0.60,0.59,0.60,0.59];
let uid = 0;
/* Courbe du taux de victoire. Seuls 0,59 (dernier point) et 0,62 (meilleur) viennent des données : le tracé est illustratif. */
NC.curve = (w, h, axes) => {
  const id = 'cg' + (uid++);
  const L = axes ? 32 : 2, R = 8, T = axes ? 12 : 8, B = axes ? 22 : 6;
  const min = axes ? 0.25 : 0.28, max = 0.68, iw = w - L - R, ih = h - T - B;
  const x = (k) => L + (k / (WR.length - 1)) * (212 / 300) * iw;
  const y = (v) => T + (1 - (v - min) / (max - min)) * ih;
  const pts = WR.map((v, k) => [x(k), y(v)]);
  const line = pts.map((p) => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
  const area = `M${pts[0][0]},${h - B} L` + line.replace(/ /g, ' L') + ` L${pts[pts.length - 1][0]},${h - B} Z`;
  const [xe, ye] = pts[pts.length - 1];
  let g = '';
  if (axes) {
    [0.3, 0.4, 0.5, 0.6].forEach((v) => { g += `<line class="c-grid" x1="${L}" x2="${w - R}" y1="${y(v)}" y2="${y(v)}"/><text class="c-lab" x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${String(v).replace('.', ',')}</text>`; });
    [0, 100, 200, 300].forEach((u) => { g += `<text class="c-lab" x="${L + u / 300 * iw}" y="${h - 4}" text-anchor="${u === 0 ? 'start' : u === 300 ? 'end' : 'middle'}">${u}</text>`; });
  }
  return `<svg class="curve" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Taux de victoire : 0,59 à la mise à jour 212, meilleur 0,62">
    <defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" class="c-a0"/><stop offset="1" class="c-a1"/></linearGradient></defs>
    ${g}<line class="c-best" x1="${L}" x2="${w - R}" y1="${y(0.62)}" y2="${y(0.62)}"/>
    <line class="c-rest" x1="${xe}" x2="${w - R}" y1="${h - B}" y2="${h - B}"/>
    <path d="${area}" fill="url(#${id})"/><polyline class="c-line" points="${line}"/>
    <circle class="c-dot" cx="${xe}" cy="${ye}" r="4.5"/></svg>`;
};
NC.ring = (size, stroke, pct, inner, ticks = true) => {
  const c = size / 2, r = (size - stroke) / 2 - 2, C = 2 * Math.PI * r, a = -Math.PI / 2 + pct * 2 * Math.PI;
  let t = '';
  if (ticks) for (let k = 0; k < 60; k++) {
    const an = k / 60 * 2 * Math.PI - Math.PI / 2, r1 = r - stroke / 2 - 4, r2 = r1 - (k % 5 ? 2.5 : 5);
    t += `<line x1="${(c + r1 * Math.cos(an)).toFixed(1)}" y1="${(c + r1 * Math.sin(an)).toFixed(1)}" x2="${(c + r2 * Math.cos(an)).toFixed(1)}" y2="${(c + r2 * Math.sin(an)).toFixed(1)}"/>`;
  }
  return `<div class="ring" style="width:${size}px;height:${size}px"><svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" aria-hidden="true">
      <g class="r-ticks">${t}</g><circle class="r-track" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}"/>
      <circle class="r-groove" cx="${c}" cy="${c}" r="${r - stroke / 2 + .5}"/>
      <circle class="r-val" cx="${c}" cy="${c}" r="${r}" stroke-width="${stroke}" stroke-dasharray="${(C * pct).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 ${c} ${c})"/>
      <circle class="r-head" cx="${(c + r * Math.cos(a)).toFixed(1)}" cy="${(c + r * Math.sin(a)).toFixed(1)}" r="${stroke / 2 - 2.5}"/>
    </svg><div class="ring-in">${inner}</div></div>`;
};

/* ---------- Petits composants ---------- */
NC.sw = (id) => {
  const st = S.m[id], on = st === 'busy' || st === 'free';
  return `<button class="sw ${on ? 'on' : ''}" role="switch" aria-checked="${on}" data-a="sw" data-id="${id}" data-w="1" aria-label="Recevoir des tâches : ${MACH[id].name}"><span class="sw-k"></span></button>`;
};
/* interrupteur générique avec libellé visible (démarrage automatique, versions en essai, mise à jour automatique) */
NC.sw2 = (on, act, id, label) => `<div class="sw-line"><span>${label}</span><button class="sw ${on ? 'on' : ''}" role="switch" aria-checked="${!!on}" data-a="${act}" data-id="${id}" data-w="1" aria-label="${label}"><span class="sw-k"></span></button></div>`;
/* moteur d'une machine : état (forme + mot) et action près de l'objet */
NC.ENG = { ok: ['done', 'Présent', ''], absent: ['offline', 'Absent', 'w-warn'], broken: ['failed', 'À réparer', 'w-fail'], installing: ['running', 'Installation en cours', ''], requested: ['pending', 'Installation demandée', ''] };
NC.engineCard = (id) => {
  const e = S.engine[id], [g, w, cls] = NC.ENG[e], name = MACH[id].name;
  const why = { ok: 'vérifié', absent: 'installation interrompue à «&nbsp;Collecting torch&nbsp;»', broken: 'node a quitté avec le code 1 (tsconfig)',
    installing: `étape <span class="mono">${S.install.step + 1}</span> sur <span class="mono">3</span>`, requested: 'démarrera à la reconnexion' }[e];
  const btn = { ok: `<button class="pill glass xs" data-a="layer" data-k="engine" data-id="${id}" data-w="1">Réparer</button>`,
    absent: `<button class="pill ac sm" data-a="layer" data-k="engine" data-id="${id}" data-w="1">${I('update')}Installer</button>`,
    broken: `<button class="pill ac sm" data-a="layer" data-k="engine" data-id="${id}" data-w="1">${I('tool')}Réparer</button>`,
    installing: `<button class="pill glass xs" data-a="layer" data-k="install" data-id="${id}">Suivre</button>`,
    requested: `<button class="pill glass xs" data-a="eng-cancel" data-id="${id}" data-w="1">Annuler la demande</button>` }[e];
  return `<div class="card eng" id="eng-${id}">${NC.pastille(g, e === 'broken' ? 'p-fail' : e === 'absent' ? 'p-warn' : 'p-neutral')}<span class="mr-t"><b>Moteur</b><span>${NC.stw(g, w, cls)} · ${why}</span></span>${btn}</div>`;
};
NC.fixBtn = () => S.engine.cloud === 'broken' ? `<button class="pill glass sm fix" data-a="layer" data-k="engine" data-id="cloud" data-w="1">${I('tool')}Réparer le moteur de cloud-ovh-1</button>`
  : S.engine.cloud === 'installing' ? `<button class="pill glass sm fix" data-a="layer" data-k="install" data-id="cloud">${I('tool')}Moteur en réparation · suivre</button>` : '';
NC.onlineLabel = () => S.mode === 'horsligne' ? 'dernier état connu à 18:02' : `${NC.online()} en ligne sur ${NC.machines().length}`;
NC.oldBanner = () => S.mode === 'ancien' ? `<p class="banner" role="status">${G('warn')}Données de <span class="mono">18:02</span></p>` : '';
/* vues enregistrées (clé « ofsi-views » de l'existant, sous try/catch) */
NC.views = () => { try { return JSON.parse(NC.store.get('ofsi-views') || '[]'); } catch (e) { return []; } };
NC.saveViews = (v) => NC.store.set('ofsi-views', JSON.stringify(v));
NC.waitWhy = () => S.engine.cloud === 'ok' ? 'partent sur cloud-ovh-1' : 'attend le moteur réparé';
NC.pastille = (g, cls) => `<span class="pst ${cls}">${G(g)}</span>`;
NC.stw = (g, w, cls = '') => `<span class="stw ${cls}">${G(g)}${w}</span>`;
NC.qa = (icon, label, a, extra = '') => `<button class="qa" data-a="${a}" ${extra}><span class="orb">${I(icon)}</span><span class="qa-l">${label}</span></button>`;
NC.more = (id) => `<button class="rbtn more" data-a="more" data-id="${id}" aria-label="Autres actions">${I('dots')}</button>`;
NC.kv = (rows) => `<dl class="card kv">${rows.map(([k, v]) => `<div ${String(v).replace(/<[^>]+>/g, '').length > 40 ? 'class="wide"' : ''}><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
NC.logs = (lines) => `<ol class="card log">${lines.map((l) => `<li><span class="mono">${l.slice(0, 5)}</span><span>${l.slice(6)}</span></li>`).join('')}</ol>`;
NC.bars = (rows) => `<div class="card bars">${rows.map((p) => `<div><span>${p[0]}</span><i style="--v:${p[1]}"></i><b class="mono">${p[2]}</b></div>`).join('')}</div>`;
/* segments : [clé, libellé, compte facultatif] */
NC.seg = (items, cur, act, label, scroll = false) => {
  const s = `<div class="seg" role="tablist" aria-label="${label}">${items.map(([k, l, n]) => `<button role="tab" aria-selected="${k === cur}" data-a="${act}" data-t="${k}">${l}${n !== undefined ? `<span class="n">${n}</span>` : ''}</button>`).join('')}</div>`;
  return scroll ? `<div class="seg-scroll">${s}</div>` : s;
};
NC.row = ({ g, gc = 'p-neutral', title, sub, act, end = '', chev = true, sel = false }) =>
  `<div class="row ${sel ? 'is-sel' : ''}" ${act}>${NC.pastille(g, gc)}<button class="mr-t" ${act}><b>${title}</b><span>${sub}</span></button>${end}${chev ? I('chev', 'chev') : ''}</div>`;
NC.empty = (txt, g = 'free') => `<div class="card empty mute">${NC.pastille(g, 'p-neutral')}<p>${txt}</p></div>`;
NC.subHead = (title, n = '') => {
  const back = NC.PARENT[NC.S.view] || 'plus', backT = back === 'plus' ? 'Plus' : NC.TITLES[back];
  return `<header class="sub-h"><button class="rbtn" data-a="go" data-v="${back}" aria-label="Retour : ${backT}">${I('back')}</button><h1 class="pg-t" tabindex="-1">${title}</h1>${n ? `<span class="pg-n">${n}</span>` : ''}</header>`;
};
NC.pageHead = (title, n = '') => `<header class="pg-h"><h1 class="pg-t" tabindex="-1">${title}</h1>${n ? `<span class="pg-n">${n}</span>` : ''}</header>`;
NC.skeleton = () => `<div class="skel skel-line" style="margin-top:22px;width:46%"></div><div class="skel skel-title"></div>
  <div class="todo-list">${[212, 206, 150].map((h) => `<div class="skel" style="height:${h}px"></div>`).join('')}</div>`;
})(window.NC);
