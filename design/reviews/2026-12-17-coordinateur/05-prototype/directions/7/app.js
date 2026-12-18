// Maquette statique : ?ecran=accueil|tache|machines|creer|pc  &  ?theme=clair|sombre
(function () {
  const q = new URLSearchParams(location.search);
  const ecran = q.get('ecran') || 'accueil';
  const theme = q.get('theme') === 'sombre' ? 'sombre' : 'clair';
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name=theme-color]').content = theme === 'sombre' ? '#151412' : '#FFF1D6';

  const ic = (n, c = '') => `<svg class="i ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
  const ST = {
    fail: ['st-fail', 'x', 'Échouée'],
    off: ['st-off', 'off', 'Hors ligne'],
    pause: ['st-pause', 'pause', 'En pause'],
    busy: ['st-busy', 'play', 'Occupée'],
    free: ['st-free', 'check', 'Libre'],
    run: ['st-run', 'play', 'En cours'],
    queue: ['st-queue', 'clock', 'En file'],
    approve: ['st-approve', 'seal', 'À approuver'],
    live: ['st-live', 'live', 'En direct'],
  };
  const st = (k) => { const [c, i, l] = ST[k]; return `<span class="st ${c}">${ic(i)}${l}</span>`; };
  const blocks = (n, on, half = false) => {
    let s = '';
    for (let k = 0; k < n; k++) s += `<i class="${k < on ? 'on' : (half && k === on ? 'half' : '')}"></i>`;
    return `<span class="blocks" aria-hidden="true">${s}</span>`;
  };
  const sw = (on, label, dis) => `<button class="sw" role="switch" aria-checked="${on}" aria-label="${label}"${dis ? ' disabled' : ''}><span class="tr"></span></button>`;

  const machines = [
    { nm: 'PC salon', k: 'off', sub: 'Vue il y a 26 h', ic: 'off', hw: 'i5-10400F · 16 Go · RTX 3060', agent: '1.8' },
    { nm: 'Portable Aubin', k: 'pause', sub: 'Depuis 14:02', ic: 'pause', hw: 'Ryzen 7 5800U · 16 Go', agent: '3.2', sw: false },
    { nm: 'MSI', k: 'busy', sub: 'Entraînement PPO it5', ic: 'play', hw: 'i7-13700H · 32 Go · RTX 4070', cpu: 71, sw: true },
    { nm: 'cloud-ovh-1', k: 'free', sub: 'Aucune tâche compatible', ic: 'check', hw: 'EPYC 7543 · 16 Go · sans GPU', cpu: 12, sw: true },
  ];

  /* ---------- Blocs partagés ---------- */
  const search = (kbd) => `<label class="search">${ic('search')}<span class="sr">Rechercher</span><input type="search" placeholder="Machine, tâche ou action">${kbd ? '<span class="kbd">Ctrl K</span>' : ''}</label>`;
  const verdict = () => `<div class="verdict"><h1><span class="num">3</span>à traiter</h1></div>`;

  const todoFail = (pc) => `
    <article class="todo k-fail${pc ? ' dtodo' : ''}">
      <div>
        <div class="todo-h">${st('fail')}<span class="todo-when">Il y a 30 min</span></div>
        <h3>Éval it5 carte Monde</h3>
        <p class="meta">cloud-ovh-1 · 3 tentatives sur 3</p>
        <p class="cause mono">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
      </div>
      <div class="acts"><button class="btn ${pc ? 'btn-sm ' : ''}btn-y">${ic('retry')}Relancer</button><button class="btn ${pc ? 'btn-sm' : 'btn-sq'}" aria-label="Autres actions">${ic('dots')}${pc ? '<span class="sr">Autres actions</span>' : ''}</button></div>
    </article>`;
  const todoOff = (pc) => `
    <article class="todo k-off${pc ? ' dtodo' : ''}">
      <div>
        <div class="todo-h">${st('off')}<span class="todo-when">Depuis 26 h</span></div>
        <h3>PC salon</h3>
        <p class="meta">Moteur absent · agent 1.8</p>
      </div>
      <div class="acts"><button class="btn ${pc ? 'btn-sm ' : ''}btn-y">${ic('machine')}Voir la machine</button><button class="btn ${pc ? 'btn-sm' : 'btn-sq'}" aria-label="Autres actions">${ic('dots')}</button></div>
    </article>`;
  const todoVer = (pc) => `
    <article class="todo k-approve${pc ? ' dtodo' : ''}">
      <div>
        <div class="todo-h">${st('approve')}<span class="todo-when">En essai sur 1 machine</span></div>
        <h3>Version <span class="mono">ea67dc90</span></h3>
        <p class="meta">Remplacera <span class="mono">d4865a22</span> sur toutes les machines</p>
      </div>
      <div class="acts"><button class="btn ${pc ? 'btn-sm ' : ''}btn-y">${ic('seal')}Approuver</button><button class="btn ${pc ? 'btn-sm' : 'btn-sq'}" aria-label="Autres actions">${ic('dots')}</button></div>
    </article>`;

  // PC : élément à traiter sur deux lignes (tampon + titre + heure, puis contexte + actions)
  const dTodo = (k, stk, title, when, meta, icn, label) => `
    <article class="todo k-${k} dt">
      <div class="dt1">${st(stk)}<h3>${title}</h3><span class="todo-when">${when}</span></div>
      <div class="dt2"><p class="meta">${meta}</p><div class="acts"><button class="btn btn-sm btn-y">${ic(icn)}${label}</button><button class="btn btn-sm" style="width:44px;padding:0" aria-label="Autres actions">${ic('dots')}</button></div></div>
    </article>`;

  const hero = (pc) => `
    <button class="hero${pc ? ' sel' : ''}" aria-label="Ouvrir Entraînement PPO it5">
      <div class="hero-h">${st('run')}<span class="mach">${ic('machine', 's')}MSI</span></div>
      <h3>Entraînement PPO it5</h3>
      <div class="hero-row">
        <div class="pct">71<small>%</small></div>
        <div class="side"><span class="mono">212/300</span><br>Fin vers <b>18:47</b></div>
      </div>
      ${pc ? blocks(30, 21, true) : blocks(20, 14, true)}
      <div class="hero-f"><span>Taux de victoire</span><span><b>0,59</b> · meilleur 0,62</span></div>
    </button>`;

  const queueRow = () => `
    <div class="list queue"><button class="row">
      <span class="ic">${ic('clock')}</span>
      <span class="tx"><span class="nm">3 en file</span><span class="sub wrap" style="display:block">Éval it5 lot 1, lot 2, lot 3 · attendent le moteur réparé</span></span>
      <span class="chev">${ic('chev')}</span>
    </button></div>`;

  // ligne machine de l'accueil iPhone : nom + tampon, complément dessous, interrupteur à droite
  const homeMRow = (m) => `
    <div class="row">
      <span class="tx"><span class="nm">${m.nm}${st(m.k)}</span><span class="sub">${m.sub}</span></span>
      ${m.sw === undefined ? `<span class="chev">${ic('chev')}</span>` : sw(m.sw, (m.sw ? 'Mettre en pause ' : 'Reprendre ') + m.nm)}
    </div>`;

  const tabbar = (active, open) => {
    const t = (k, n, l, extra = '') => `<button class="tab${active === k ? ' on' : ''}"${active === k ? ' aria-current="page"' : ''}>${ic(n)}<span>${l}</span>${extra}</button>`;
    return `<nav class="tabbar" aria-label="Sections">
      ${t('accueil', 'home', 'Accueil', '<span class="bdg">3</span>')}
      ${t('taches', 'tasks', 'Tâches')}
      <button class="tab add${open ? ' is-open' : ''}" aria-label="Créer" aria-expanded="${!!open}"><span class="plus">${ic('plus')}</span><span class="l">Créer</span></button>
      ${t('machines', 'machine', 'Machines')}
      ${t('resultats', 'results', 'Résultats')}
      ${t('plus', 'more', 'Plus')}
    </nav>`;
  };

  /* ---------- Écrans iPhone ---------- */
  const accueil = () => `
    <main class="m">
      <header class="m-top"><span class="brand"><b>OF</b>OpenFront SI</span>${st('live')}</header>
      ${search()}
      ${verdict()}
      <div style="height:22px"></div>
      ${todoFail()}${todoOff()}${todoVer()}
      <div class="sec">En cours</div>
      ${hero()}
      ${queueRow()}
      <div class="sec">Machines <span class="n">4</span></div>
      <div class="list">${machines.map(homeMRow).join('')}</div>
    </main>
    ${tabbar('accueil')}`;

  const tache = () => `
    <div class="scrim"></div>
    <section class="sheet sheet-full" role="dialog" aria-label="Éval it5 carte Monde">
      <div class="grab"></div>
      <div class="sh-top">${st('fail')}<button class="btn btn-sm btn-sq" style="width:44px" aria-label="Fermer">${ic('x')}</button></div>
      <h1>Éval it5 carte Monde</h1>
      <p class="meta">Évaluation · 17:40, il y a 30 min</p>
      <div class="seg" role="tablist"><button class="on" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
      <div class="causebox"><div class="k">${ic('x', 's')}Cause</div><p class="mono">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p></div>
      <div class="facts">
        <div class="fact"><span class="k">Tentatives</span><span class="v pad"><span class="tries" aria-hidden="true"><i></i><i></i><i></i></span>3 sur 3</span></div>
        <button class="fact" style="width:100%;text-align:left"><span class="k">Machine</span><span class="v">cloud-ovh-1<span class="chev">${ic('chev', 's')}</span></span></button>
      </div>
      <div class="list linked"><button class="row">
        <span class="ic">${ic('clock')}</span>
        <span class="tx"><span class="nm">Bloque aussi 3 évals en file</span><span class="sub" style="display:block">Éval it5 lot 1, lot 2, lot 3</span></span>
        <span class="chev">${ic('chev')}</span>
      </button></div>
      <div class="sheet-acts">
        <button class="btn btn-lg btn-y">${ic('retry')}Relancer</button>
        <button class="btn">${ic('move')}Relancer ailleurs</button>
        <button class="btn">${ic('archive')}Classer</button>
      </div>
    </section>`;

  const machinesScreen = () => `
    <main class="m">
      <header class="m-top"><span class="brand"><b>OF</b>OpenFront SI</span>${st('live')}</header>
      ${search()}
      <div class="page-h"><h1>Machines</h1><span class="cnt">3 en ligne sur 4</span></div>
      <button class="btn btn-lg btn-y add-big"><span class="oi">${ic('plus')}</span>Ajouter un ordinateur</button>
      <div class="sec">À mettre à jour <span class="n">2</span></div>
      <div class="list upd">
        <div class="row"><span class="tx"><span class="nm">Portable Aubin</span><span class="sub wrap">Agent 3.2 · 3.3 disponible</span></span><button class="btn btn-sm btn-y">Mettre à jour</button></div>
        <div class="row"><span class="tx"><span class="nm">PC salon</span><span class="sub wrap">Agent 1.8 trop ancien · hors ligne</span></span><button class="btn btn-sm" disabled>Mettre à jour</button></div>
      </div>
      <div class="sec">Toutes <span class="n">4</span></div>
      <div class="list">
        ${machines.map((m) => `
        <div class="row mrow">
          <span class="ic k-${m.k}">${ic('machine')}</span>
          <span class="tx">
            <span class="nm">${m.nm}</span>
            <span style="display:block;margin-top:6px">${st(m.k)}</span><span class="sub" style="margin-top:6px">${m.sub}</span>
            <span class="hw mono" style="display:block">${m.hw}</span>
            ${m.cpu != null ? `<span class="mini">${blocks(10, Math.round(m.cpu / 10))}Processeur ${m.cpu} %</span>` : ''}
          </span>
          ${m.sw === undefined ? `<span class="chev">${ic('chev')}</span>` : sw(m.sw, (m.sw ? 'Mettre en pause ' : 'Reprendre ') + m.nm)}
        </div>`).join('')}
      </div>
      <div class="list" style="margin-top:14px"><button class="row" style="min-height:56px"><span class="tx"><span class="nm">Révoquées</span></span><span class="chev">${ic('chev')}</span></button></div>
    </main>
    ${tabbar('machines')}`;

  const creer = () => accueil().replace(tabbar('accueil'), '') + `
    <div class="scrim"></div>
    <section class="sheet sheet-bottom" role="dialog" aria-label="Créer">
      <div class="grab"></div>
      <div class="sh-top"><h2>Créer</h2><button class="btn btn-sm btn-sq" style="width:44px" aria-label="Fermer">${ic('x')}</button></div>
      <div class="opts">
        <button class="btn opt"><span class="oi y">${ic('newtask')}</span><span class="ol">Créer une tâche</span>${ic('chev', 'chev')}</button>
        <button class="btn opt"><span class="oi b">${ic('addpc')}</span><span class="ol">Ajouter un ordinateur</span>${ic('chev', 'chev')}</button>
        <button class="btn opt"><span class="oi p">${ic('target')}</span><span class="ol">Créer une évaluation</span>${ic('chev', 'chev')}</button>
      </div>
      <div style="height:84px"></div>
    </section>
    ${tabbar('accueil', true).replace('class="tabbar"', 'class="tabbar" style="z-index:50"')}`;

  /* ---------- PC ---------- */
  const curve = () => {
    // forme illustrative : 212 mises à jour, valeur actuelle 0,59, meilleure 0,62
    const N = 212, pts = [];
    for (let i = 0; i <= N; i += 4) {
      const base = 0.18 + 0.43 * (1 - Math.exp(-i / 60));
      const wob = 0.025 * Math.sin(i / 7) + 0.015 * Math.sin(i / 2.3);
      pts.push([i, Math.min(0.615, base + wob)]);
    }
    pts.push([176, 0.62]); pts.sort((a, b) => a[0] - b[0]);
    pts[pts.length - 1] = [212, 0.59];
    const W = 500, H = 150, pl = 34, pb = 20, pt = 8;
    const x = (i) => pl + (i / 300) * (W - pl - 6);
    const y = (v) => pt + (1 - v / 0.8) * (H - pt - pb);
    const d = pts.map((p, k) => `${k ? 'L' : 'M'}${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`).join(' ');
    const grid = [0.2, 0.4, 0.6].map((v) => `<line x1="${pl}" x2="${W - 6}" y1="${y(v)}" y2="${y(v)}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="3 4"/><text x="${pl - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" font-weight="700" fill="var(--muted)">${String(v).replace('.', ',')}</text>`).join('');
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Taux de victoire sur 212 mises à jour, actuel 0,59, meilleur 0,62">
      ${grid}
      <rect x="${x(212)}" y="${pt}" width="${x(300) - x(212)}" height="${H - pt - pb}" fill="var(--paper)" stroke="var(--muted)" stroke-width="1" stroke-dasharray="3 4"/>
      <line x1="${pl}" x2="${W - 6}" y1="${H - pb}" y2="${H - pb}" stroke="var(--ink)" stroke-width="2.5"/>
      <text x="${pl}" y="${H - 4}" font-size="11" font-weight="700" fill="var(--muted)">0</text>
      <text x="${x(212)}" y="${H - 4}" text-anchor="middle" font-size="11" font-weight="800" fill="var(--ink)">212</text>
      <text x="${W - 6}" y="${H - 4}" text-anchor="end" font-size="11" font-weight="700" fill="var(--muted)">300</text>
      <path d="${d}" fill="none" stroke="var(--b)" stroke-width="3.5" stroke-linejoin="miter"/>
      <rect x="${x(176) - 6}" y="${y(0.62) - 6}" width="12" height="12" fill="var(--y)" stroke="var(--ink)" stroke-width="2.5"/>
      <rect x="${x(212) - 6}" y="${y(0.59) - 6}" width="12" height="12" fill="var(--b)" stroke="var(--ink)" stroke-width="2.5"/>
    </svg>`;
  };

  const res = (k, v, n) => `<div><div class="k">${k}<span>${v}</span></div>${blocks(20, n)}</div>`;

  const pc = () => {
    const nav = (n, l, on, b) => `<a href="#"${on ? ' class="on" aria-current="page"' : ''}>${ic(n)}${l}${b ? `<span class="bdg">${b}</span>` : ''}</a>`;
    return `
    <div class="d">
      <aside class="rail">
        <span class="brand"><b>OF</b>OpenFront SI</span>
        <button class="btn btn-y">${ic('plus')}Créer</button>
        <nav class="nav" aria-label="Sections">
          ${nav('home', 'Accueil', true, 3)}${nav('tasks', 'Tâches')}${nav('machine', 'Machines')}${nav('results', 'Résultats')}
        </nav>
        <div class="nav-h">Plus</div>
        <nav class="nav" style="margin-top:0">
          ${nav('version', 'Versions du code')}${nav('pilot', 'Pilotage automatique')}${nav('logs', 'Journaux')}${nav('store', 'Stockage et publication')}${nav('key', 'Accès et jetons')}${nav('diag', 'Diagnostics')}${nav('tool', 'Atelier')}${nav('prefs', 'Préférences')}
        </nav>
        <div class="rail-f"><span>Aubin</span>${st('live')}</div>
      </aside>

      <main class="mid">
        <div class="mid-top">${search(true)}</div>
        ${verdict()}
        <div style="height:18px"></div>
        ${dTodo('fail', 'fail', 'Éval it5 carte Monde', 'Il y a 30 min', 'cloud-ovh-1 · 3 tentatives sur 3 · moteur introuvable', 'retry', 'Relancer')}
        ${dTodo('off', 'off', 'PC salon', 'Depuis 26 h', 'Moteur absent · agent 1.8', 'machine', 'Voir la machine')}
        ${dTodo('approve', 'approve', 'Version <span class="mono">ea67dc90</span>', '', 'En essai sur 1 machine · remplacera <span class="mono">d4865a22</span>', 'seal', 'Approuver')}
        <div class="sec">En cours</div>
        ${hero(true)}
        ${queueRow()}
        <div class="sec">Machines <span class="n">4</span></div>
        <div class="list dm">${machines.map((m) => `
          <button class="row"><span class="ic k-${m.k}">${ic('machine', 's')}</span><span class="nm">${m.nm}</span><span>${st(m.k)}</span><span class="sub">${m.sub}</span><span class="chev">${ic('chev')}</span></button>`).join('')}
        </div>
      </main>

      <section class="det" aria-label="Entraînement PPO it5">
        <div class="det-h">
          <div class="sh-top">${st('run')}<button class="btn btn-sq" aria-label="Fermer le détail">${ic('x')}</button></div>
          <h1>Entraînement PPO it5</h1>
          <p class="meta">Entraînement · MSI · démarré à 16:40, il y a 1 h 30</p>
          <div class="seg" role="tablist"><button class="on" role="tab" aria-selected="true">Résumé</button><button role="tab">Métriques</button><button role="tab">Journal</button><button role="tab">Configuration</button></div>
        </div>
        <div class="det-b">
          <div class="prog">
            <div class="pct">71<small>%</small></div>
            <div class="kv">
              <div><div class="k">Mises à jour</div><div class="v mono">212/300</div></div>
              <div><div class="k">Fin estimée</div><div class="v">18:47</div></div>
            </div>
            ${blocks(30, 21, true)}
          </div>
          <div class="chart">
            <div class="chart-h"><b>Taux de victoire</b><span class="vals"><span>Actuel <strong>0,59</strong></span><span>Meilleur <strong>0,62</strong></span><span>Perte <strong>0,33</strong></span></span></div>
            ${curve()}
          </div>
          <div class="sec" style="margin:18px 0 10px">MSI</div>
          <div class="res">
            ${res('Processeur', '71 %', 14)}${res('GPU', '88 %', 18)}${res('Mémoire', '22,6/32 Go', 14)}${res('VRAM', '7,9/12 Go', 13)}
          </div>
        </div>
        <div class="det-f">
          <button class="btn btn-y" style="flex:1">${ic('pause')}Suspendre</button>
          <button class="btn btn-c">${ic('x')}Annuler</button>
        </div>
      </section>
    </div>`;
  };

  const SCREENS = { accueil, tache, machines: machinesScreen, creer, pc };
  document.getElementById('app').innerHTML = (SCREENS[ecran] || accueil)();
})();
