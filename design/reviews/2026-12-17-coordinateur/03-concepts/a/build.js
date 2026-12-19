// Génère les maquettes fil de fer du concept A (fichiers HTML autonomes, CSS intégré).
// Usage : node build.js   (écrit les .html dans ce dossier)
const fs = require('fs');
const path = require('path');
const OUT = __dirname;
const N = '\u00a0'; // espace insécable

/* ---------- Icônes et formes d'état (SVG, gris uniquement) ---------- */
const ico = {
  search: '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#111" stroke-width="1.8"><circle cx="8.5" cy="8.5" r="5.5"/><path d="M13 13l4.5 4.5"/></svg>',
  close: '<svg width="18" height="18" viewBox="0 0 18 18" stroke="#111" stroke-width="1.8"><path d="M4 4l10 10M14 4L4 14"/></svg>',
  more: '<svg width="20" height="20" viewBox="0 0 20 20" fill="#111"><circle cx="4" cy="10" r="1.7"/><circle cx="10" cy="10" r="1.7"/><circle cx="16" cy="10" r="1.7"/></svg>',
  chev: '<svg class="chev" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="#6b6b6b" stroke-width="1.8"><path d="M1 1l6 6-6 6"/></svg>',
  plus: '<svg width="18" height="18" viewBox="0 0 18 18" stroke="#111" stroke-width="1.8"><path d="M9 3v12M3 9h12"/></svg>',
  home: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/></svg>',
  tasks: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 5l1.2 1.2L7 4.5M4 11l1.2 1.2L7 10.5M4 17l1.2 1.2L7 16.5"/></svg>',
  results: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20h16"/><path d="M6 16v-4M11 16V7M16 16v-6"/></svg>',
  grid: '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="4" width="6.5" height="6.5"/><rect x="13.5" y="4" width="6.5" height="6.5"/><rect x="4" y="13.5" width="6.5" height="6.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5"/></svg>',
};
// formes d'état : toujours accompagnées d'un mot
const st = {
  actif: '<svg class="st" width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5.5" fill="#111"/></svg>',
  libre: '<svg class="st" width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5" fill="none" stroke="#111" stroke-width="1.6"/></svg>',
  pause: '<svg class="st" width="14" height="14" viewBox="0 0 14 14" fill="#111"><rect x="2.5" y="2" width="3.2" height="10"/><rect x="8.3" y="2" width="3.2" height="10"/></svg>',
  horsligne: '<svg class="st" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#111" stroke-width="1.6"><circle cx="7" cy="7" r="5" stroke-dasharray="2.2 1.8"/><path d="M3 11L11 3"/></svg>',
  echec: '<svg class="st" width="14" height="14" viewBox="0 0 14 14"><path d="M7 1.2L13.2 12.4H.8z" fill="#111"/><path d="M7 5v3.4" stroke="#fff" stroke-width="1.5"/><circle cx="7" cy="10.3" r=".9" fill="#fff"/></svg>',
  essai: '<svg class="st" width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5" fill="none" stroke="#111" stroke-width="1.6"/><path d="M7 2a5 5 0 0 1 0 10z" fill="#111"/></svg>',
  file: '<svg class="st" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#111" stroke-width="1.6"><rect x="2" y="2" width="10" height="10"/></svg>',
  reussie: '<svg class="st" width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#111" stroke-width="2"><path d="M2 7.5l3.2 3.2L12 3.8"/></svg>',
};

/* ---------- Feuille de style commune ---------- */
const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
:root{--ink:#111;--ink2:#444;--ink3:#666;--line:#d4d4d4;--line2:#e8e8e8;--bg:#fff;--bg2:#f3f3f3;--bg3:#e9e9e9}
html{-webkit-text-size-adjust:100%}
body{font:15px/1.4 -apple-system,BlinkMacSystemFont,system-ui,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg);-webkit-tap-highlight-color:transparent}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
h1,h2,h3{font-weight:600}
.num{font-variant-numeric:tabular-nums}
.st{flex:none;display:inline-block;vertical-align:-2px}
.chev{flex:none}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.g2{color:var(--ink2)} .g3{color:var(--ink3)}
.small{font-size:13px}

/* boutons */
.btn{min-height:44px;padding:0 16px;border:1.5px solid var(--ink);border-radius:8px;display:inline-flex;align-items:center;justify-content:center;gap:8px;font-weight:600;font-size:15px;white-space:nowrap;background:#fff}
.btn.pri{background:var(--ink);color:#fff}
.btn.ghost{border-color:var(--line)}
.btn.icon{width:44px;padding:0}
.btn.wide{width:100%}
.btn.danger{border-color:var(--line);text-decoration:underline;text-underline-offset:3px}
.btn:disabled{border-color:var(--line);color:var(--ink3);background:var(--bg2)}
.btn:active,.btn.pressed{background:var(--bg3)}
.btn.pri:active{background:#333}
.lnk{min-height:44px;display:inline-flex;align-items:center;gap:6px;font-weight:600;text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px}

/* ---------- iPhone ---------- */
.ph{width:390px;min-height:844px;display:flex;flex-direction:column;padding-top:47px}
.ph main{flex:1;padding:0 16px 24px}
.status{position:absolute;top:0;left:0;width:390px;height:47px;display:flex;align-items:center;justify-content:space-between;padding:0 28px 0 36px;font-weight:600;font-size:15px}
.top{display:flex;align-items:flex-start;justify-content:space-between;padding:8px 0 14px}
.top h1{font-size:30px;line-height:36px;letter-spacing:-.3px}
.fresh{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink2);margin-top:2px}
.fresh i{width:8px;height:8px;border-radius:50%;background:#111;display:inline-block}
.sec{margin-top:22px}
.sec>h2{font-size:13px;font-weight:600;color:var(--ink2);display:flex;justify-content:space-between;align-items:baseline;padding-bottom:6px;border-bottom:1.5px solid var(--ink)}
.sec>h2 .lnk{min-height:44px;margin:-14px 0 -12px;font-size:13px}

/* À traiter */
.item{padding:14px 0 14px;border-bottom:1px solid var(--line)}
.item .hd{display:flex;align-items:flex-start;gap:8px;min-height:44px}
.item .hd .st{margin-top:4px}
.item .hd .t{flex:1}
.item .hd b{font-size:17px;line-height:22px;display:block}
.item .meta{font-size:13px;color:var(--ink2);margin-top:2px}
.item .cause{margin:8px 0 0 22px;padding:8px 10px;border-left:3px solid var(--ink);background:var(--bg2);font-size:13px;line-height:1.45}
.item .acts{display:flex;gap:8px;margin:12px 0 0 22px;flex-wrap:wrap}
.todo-first{border-top:0}

/* En cours */
.run{display:block;padding:14px 0;border-bottom:1px solid var(--line)}
.run .r1{display:flex;align-items:center;gap:8px}
.run .r1 b{font-size:17px;flex:1}
.run .r2{margin-left:22px;color:var(--ink2);font-size:13px;display:flex;justify-content:space-between}
.bar{height:6px;background:var(--bg3);margin:8px 0 0 22px;position:relative}
.bar i{position:absolute;left:0;top:0;bottom:0;background:var(--ink)}
.run .r3{display:flex;align-items:center;gap:10px;margin:10px 0 0 22px;font-size:13px;color:var(--ink2)}
.run .r3 span{flex:1}
.line{display:flex;align-items:center;gap:8px;min-height:52px;border-bottom:1px solid var(--line)}
.line .t{flex:1;min-width:0}
.line .t b{font-weight:600}
.line .t small{display:block;font-size:13px;color:var(--ink2)}

/* Machines */
.mach{display:flex;align-items:center;gap:10px;min-height:64px;padding:10px 0;border-bottom:1px solid var(--line)}
.mach .info{flex:1;min-width:0;display:flex;gap:8px;align-items:flex-start}
.mach .info .st{margin-top:4px}
.mach .info b{font-size:16px;display:block}
.mach .info span{display:block;font-size:13px;color:var(--ink2)}
.mach .info span.q{color:var(--ink3)}
.add{display:flex;align-items:center;gap:8px;min-height:52px;font-weight:600}

/* Récents */
.res{display:flex;align-items:center;gap:8px;min-height:56px;border-bottom:1px solid var(--line)}
.res .t{flex:1}
.res .t small{display:block;font-size:13px;color:var(--ink2)}
.res time{font-size:13px;color:var(--ink3)}

/* barre d'onglets */
.tabs{position:sticky;bottom:0;background:#fff;border-top:1px solid var(--line);display:flex;padding:6px 8px 34px}
.tabs a{flex:1;display:flex;flex-direction:column;align-items:center;gap:2px;min-height:50px;justify-content:center;font-size:11px;font-weight:600;color:var(--ink3);position:relative}
.tabs a[aria-current]{color:var(--ink)}
.tabs a[aria-current]::before{content:"";position:absolute;top:-7px;left:30%;right:30%;height:2px;background:var(--ink)}
.badge{position:absolute;top:2px;left:calc(50% + 6px);min-width:18px;height:18px;border-radius:9px;background:#111;color:#fff;font-size:11px;line-height:18px;text-align:center;padding:0 5px;border:2px solid #fff;box-sizing:content-box}

/* feuilles (iPhone) */
.peek{position:relative;height:70px;overflow:hidden;padding:0 16px}
.peek::after{content:"";position:absolute;inset:0;background:rgba(0,0,0,.42)}
.dimbg{background:#6c6c6c}
.sheet{background:#fff;border-radius:14px 14px 0 0;flex:1;padding:0 16px 40px;position:relative}
.grab{width:40px;height:5px;border-radius:3px;background:var(--line);margin:8px auto 4px}
.sh-hd{display:flex;align-items:flex-start;gap:8px;padding:6px 0 12px;border-bottom:1.5px solid var(--ink)}
.sh-hd .t{flex:1}
.sh-hd h1{font-size:22px;line-height:28px}
.sh-hd p{font-size:13px;color:var(--ink2);display:flex;gap:6px;align-items:center;margin-top:2px}
.blk{padding:14px 0;border-bottom:1px solid var(--line)}
.blk>h3{font-size:13px;color:var(--ink2);font-weight:600;margin-bottom:8px}
.kv{display:grid;grid-template-columns:120px 1fr;row-gap:6px;font-size:14px}
.kv dt{color:var(--ink2)}
.kv dd{font-variant-numeric:tabular-nums}
.radio{display:flex;gap:12px;align-items:flex-start;padding:10px 0;min-height:56px;border-bottom:1px solid var(--line2)}
.radio:last-child{border-bottom:0}
.radio .o{flex:none;width:22px;height:22px;border-radius:50%;border:1.8px solid var(--ink);margin-top:1px;position:relative}
.radio.on .o::after{content:"";position:absolute;inset:4px;border-radius:50%;background:var(--ink)}
.radio.off{color:var(--ink3)}
.radio.off .o{border-color:var(--line);background:var(--bg2)}
.radio b{display:block;font-weight:600}
.radio small{display:block;font-size:13px;color:var(--ink2)}
.radio.off small{color:var(--ink3)}
.menu a{display:flex;align-items:center;min-height:48px;border-bottom:1px solid var(--line2);justify-content:space-between}
.danger-zone{margin-top:8px}
.danger-zone h3{font-size:13px;color:var(--ink2);margin-bottom:4px}
.danger-zone a{display:flex;align-items:center;min-height:48px;font-weight:600;text-decoration:underline;text-underline-offset:3px;border-bottom:1px solid var(--line2)}
.meter{display:grid;grid-template-columns:96px 1fr 92px;align-items:center;gap:10px;font-size:14px;min-height:28px}
.meter .bar{margin:0}
.meter dd{text-align:right;font-variant-numeric:tabular-nums}
.big{font-size:28px;font-weight:600;letter-spacing:-.3px;font-variant-numeric:tabular-nums}
.toggle{display:flex;justify-content:space-between;align-items:center;min-height:52px;border-bottom:1px solid var(--line2)}
.sw{width:51px;height:31px;border-radius:16px;border:1.5px solid var(--ink);position:relative}
.sw::after{content:"";position:absolute;top:3px;left:3px;width:22px;height:22px;border-radius:50%;background:var(--ink)}
.sw.on{background:var(--ink)}.sw.on::after{left:23px;background:#fff}

/* dialogue de confirmation */
.dlg{position:absolute;left:8px;right:8px;bottom:42px;background:#fff;border-radius:14px;padding:20px 16px 16px;border:1.5px solid var(--ink)}
.dlg h2{font-size:19px;margin-bottom:6px}
.dlg p{font-size:15px;color:var(--ink2);margin-bottom:16px}
.dlg .btn{margin-top:8px}
.scrim{position:absolute;inset:0;background:rgba(0,0,0,.45)}

/* ---------- PC ---------- */
.pc{width:1280px;min-height:800px;position:relative}
.pcbar{height:56px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:28px;padding:0 32px}
.pcbar .brand{font-weight:700;font-size:15px;letter-spacing:.2px;margin-right:8px}
.pcbar nav{display:flex;gap:4px}
.pcbar nav a{height:56px;display:flex;align-items:center;gap:6px;padding:0 12px;font-weight:600;color:var(--ink3);position:relative}
.pcbar nav a[aria-current]{color:var(--ink)}
.pcbar nav a[aria-current]::after{content:"";position:absolute;left:12px;right:12px;bottom:-1px;height:2px;background:var(--ink)}
.pcbar nav .n{background:#111;color:#fff;border-radius:9px;font-size:11px;line-height:18px;min-width:18px;padding:0 5px;text-align:center}
.pcsearch{margin-left:auto;width:300px;height:36px;border:1.5px solid var(--line);border-radius:8px;display:flex;align-items:center;gap:8px;padding:0 10px;color:var(--ink3)}
.pcsearch kbd{white-space:nowrap;margin-left:auto;font:12px ui-monospace,Menlo,monospace;border:1px solid var(--line);border-radius:4px;padding:1px 5px;color:var(--ink2)}
.pcfresh{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink2)}
.pcfresh i{width:8px;height:8px;border-radius:50%;background:#111}
.pcgrid{display:grid;grid-template-columns:1fr 400px;gap:56px;padding:28px 40px 48px;max-width:1280px}
.pcgrid .verdict h1{font-size:32px;line-height:38px;letter-spacing:-.4px}
.pcgrid .verdict p{color:var(--ink2);font-size:14px;margin-top:2px}
.pc .item{display:grid;grid-template-columns:1fr auto;column-gap:24px;padding:16px 0}
.pc .item .acts{margin:0;align-self:start;flex-wrap:nowrap}
.pc .item .cause{margin-right:0}
.pc .item.sel{background:var(--bg2);box-shadow:inset 3px 0 0 var(--ink);padding-left:14px;padding-right:14px;margin:0 -14px}
.pc .btn{min-height:36px;padding:0 14px;font-size:14px}
.pc .btn.icon{width:36px;padding:0}
.pc .mach{min-height:56px}
.pc .line{min-height:46px}
.runpc{display:grid;grid-template-columns:1fr 300px;gap:24px;padding:16px 0;border-bottom:1px solid var(--line)}
.panel{position:absolute;top:56px;right:0;min-height:744px;width:480px;background:#fff;border-left:1.5px solid var(--ink);padding:0 28px 40px}
.panel .sh-hd{padding-top:20px}
.panel .btn{min-height:40px}
.pcpage{padding:28px 40px 48px}
.pcpage h1{font-size:28px;letter-spacing:-.3px}
.split{display:grid;grid-template-columns:420px 1fr;gap:48px;margin-top:20px}
.lrow{display:flex;align-items:center;gap:10px;min-height:56px;border-bottom:1px solid var(--line);padding:6px 10px;margin:0 -10px}
.lrow.sel{background:var(--bg2);box-shadow:inset 3px 0 0 var(--ink)}
.lrow .t{flex:1}
.lrow .t small{display:block;font-size:13px;color:var(--ink2)}
table.tb{border-collapse:collapse;width:100%;font-size:14px}
.tb th{text-align:left;font-size:12.5px;color:var(--ink2);font-weight:600;padding:8px 10px 8px 0;border-bottom:1.5px solid var(--ink)}
.tb td{padding:12px 10px 12px 0;border-bottom:1px solid var(--line);vertical-align:middle}
.seg{display:inline-flex;border:1.5px solid var(--ink);border-radius:8px;overflow:hidden}
.seg a{min-height:36px;display:flex;align-items:center;padding:0 14px;font-weight:600;font-size:14px;border-right:1px solid var(--line)}
.seg a:last-child{border-right:0}
.seg a[aria-current]{background:var(--ink);color:#fff}
`;

/* ---------- Fragments de contenu (CONTENU.md) ---------- */
const statusBar = `<div class="status" aria-hidden="true"><span>18:10</span><span class="small">●●●● 5G ▮</span></div>`;

function spark(w, h, full) {
  // tracé illustratif du taux de victoire sur 212 mises à jour (forme non mesurée)
  const pts = [[0,.20],[20,.24],[40,.31],[60,.36],[80,.42],[100,.47],[120,.51],[140,.55],[160,.58],[175,.62],[190,.60],[200,.58],[212,.59]];
  const xmax = 300, ymin = .1, ymax = .7;
  const padL = full ? 40 : 0, padB = full ? 24 : 0, padT = full ? 10 : 2, padR = full ? 8 : 0;
  const X = x => padL + (x / xmax) * (w - padL - padR);
  const Y = y => padT + (1 - (y - ymin) / (ymax - ymin)) * (h - padT - padB);
  const d = pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join(' ');
  let s = `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Taux de victoire au fil des mises à jour, 0,59 à 212 sur 300">`;
  if (full) {
    [.2, .4, .6].forEach(v => { s += `<line x1="${padL}" x2="${w - padR}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e3e3e3"/><text x="${padL - 6}" y="${Y(v) + 4}" font-size="11" text-anchor="end" fill="#666">${String(v).replace('.', ',')}</text>`; });
    [0, 100, 200, 300].forEach(v => { s += `<text x="${X(v)}" y="${h - 6}" font-size="11" text-anchor="${v === 300 ? 'end' : v === 0 ? 'start' : 'middle'}" fill="#666">${v}${v === 300 ? ' mises à jour' : ''}</text>`; });
    s += `<line x1="${X(212)}" x2="${X(300)}" y1="${Y(.59)}" y2="${Y(.59)}" stroke="#999" stroke-dasharray="3 4"/>`;
    s += `<line x1="${X(175)}" x2="${X(175)}" y1="${Y(.62)}" y2="${h - padB}" stroke="#bbb" stroke-dasharray="2 3"/>`;
    s += `<text x="${X(175)}" y="${Y(.62) - 8}" font-size="11" text-anchor="middle" fill="#444">meilleur 0,62</text>`;
    s += `<text x="${X(212) + 6}" y="${Y(.59) + 16}" font-size="12" font-weight="600" fill="#111">0,59</text>`;
  } else {
    s += `<line x1="0" x2="${w}" y1="${h - 1}" y2="${h - 1}" stroke="#e3e3e3"/>`;
    s += `<line x1="${X(212)}" x2="${X(300)}" y1="${Y(.59)}" y2="${Y(.59)}" stroke="#aaa" stroke-dasharray="2 3"/>`;
  }
  s += `<path d="${d}" fill="none" stroke="#111" stroke-width="${full ? 2 : 1.6}" stroke-linejoin="round"/>`;
  s += `<circle cx="${X(212)}" cy="${Y(.59)}" r="${full ? 4 : 3}" fill="#111"/>`;
  return s + '</svg>';
}

const itemEchec = (pc, sel) => `
<article class="item${sel ? ' sel' : ''}">
  <div>
    <a class="hd" href="#e2">${st.echec}<span class="t"><b>Éval it5 carte Monde a échoué</b><span class="meta">cloud-ovh-1 · 3 tentatives sur 3 · il y a 30${N}min</span></span>${pc ? '' : ico.chev}</a>
    <p class="cause mono">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
  </div>
  <div class="acts"><button class="btn pri">Relancer</button><button class="btn">Relancer ailleurs</button><button class="btn icon" aria-label="Autres actions : journal, classer, reporter">${ico.more}</button></div>
</article>`;
const itemHorsLigne = (pc) => `
<article class="item">
  <div>
    <a class="hd" href="#e4">${st.horsligne}<span class="t"><b>PC salon hors ligne</b><span class="meta">Hors ligne · vue il y a 26${N}h · moteur absent</span></span>${pc ? '' : ico.chev}</a>
  </div>
  <div class="acts"><button class="btn">Voir la machine</button><button class="btn ghost">Reporter 24${N}h</button></div>
</article>`;

const enCoursM = `
<section class="sec"><h2>En cours</h2>
  <a class="run" href="#e3">
    <div class="r1">${st.actif}<b>Entraînement PPO it5</b>${ico.chev}</div>
    <div class="r2 num"><span>MSI · 212/300 · 71${N}%</span><span>fin vers 18:47</span></div>
    <div class="bar"><i style="width:71%"></i></div>
    <div class="r3">${spark(112, 30)}<span class="num">Taux de victoire 0,59<br><span class="g3">meilleur 0,62</span></span></div>
  </a>
  <a class="line" href="#taches">${st.file}<span class="t"><b>3 en file</b><small>Éval it5 lot 1, lot 2, lot 3</small></span>${ico.chev}</a>
  <div class="line">${st.essai}<span class="t"><b>Version ea67dc90</b><small>En essai sur 1 machine</small></span><button class="btn">Approuver…</button></div>
</section>`;

const machinesM = (opts = {}) => `
<section class="sec" id="machines"><h2><span>Machines · 4</span></h2>
  <div class="mach"><a class="info" href="#e4">${st.horsligne}<span><b>PC salon</b><span>Hors ligne · vue il y a 26${N}h</span><span class="q">Moteur absent · agent 1.8 trop ancien</span></span></a>${ico.chev}</div>
  <div class="mach"><a class="info" href="#e4">${st.pause}<span><b>Portable Aubin</b><span>En pause depuis 14:02</span><span class="q">Mise à jour 3.3 disponible</span></span></a><button class="btn">Reprendre</button></div>
  <div class="mach"><a class="info" href="#e4">${st.actif}<span><b>MSI</b><span>Occupée · Entraînement PPO it5</span></span></a><button class="btn${opts.pressMSI ? ' pressed' : ''}">Mettre en pause</button></div>
  <div class="mach"><a class="info" href="#e4">${st.libre}<span><b>cloud-ovh-1</b><span>Libre · aucune tâche compatible</span></span></a><button class="btn">Mettre en pause</button></div>
  <a class="add" href="#ajouter">${ico.plus}Ajouter un ordinateur</a>
</section>`;

const recentsM = `
<section class="sec"><h2><span>Terminé récemment</span><a class="lnk" href="#e5">Tous les résultats</a></h2>
  <a class="res" href="#e5">${st.reussie}<span class="t"><b>Professeur contre aléatoire</b><small>Professeur meilleur · 52 contre 17 · p &lt; 0,001</small></span><time>18:08</time></a>
  <a class="res" href="#e5">${st.reussie}<span class="t"><b>Éval professeur</b><small class="num">70${N}% · 45/64 victoires</small></span><time>il y a 2${N}h</time></a>
</section>`;

const tabs = (cur, badge = 2) => `
<nav class="tabs" aria-label="Sections">
  <a ${cur === 'a' ? 'aria-current="page"' : ''} href="#e1">${ico.home}Accueil${badge ? `<span class="badge">${badge}</span>` : ''}</a>
  <a ${cur === 't' ? 'aria-current="page"' : ''} href="#taches">${ico.tasks}Tâches</a>
  <a ${cur === 'r' ? 'aria-current="page"' : ''} href="#e5">${ico.results}Résultats</a>
  <a ${cur === 'p' ? 'aria-current="page"' : ''} href="#e6">${ico.grid}Plus</a>
</nav>`;

const topM = (title, sub, search = true) => `
<header class="top"><div><h1>${title}</h1><p class="fresh">${sub}</p></div>${search ? `<button class="btn icon ghost" aria-label="Rechercher">${ico.search}</button>` : ''}</header>`;

const homeM = () => `${statusBar}
<main>
  ${topM('2 à traiter', '<i></i>En direct · jeu. 17 déc., 18:10')}
  <section aria-label="À traiter">${itemEchec(false)}${itemHorsLigne(false)}</section>
  ${enCoursM}
  ${machinesM()}
  ${recentsM}
</main>${tabs('a')}`;

const homeOkM = () => `${statusBar.replace('18:10','18:14')}
<main>
  ${topM('Tout tourne', '<i></i>En direct · jeu. 17 déc., 18:14')}
  <a class="line" href="#reportes" style="border-top:1px solid var(--line)">${st.horsligne}<span class="t"><b class="g2" style="font-weight:500">1 reporté</b><small>PC salon hors ligne · revient demain à 18:12 s'il l'est toujours</small></span>${ico.chev}</a>
  <section class="sec"><h2>En cours</h2>
    <a class="run" href="#e3">
      <div class="r1">${st.actif}<b>Entraînement PPO it5</b>${ico.chev}</div>
      <div class="r2 num"><span>MSI · 214/300 · 71${N}%</span><span>fin vers 18:47</span></div>
      <div class="bar"><i style="width:71.3%"></i></div>
      <div class="r3">${spark(112, 30)}<span class="num">Taux de victoire 0,59<br><span class="g3">meilleur 0,62</span></span></div>
    </a>
    <a class="line" href="#taches">${st.file}<span class="t"><b>4 en file</b><small>Éval it5 carte Monde, lot 1, lot 2, lot 3</small></span>${ico.chev}</a>
    <div class="line">${st.essai}<span class="t"><b>Version ea67dc90</b><small>En essai sur 1 machine</small></span><button class="btn">Approuver…</button></div>
  </section>
  ${machinesM()}
  ${recentsM}
</main>${tabs('a', 0)}`;

const peekM = `<div class="peek" aria-hidden="true">${topM('2 à traiter', '<i></i>En direct · jeu. 17 déc., 18:10')}</div>`;

const sheetE2 = `
<div class="sheet" role="dialog" aria-label="Éval it5 carte Monde"><div class="grab"></div>
  <div class="sh-hd"><div class="t"><h1>Éval it5 carte Monde</h1><p>${st.echec}Échouée à 17:40 · il y a 30${N}min</p></div><button class="btn icon ghost" aria-label="Fermer">${ico.close}</button></div>
  <div class="blk"><h3>Cause</h3><p class="mono" style="font-size:14px;border-left:3px solid #111;padding:8px 10px;background:var(--bg2)">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
    <dl class="kv" style="margin-top:12px"><dt>Machine</dt><dd>cloud-ovh-1</dd><dt>Tentatives</dt><dd>3 sur 3</dd><dt>Type</dt><dd>Évaluation</dd></dl></div>
  <div class="blk"><h3>Relancer sur</h3>
    <div class="radio on"><span class="o"></span><span><b>MSI</b><small>Occupée · démarre après Entraînement PPO it5, vers 18:47</small></span></div>
    <div class="radio"><span class="o"></span><span><b>Première machine disponible</b><small>Le coordinateur choisit</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>cloud-ovh-1</b><small>Libre · moteur introuvable au dernier essai</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>Portable Aubin</b><small>En pause depuis 14:02</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>PC salon</b><small>Hors ligne depuis 26${N}h</small></span></div>
    <button class="btn pri wide" style="margin-top:12px">Relancer sur MSI</button>
  </div>
  <div class="blk"><h3>Journal · première erreur</h3><p class="mono small">17:40 · cloud-ovh-1<br>Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p><a class="lnk" href="#journal">Ouvrir le journal complet</a></div>
  <div class="blk" style="border:0;display:flex;gap:8px"><button class="btn ghost">Classer</button><button class="btn ghost">Reporter…</button><button class="btn ghost">Copier le lien</button></div>
</div>`;

const meters = `
  <dl>
    <div class="meter"><dt>Processeur</dt><div class="bar"><i style="width:71%"></i></div><dd>71${N}%</dd></div>
    <div class="meter"><dt>Mémoire</dt><div class="bar"><i style="width:70.6%"></i></div><dd>22,6/32${N}Go</dd></div>
    <div class="meter"><dt>GPU</dt><div class="bar"><i style="width:88%"></i></div><dd>88${N}%</dd></div>
    <div class="meter"><dt>VRAM</dt><div class="bar"><i style="width:65.8%"></i></div><dd>7,9/12${N}Go</dd></div>
  </dl>`;

const sheetE3 = (pc) => `
<div class="${pc ? 'panel' : 'sheet'}" role="dialog" aria-label="Entraînement PPO it5">${pc ? '' : '<div class="grab"></div>'}
  <div class="sh-hd"><div class="t"><h1>Entraînement PPO it5</h1><p>${st.actif}En cours · MSI · démarré à 16:40</p></div><button class="btn icon ghost" aria-label="Fermer">${ico.close}</button></div>
  <div class="blk">
    <div style="display:flex;justify-content:space-between;align-items:baseline"><span class="big">71${N}%</span><span class="num g2">212/300 mises à jour</span></div>
    <div class="bar" style="margin:8px 0 8px;height:8px"><i style="width:71%"></i></div>
    <div style="display:flex;justify-content:space-between" class="small"><span><b>Fin estimée vers 18:47</b></span><span class="g2">mis à jour il y a 4${N}s</span></div>
  </div>
  <div class="blk"><h3>Taux de victoire</h3>
    ${spark(pc ? 444 : 358, 170, true)}
    <dl class="kv" style="margin-top:8px"><dt>Taux de victoire</dt><dd>0,59 · meilleur 0,62</dd><dt>Perte</dt><dd>0,33</dd></dl>
  </div>
  <div class="blk" style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn">Suspendre…</button><button class="btn ghost">Journal</button><button class="btn icon ghost" aria-label="Autres actions : métriques détaillées, configuration, priorité, version du code, copier le lien">${ico.more}</button></div>
  <div class="blk"><h3>MSI pendant l'entraînement</h3>${meters}</div>
  <div class="danger-zone"><h3>Zone dangereuse</h3><a href="#annuler">Annuler la tâche…</a></div>
</div>`;

const sheetE4 = `
<div class="sheet" role="dialog" aria-label="MSI"><div class="grab"></div>
  <div class="sh-hd"><div class="t"><h1>MSI</h1><p>${st.actif}Occupée · Entraînement PPO it5 · agent 3.3</p></div><button class="btn icon ghost" aria-label="Favori" aria-pressed="false"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="#111" stroke-width="1.6"><path d="M10 2.5l2.3 4.8 5.2.7-3.8 3.6.9 5.2L10 14.3l-4.6 2.5.9-5.2L2.5 8l5.2-.7z"/></svg></button><button class="btn icon ghost" aria-label="Fermer">${ico.close}</button></div>
  <div class="blk"><button class="btn pri wide">Mettre en pause</button></div>
  <a class="blk" href="#e3" style="display:block">
    <div style="display:flex;justify-content:space-between"><b>Entraînement PPO it5</b>${ico.chev}</div>
    <div class="small g2 num" style="display:flex;justify-content:space-between;margin-top:2px"><span>212/300 · 71${N}%</span><span>fin vers 18:47</span></div>
    <div class="bar" style="margin:8px 0 0"><i style="width:71%"></i></div>
  </a>
  <div class="blk"><h3>Performances</h3>${meters}</div>
  <div class="blk"><h3>Matériel</h3><p class="small">Intel Core i7-13700H, 16 cœurs · 32${N}Go · RTX 4070 12${N}Go</p></div>
  <div class="blk menu" style="padding-top:4px">
    <a href="#">Créer une tâche sur MSI ${ico.chev}</a><a href="#">Journal de la machine ${ico.chev}</a><a href="#">Renommer ${ico.chev}</a><a href="#">Redémarrer le worker… ${ico.chev}</a><a href="#">Console à distance ${ico.chev}</a><a href="#">Recevoir les versions en essai… ${ico.chev}</a><a href="#" style="border:0">Copier le lien ${ico.chev}</a>
  </div>
  <div class="danger-zone"><h3>Zone dangereuse</h3><a href="#">Arrêter le worker…</a><a href="#">Révoquer MSI…</a></div>
</div>`;

const confirmPause = `
<div class="scrim"></div>
<div class="dlg" role="alertdialog" aria-label="Mettre MSI en pause ?">
  <h2>Mettre MSI en pause ?</h2>
  <p>Entraînement PPO it5 (212/300, 71${N}%) s'arrête et retourne en file. MSI ne prendra plus de tâche jusqu'à la reprise.</p>
  <button class="btn pri wide">Mettre MSI en pause</button>
  <button class="btn wide">Garder</button>
</div>`;

const sheetVersion = `
<div class="sheet" role="dialog" aria-label="Version ea67dc90"><div class="grab"></div>
  <div class="sh-hd"><div class="t"><h1 class="mono" style="font-size:21px">ea67dc90</h1><p>${st.essai}En essai sur 1 machine</p></div><button class="btn icon ghost" aria-label="Fermer">${ico.close}</button></div>
  <div class="blk"><dl class="kv"><dt>Empreinte</dt><dd class="mono">ea67dc90</dd><dt>État</dt><dd>En essai</dd><dt>Machines</dt><dd>1 sur 4</dd><dt>Approuvée</dt><dd class="mono">d4865a22 <span class="g3" style="font-family:system-ui">(toutes les machines)</span></dd></dl></div>
  <div class="blk"><button class="btn pri wide">Approuver ea67dc90</button></div>
  <div class="blk menu" style="padding-top:4px"><a href="#">Journal de la version ${ico.chev}</a><a href="#" style="border:0">Toutes les versions ${ico.chev}</a></div>
  <div class="danger-zone"><h3>Zone dangereuse</h3><a href="#">Révoquer ea67dc90…</a></div>
</div>`;

const resultatsM = () => `${statusBar}
<main>
  ${topM('Résultats', 'Dernier à 18:08')}
  <section class="sec" style="margin-top:6px"><h2><span>Duels</span></h2>
    <a class="blk" href="#duel" style="display:block">
      <div style="display:flex;gap:8px;align-items:center">${st.reussie}<b style="font-size:17px;flex:1">Professeur contre aléatoire</b><span class="small g3">18:08</span></div>
      <p style="font-size:22px;font-weight:600;margin:6px 0 2px 22px">Professeur meilleur</p>
      <p class="small g2 num" style="margin-left:22px">60 paires · p &lt; 0,001</p>
      <dl style="margin:10px 0 0 22px">
        <div class="meter" style="grid-template-columns:136px 1fr 32px"><dt>Professeur gagne</dt><div class="bar"><i style="width:86.7%"></i></div><dd>52</dd></div>
        <div class="meter" style="grid-template-columns:136px 1fr 32px"><dt>Aléatoire gagne</dt><div class="bar"><i style="width:28.3%"></i></div><dd>17</dd></div>
      </dl>
      <p class="small g2 num" style="margin:6px 0 0 22px">Professeur seul 38 · aléatoire seul 3</p>
    </a>
    <a class="res" href="#d1">${st.actif}<span class="t"><b>it4 contre it3 · NorthAmerica</b><small class="num">it4 meilleur · 24,4${N}% contre 14,3${N}% sur 1${N}080 parties</small></span>${ico.chev}</a>
    <a class="res" href="#replay">${st.reussie}<span class="t"><b>Replay A/B it4 contre it3</b><small>4 paires · replay image par image</small></span>${ico.chev}</a>
  </section>
  <section class="sec"><h2><span>Évaluations</span></h2>
    <a class="res" href="#eval">${st.reussie}<span class="t"><b>Éval professeur</b><small class="num">70${N}% · 45/64 · Easy 14/16, Medium 12/16, Hard 8/16, Impossible 3/16</small></span><time>il y a 2${N}h</time></a>
    <a class="res" href="#eval">${st.reussie}<span class="t"><b>Éval élève it4</b><small class="num">34${N}% · 22/64</small></span><time>il y a 2${N}h</time></a>
    <a class="res" href="#eval">${st.reussie}<span class="t"><b>Éval aléatoire</b><small class="num">19${N}% · 12/64</small></span><time>il y a 2${N}h</time></a>
    <a class="res" href="#e2">${st.echec}<span class="t"><b>Éval it5 carte Monde</b><small>Échouée · 3 tentatives sur 3</small></span><time>17:40</time></a>
  </section>
  <section class="sec"><h2><span>Ailleurs dans les résultats</span></h2>
    <div class="menu"><a href="#">Parties et replays ${ico.chev}</a><a href="#">Modèles et artefacts <span class="g3 small" style="margin-left:auto;margin-right:10px">8</span>${ico.chev}</a><a href="#">Classement ${ico.chev}</a><a href="#">Courbes ${ico.chev}</a><a href="#" style="border:0">Carnet ${ico.chev}</a></div>
  </section>
</main>${tabs('r')}`;

const plusM = () => `${statusBar}
<main>
  ${topM('Plus', '')}
  <section class="sec" style="margin-top:6px"><h2><span>Code et automatisme</span></h2>
    <div class="menu">
      <a href="#e6b"><span><b>Versions du code</b><small class="g2" style="display:block;font-size:13px">ea67dc90 en essai · d4865a22 approuvée</small></span>${ico.chev}</a>
      <a href="#"><b>Pilotage automatique</b>${ico.chev}</a>
      <a href="#"><span><b>Journaux</b><small class="g2" style="display:block;font-size:13px">Dernier événement à 18:08</small></span>${ico.chev}</a>
    </div></section>
  <section class="sec"><h2><span>Données et accès</span></h2>
    <div class="menu">
      <a href="#"><span><b>Stockage et publication</b><small class="g2" style="display:block;font-size:13px">275${N}Ko sur 5${N}Go</small></span>${ico.chev}</a>
      <a href="#"><b>Accès et jetons</b>${ico.chev}</a>
      <a href="#"><b>Machines révoquées</b>${ico.chev}</a>
      <a href="#"><b>Diagnostics</b>${ico.chev}</a>
    </div></section>
  <section class="sec"><h2><span>Atelier</span></h2>
    <div class="menu">
      <a href="#"><b>Campagnes</b>${ico.chev}</a><a href="#"><span><b>Calcul</b><small class="g2" style="display:block;font-size:13px">Débits et fins estimées</small></span>${ico.chev}</a><a href="#"><b>Suivi du projet</b>${ico.chev}</a><a href="#"><span><b>Studio</b><small class="g2" style="display:block;font-size:13px">Registre, lignage, pipelines</small></span>${ico.chev}</a><a href="#"><span><b>Stratégie</b><small class="g2" style="display:block;font-size:13px">Variantes du professeur</small></span>${ico.chev}</a>
    </div></section>
  <section class="sec"><h2><span>Application</span></h2>
    <div class="menu"><a href="#"><span><b>Préférences</b><small class="g2" style="display:block;font-size:13px">Thème système · notifications · vues enregistrées</small></span>${ico.chev}</a></div>
    <div class="menu" style="margin-top:24px"><a href="#" style="border-top:1px solid var(--line2)"><b>Se déconnecter</b></a></div>
  </section>
</main>${tabs('p')}`;

/* ---------- PC ---------- */
const pcbar = (cur, badge = 2) => `
<header class="pcbar"><span class="brand">OFSI</span>
  <nav aria-label="Sections"><a ${cur === 'a' ? 'aria-current="page"' : ''} href="#e1">Accueil${badge ? `<span class="n">${badge}</span>` : ''}</a><a href="#taches" ${cur === 't' ? 'aria-current="page"' : ''}>Tâches</a><a href="#e5" ${cur === 'r' ? 'aria-current="page"' : ''}>Résultats</a><a href="#e6" ${cur === 'p' ? 'aria-current="page"' : ''}>Plus</a></nav>
  <div class="pcsearch">${ico.search}<span style="white-space:nowrap">Rechercher partout</span><kbd>Ctrl K</kbd></div>
  <span class="pcfresh"><i></i>En direct</span>
</header>`;

const runPC = `
<section class="sec"><h2>En cours</h2>
  <a class="runpc" href="#e3">
    <div>
      <div style="display:flex;gap:8px;align-items:center">${st.actif}<b style="font-size:17px">Entraînement PPO it5</b></div>
      <div class="small g2 num" style="margin:2px 0 0 22px">MSI · 212/300 mises à jour · 71${N}% · fin vers 18:47</div>
      <div class="bar" style="margin-top:10px"><i style="width:71%"></i></div>
      <div class="small g2 num" style="margin:10px 0 0 22px">Taux de victoire 0,59 · meilleur 0,62 · perte 0,33</div>
    </div>
    <div>${spark(300, 64)}</div>
  </a>
  <a class="line" href="#taches">${st.file}<span class="t"><b>3 en file</b> <span class="g2 small">· Éval it5 lot 1, lot 2, lot 3</span></span>${ico.chev}</a>
  <div class="line">${st.essai}<span class="t"><b>Version ea67dc90</b> <span class="g2 small">· En essai sur 1 machine</span></span><button class="btn">Approuver…</button></div>
</section>`;

const machinesPC = (expand) => `
<section class="sec" style="margin-top:0"><h2><span>Machines · 4</span><a class="lnk" href="#ajouter">Ajouter un ordinateur</a></h2>
  <div class="mach"><a class="info" href="#e4">${st.horsligne}<span><b>PC salon</b><span>Hors ligne · vue il y a 26${N}h</span><span class="q">Moteur absent · agent 1.8 trop ancien</span></span></a>${ico.chev}</div>
  <div class="mach"><a class="info" href="#e4">${st.pause}<span><b>Portable Aubin</b><span>En pause depuis 14:02</span><span class="q">Mise à jour 3.3 disponible</span></span></a><button class="btn">Reprendre</button></div>
  ${expand ? `
  <div style="border-bottom:1.5px solid var(--ink);background:var(--bg2);margin:0 -14px;padding:0 14px 16px;box-shadow:inset 3px 0 0 var(--ink)">
    <div class="mach" style="border-bottom:1px solid var(--line)"><a class="info" href="#e4">${st.actif}<span><b>MSI</b><span>Occupée · Entraînement PPO it5</span></span></a><button class="btn pri">Mettre en pause</button></div>
    <a href="#e3" style="display:block;padding:10px 0" class="small"><span style="display:flex;justify-content:space-between"><b>Entraînement PPO it5</b><span class="g2 num">212/300 · fin vers 18:47</span></span><span class="bar" style="display:block;margin:6px 0 0"><i style="width:71%"></i></span></a>
    ${meters}
    <p class="small g2" style="margin-top:10px">Intel Core i7-13700H, 16 cœurs · 32${N}Go · RTX 4070 12${N}Go · agent 3.3</p>
    <div style="display:flex;gap:8px;margin-top:12px"><button class="btn ghost">Journal</button><button class="btn ghost">Créer une tâche</button><button class="btn ghost">Autres actions</button><button class="btn icon ghost" aria-label="Replier">${ico.close}</button></div>
  </div>` : `
  <div class="mach"><a class="info" href="#e4">${st.actif}<span><b>MSI</b><span>Occupée · Entraînement PPO it5</span></span></a><button class="btn">Mettre en pause</button></div>`}
  <div class="mach"><a class="info" href="#e4">${st.libre}<span><b>cloud-ovh-1</b><span>Libre · aucune tâche compatible</span></span></a><button class="btn">Mettre en pause</button></div>
</section>`;

const recentsPC = `
<section class="sec"><h2><span>Terminé récemment</span><a class="lnk" href="#e5">Tous les résultats</a></h2>
  <a class="res" href="#e5">${st.reussie}<span class="t"><b>Professeur contre aléatoire</b><small>Professeur meilleur · 52 contre 17 · p &lt; 0,001</small></span><time>18:08</time></a>
  <a class="res" href="#e5">${st.reussie}<span class="t"><b>Éval professeur</b><small class="num">70${N}% · 45/64 victoires</small></span><time>16:10</time></a>
  <a class="res" href="#e5">${st.reussie}<span class="t"><b>Éval élève it4</b><small class="num">34${N}% · 22/64 victoires</small></span><time>16:10</time></a>
</section>`;

const homePC = ({ sel, panel, expand } = {}) => `${pcbar('a')}
<div class="pcgrid">
  <div>
    <div class="verdict"><h1>2 à traiter</h1><p>Jeudi 17 déc., 18:10 · 4 machines, 1 occupée</p></div>
    <section aria-label="À traiter" style="margin-top:12px;border-top:1.5px solid var(--ink)">${itemEchec(true, sel)}${itemHorsLigne(true)}</section>
    ${runPC}
  </div>
  <div>${machinesPC(expand)}${recentsPC}</div>
</div>${panel || ''}`;

const panelE2 = `
<aside class="panel" role="dialog" aria-label="Éval it5 carte Monde">
  <div class="sh-hd"><div class="t"><h1>Éval it5 carte Monde</h1><p>${st.echec}Échouée à 17:40 · il y a 30${N}min</p></div><button class="btn icon ghost" aria-label="Fermer">${ico.close}</button></div>
  <div class="blk"><h3>Cause</h3><p class="mono" style="font-size:14px;border-left:3px solid #111;padding:8px 10px;background:var(--bg2)">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p>
    <dl class="kv" style="margin-top:12px"><dt>Machine</dt><dd>cloud-ovh-1</dd><dt>Tentatives</dt><dd>3 sur 3</dd><dt>Type</dt><dd>Évaluation</dd></dl></div>
  <div class="blk"><h3>Relancer sur</h3>
    <div class="radio on"><span class="o"></span><span><b>MSI</b><small>Occupée · démarre après Entraînement PPO it5, vers 18:47</small></span></div>
    <div class="radio"><span class="o"></span><span><b>Première machine disponible</b><small>Le coordinateur choisit</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>cloud-ovh-1</b><small>Libre · moteur introuvable au dernier essai</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>Portable Aubin</b><small>En pause depuis 14:02</small></span></div>
    <div class="radio off"><span class="o"></span><span><b>PC salon</b><small>Hors ligne depuis 26${N}h</small></span></div>
    <div style="display:flex;gap:8px;margin-top:12px"><button class="btn pri">Relancer sur MSI</button><button class="btn ghost">Classer</button><button class="btn ghost">Reporter…</button></div>
  </div>
  <div class="blk" style="border:0"><h3>Journal · première erreur</h3><p class="mono small">17:40 · cloud-ovh-1 · Moteur introuvable : node a quitté avec le code 1 (tsconfig)</p><a class="lnk" href="#journal">Ouvrir le journal complet</a></div>
</aside>`;

const resultatsPC = () => `${pcbar('r', 2)}
<div class="pcpage">
  <div style="display:flex;align-items:center;gap:24px"><h1>Résultats</h1><div class="seg" role="tablist"><a aria-current="true" href="#">Duels et évaluations</a><a href="#">Parties</a><a href="#">Modèles</a><a href="#">Classement</a><a href="#">Courbes</a><a href="#">Carnet</a></div></div>
  <div class="split">
    <div>
      <section class="sec" style="margin-top:0"><h2><span>Duels</span></h2>
        <a class="lrow sel" href="#">${st.reussie}<span class="t"><b>Professeur contre aléatoire</b><small>Professeur meilleur · 52 contre 17</small></span><span class="small g3">18:08</span></a>
        <a class="lrow" href="#">${st.actif}<span class="t"><b>it4 contre it3 · NorthAmerica</b><small class="num">it4 meilleur · 24,4${N}% contre 14,3${N}%</small></span><span class="small g3">en cours</span></a>
        <a class="lrow" href="#">${st.reussie}<span class="t"><b>Replay A/B it4 contre it3</b><small>4 paires · replay disponible</small></span></a>
      </section>
      <section class="sec"><h2><span>Évaluations</span></h2>
        <a class="lrow" href="#">${st.reussie}<span class="t"><b>Éval professeur</b><small class="num">70${N}% · 45/64</small></span><span class="small g3">16:10</span></a>
        <a class="lrow" href="#">${st.reussie}<span class="t"><b>Éval élève it4</b><small class="num">34${N}% · 22/64</small></span><span class="small g3">16:10</span></a>
        <a class="lrow" href="#">${st.reussie}<span class="t"><b>Éval aléatoire</b><small class="num">19${N}% · 12/64</small></span><span class="small g3">16:10</span></a>
        <a class="lrow" href="#">${st.echec}<span class="t"><b>Éval it5 carte Monde</b><small>Échouée · 3 tentatives sur 3</small></span><span class="small g3">17:40</span></a>
      </section>
    </div>
    <div>
      <div class="sh-hd" style="padding-top:0"><div class="t"><h1>Professeur contre aléatoire</h1><p>${st.reussie}Réussie à 18:08 · comparaison appariée · MSI</p></div><button class="btn ghost">Exporter</button><button class="btn ghost">Ajouter une note</button></div>
      <div class="blk"><p style="font-size:30px;font-weight:600;letter-spacing:-.3px">Professeur meilleur</p><p class="g2 num">60 paires · p &lt; 0,001</p></div>
      <div class="blk"><h3>Paires gagnées</h3>
        <dl style="max-width:560px">
          <div class="meter" style="grid-template-columns:150px 1fr 50px;min-height:34px"><dt>Professeur (A)</dt><div class="bar" style="height:10px"><i style="width:86.7%"></i></div><dd>52</dd></div>
          <div class="meter" style="grid-template-columns:150px 1fr 50px;min-height:34px"><dt>Aléatoire (B)</dt><div class="bar" style="height:10px"><i style="width:28.3%"></i></div><dd>17</dd></div>
        </dl>
      </div>
      <div class="blk"><h3>Victoires d'un seul côté</h3>
        <table class="tb" style="max-width:560px"><thead><tr><th>Cas</th><th style="text-align:right">Paires</th></tr></thead>
        <tbody><tr><td>Seul le professeur gagne</td><td class="num" style="text-align:right">38</td></tr><tr><td>Seul l'aléatoire gagne</td><td class="num" style="text-align:right">3</td></tr></tbody></table>
      </div>
      <div class="blk" style="border:0;display:flex;gap:8px"><button class="btn">Voir les parties</button><button class="btn ghost">Relancer une copie</button></div>
    </div>
  </div>
</div>`;

const plusPC = () => `${pcbar('p', 2)}
<div class="pcpage">
  <div class="split" style="grid-template-columns:280px 1fr;margin-top:0">
    <nav aria-label="Plus">
      <h1 style="margin-bottom:14px">Plus</h1>
      <section class="sec" style="margin-top:0"><h2><span>Code et automatisme</span></h2>
        <a class="lrow sel" href="#"><span class="t"><b>Versions du code</b><small>1 à approuver</small></span></a>
        <a class="lrow" href="#"><span class="t"><b>Pilotage automatique</b></span></a>
        <a class="lrow" href="#"><span class="t"><b>Journaux</b><small>Dernier événement à 18:08</small></span></a></section>
      <section class="sec"><h2><span>Données et accès</span></h2>
        <a class="lrow" href="#"><span class="t"><b>Stockage et publication</b><small>275${N}Ko sur 5${N}Go</small></span></a>
        <a class="lrow" href="#"><span class="t"><b>Accès et jetons</b></span></a>
        <a class="lrow" href="#"><span class="t"><b>Machines révoquées</b></span></a>
        <a class="lrow" href="#"><span class="t"><b>Diagnostics</b></span></a></section>
      <section class="sec"><h2><span>Atelier</span></h2>
        <a class="lrow" href="#"><span class="t">Campagnes</span></a><a class="lrow" href="#"><span class="t">Calcul</span></a><a class="lrow" href="#"><span class="t">Suivi du projet</span></a><a class="lrow" href="#"><span class="t">Studio</span></a><a class="lrow" href="#"><span class="t">Stratégie</span></a></section>
      <section class="sec"><h2><span>Application</span></h2>
        <a class="lrow" href="#"><span class="t">Préférences</span></a><a class="lrow" href="#"><span class="t">Se déconnecter</span></a></section>
    </nav>
    <div style="position:relative">
      <h1 style="font-size:24px;margin-bottom:16px">Versions du code</h1>
      <table class="tb"><thead><tr><th style="width:150px">Version</th><th>État</th><th>Machines</th><th style="text-align:right">Action</th></tr></thead>
      <tbody>
        <tr><td class="mono"><b>ea67dc90</b></td><td>${st.essai} En essai</td><td>1 sur 4</td><td style="text-align:right"><button class="btn pri">Approuver ea67dc90</button></td></tr>
        <tr><td class="mono">d4865a22</td><td>${st.reussie} Approuvée</td><td>toutes</td><td style="text-align:right"><button class="btn ghost">Autres actions</button></td></tr>
      </tbody></table>
      <div class="blk" style="margin-top:28px;border:1.5px solid var(--ink);border-radius:10px;padding:20px;max-width:520px">
        <h2 style="font-size:19px;margin-bottom:6px">Approuver ea67dc90 ?</h2>
        <p class="g2" style="margin-bottom:16px">Toutes les machines exécuteront ea67dc90 à leur prochaine tâche, à la place de d4865a22.</p>
        <div style="display:flex;gap:8px"><button class="btn pri">Approuver ea67dc90</button><button class="btn">Garder d4865a22</button></div>
      </div>
      <p class="small g3" style="margin-top:8px">Confirmation affichée après un clic sur « Approuver ea67dc90 ».</p>
    </div>
  </div>
</div>`;

/* ---------- Assemblage ---------- */
function page(title, body, cls) {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>${title} · concept A</title><style>${CSS}</style></head><body><div class="${cls}">${body}</div></body></html>`;
}
const sheetPage = (sheet, extra = '') => `${statusBar}${peekM}${sheet}${extra}`;

const files = {
  'm-E1.html': page('Accueil iPhone', homeM(), 'ph'),
  'm-E2.html': page('Échec à relancer iPhone', sheetPage(sheetE2), 'ph dimbg'),
  'm-E3.html': page('Entraînement en cours iPhone', sheetPage(sheetE3(false)), 'ph dimbg'),
  'm-E4.html': page('Fiche MSI iPhone', sheetPage(sheetE4), 'ph dimbg'),
  'm-E4b.html': page('Pause de MSI, confirmation iPhone', homeM().replace('<main>', '<main>'), 'ph" style="position:relative'),
  'm-E5.html': page('Résultats iPhone', resultatsM(), 'ph'),
  'm-E6.html': page('Plus iPhone', plusM(), 'ph'),
  'm-E6b.html': page('Version ea67dc90 iPhone', sheetPage(sheetVersion), 'ph dimbg'),
  'm-E7.html': page('Accueil, tout tourne iPhone', homeOkM(), 'ph'),
  'd-E1.html': page('Accueil PC', homePC(), 'pc'),
  'd-E2.html': page('Échec à relancer PC', homePC({ sel: true, panel: panelE2 }), 'pc'),
  'd-E3.html': page('Entraînement en cours PC', homePC({ panel: sheetE3(true) }), 'pc'),
  'd-E4.html': page('Machines PC', homePC({ expand: true }), 'pc'),
  'd-E5.html': page('Résultats PC', resultatsPC(), 'pc'),
  'd-E6.html': page('Plus et versions PC', plusPC(), 'pc'),
};
// m-E4b : accueil au niveau des machines, dialogue de confirmation par-dessus (capture viewport)
files['m-E4b.html'] = page('Pause de MSI, confirmation iPhone', `${statusBar}<main style="padding:0 16px">${machinesM({ pressMSI: true })}${recentsM}</main>${tabs('a')}${confirmPause}`, 'ph" style="position:relative;height:844px;overflow:hidden');

for (const [f, html] of Object.entries(files)) fs.writeFileSync(path.join(OUT, f), html);
console.log('écrits :', Object.keys(files).join(', '));
