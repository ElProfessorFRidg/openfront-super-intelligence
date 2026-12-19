// Génère les maquettes fil de fer du concept C (« Fil unique »).
// Usage : node build.js   → écrit E1.html … E7.html, E6b.html dans ce dossier.
const fs = require('fs');
const path = require('path');

/* ---------- CSS (niveaux de gris uniquement) ---------- */
const CSS = `
:root{--ink:#111;--mut:#595959;--line:#cfcfcf;--ctl:#767676;--band:#f1f1f1;--bg:#fff;--sys:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
body{font:15px/1.35 var(--sys);color:var(--ink);background:var(--bg);min-height:100dvh;font-variant-numeric:tabular-nums}
button{font:inherit;color:inherit;cursor:pointer}
a{color:inherit}
.app{display:flex;min-height:100dvh}
.rail{display:none}
.main{flex:1;min-width:0;display:flex;flex-direction:column;min-height:100dvh}
.top{position:sticky;top:0;z-index:2;background:var(--bg);display:flex;align-items:center;gap:8px;padding:calc(env(safe-area-inset-top) + 8px) calc(16px + env(safe-area-inset-right)) 8px calc(16px + env(safe-area-inset-left));border-bottom:1px solid var(--line)}
.search{flex:1;min-width:0;min-height:44px;display:flex;align-items:center;gap:8px;padding:0 12px;border:1px solid var(--ctl);border-radius:8px;background:#fff;text-align:left;color:var(--mut);font-size:16px}
.search svg{flex:none}
.search:active{background:var(--band)}
.search.on{border-color:var(--ink);border-width:2px;color:var(--ink)}
.search kbd{display:none;margin-left:auto;font:12px var(--sys);border:1px solid var(--ctl);border-radius:4px;padding:1px 6px;color:var(--mut)}
.fresh{min-height:44px;display:inline-flex;align-items:center;gap:6px;padding:0 4px;border:0;background:none;font-size:14px;font-weight:600;white-space:nowrap}
.fresh:active{background:var(--band)}
.thread{flex:1;padding-bottom:8px}
.verdict{padding:16px 16px 4px}
.verdict h1{font-size:30px;line-height:1.1;font-weight:700;letter-spacing:-.01em;display:flex;align-items:center;gap:10px}
.verdict h1 .g{width:22px;height:22px}
.verdict p{margin-top:6px;color:var(--mut);font-size:14px}
.bar{display:flex;gap:8px;align-items:center;justify-content:space-between;padding:8px 16px 12px}
.btn{min-height:44px;padding:0 14px;border:1px solid var(--ink);border-radius:8px;background:#fff;color:var(--ink);font-weight:600;font-size:15px;display:inline-flex;align-items:center;justify-content:center;gap:6px;white-space:nowrap}
.btn:active{background:#d9d9d9}
.btn.pri{background:var(--ink);color:#fff}
.btn.pri:active{background:#4a4a4a}
.btn[disabled]{border-color:var(--line);color:#8c8c8c;background:#fff}
.btn.ghost{border-color:var(--ctl)}
.btn.inv{background:#fff;color:var(--ink);border-color:#fff}
.btn.inv.o{background:var(--ink);color:#fff;border-color:#fff}
.btn svg{flex:none}
.sec{display:flex;align-items:baseline;gap:8px;margin-top:20px;padding:10px 16px 8px;border-top:2px solid var(--ink);font-size:13px;font-weight:700}
.sec .n{color:var(--mut);font-weight:600}
.sec .r{margin-left:auto;font-weight:600;color:var(--ink);text-decoration:underline;text-underline-offset:3px;min-height:32px;display:inline-flex;align-items:center}
.row{border-bottom:1px solid var(--line)}
.row>summary,a.row{list-style:none;display:grid;grid-template-columns:minmax(0,1fr) auto 24px;column-gap:8px;align-items:center;padding:10px 16px;min-height:60px;cursor:pointer;text-decoration:none;color:inherit}
.row>summary::-webkit-details-marker{display:none}
.row>summary:active,a.row:active{background:var(--band)}
.t{grid-area:1/1;font-weight:600;font-size:16px;line-height:1.25}
.meta{grid-area:2/1;display:flex;flex-wrap:wrap;gap:0 12px;color:var(--mut);font-size:14px;margin-top:2px}
.meta .st{color:var(--ink);font-weight:600;display:inline-flex;align-items:center}
.x{grid-area:1/2;justify-self:end;font-weight:600;font-size:15px;text-align:right}
.x.btnx{grid-area:1/2/3/3}
.x .btn{min-width:76px}
.chev{grid-area:1/3/3/4;width:9px;height:9px;border-right:2px solid var(--ink);border-bottom:2px solid var(--ink);transform:rotate(45deg);justify-self:center;margin-top:-3px}
details[open]>summary .chev{transform:rotate(-135deg);margin-top:3px}
a.row .chev{transform:rotate(-45deg);margin-top:0}
details.row[open]{background:var(--band);border-top:1px solid var(--ink);border-bottom:1px solid var(--ink)}
.body{padding:4px 16px 18px}
.body>*+*{margin-top:14px}
.c{display:grid;gap:14px;align-content:start;min-width:0}
.x.pcx{display:none}
.btn.ic{min-width:44px;padding:0}
.kv dd a{display:block;padding:10px 0}
.sec .r{min-height:44px;margin:-12px -8px -12px auto;padding:0 8px}
.g{width:12px;height:12px;margin-right:6px;flex:none;fill:var(--ink);stroke:var(--ink)}
.lbl{font-size:13px;color:var(--mut);margin-bottom:4px}
.cause{border-left:3px solid var(--ink);padding:2px 0 2px 12px}
.cause code{display:block;font:14px/1.4 ui-monospace,Menlo,Consolas,monospace;overflow-wrap:anywhere;color:var(--ink)}
.kv{display:grid;grid-template-columns:104px minmax(0,1fr);gap:6px 12px;font-size:15px}
.kv dt{color:var(--mut)}
.kv dd{min-width:0}
.kv a{text-underline-offset:3px}
.acts{display:flex;flex-wrap:wrap;gap:8px}
.acts .grow{flex:1}
.acts .btn.fill{flex:1 1 140px}
.pick{display:grid;gap:0;border-top:1px solid var(--ctl)}
.pick label{display:grid;grid-template-columns:24px minmax(0,1fr);gap:0 10px;align-items:start;padding:10px 0;min-height:56px;border-bottom:1px solid var(--line)}
.pick .rb{width:20px;height:20px;border:2px solid var(--ink);border-radius:50%;margin-top:1px;position:relative}
.pick .on .rb::after{content:"";position:absolute;inset:3px;border-radius:50%;background:var(--ink)}
.pick .off{color:#6b6b6b}
.pick .off .rb{border-style:dashed;border-color:#8a8a8a}
.pick b{display:block;font-size:16px}
.pick span.s{display:block;font-size:14px;color:var(--mut)}
.pick .off b{font-weight:600;color:#595959}
.confirm{background:var(--ink);color:#fff;padding:14px 14px 14px;border-radius:8px}
.confirm b{display:block;font-size:16px}
.confirm p{margin:4px 0 12px;font-size:15px}
.confirm .acts .btn{flex:1 1 140px}
.prog{height:10px;border:1px solid var(--ink);background:#fff;border-radius:2px}
.prog i{display:block;height:100%;background:var(--ink)}
.big{display:flex;align-items:baseline;gap:10px;margin-bottom:6px}
.big b{font-size:26px;line-height:1.1;font-weight:700}
.big span{color:var(--mut);font-size:14px}
.gauge{display:grid;grid-template-columns:88px minmax(0,1fr) 92px;gap:10px;align-items:center;min-height:28px;font-size:14px}
.gauge .tr{height:8px;background:#d6d6d6;border-radius:1px}
.gauge .tr i{display:block;height:100%;background:#3d3d3d}
.gauge .v{text-align:right;font-weight:600}
.cv{display:block;width:100%;height:auto}
.cv.d{display:none}
.rb2{display:grid;grid-template-columns:96px minmax(0,1fr) 64px;gap:10px;align-items:center;min-height:30px;font-size:14px}
.rb2 .tr{height:12px;background:#d6d6d6}
.rb2 .tr i{display:block;height:100%;background:#2e2e2e}
.rb2 .tr i.l{background:#fff;border:2px solid #2e2e2e}
.rb2 .v{text-align:right;font-weight:600}
.verd{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.verd b{font-size:26px;line-height:1.1;font-weight:700}
.verd span{font-size:14px;color:var(--mut)}
.danger{border-top:1px solid var(--ctl);padding-top:12px}
.danger .lbl{margin-bottom:8px}
.empty{padding:14px 16px;color:var(--mut);border-bottom:1px solid var(--line);min-height:52px;display:flex;align-items:center}
.seg{display:flex;margin:8px 16px 4px;border:1px solid var(--ink);border-radius:8px;overflow:hidden}
.seg button{flex:1;min-height:44px;border:0;border-right:1px solid var(--ink);background:#fff;font-size:13px;font-weight:600;padding:0 4px}
.seg button:last-child{border-right:0}
.seg button.on{background:var(--ink);color:#fff}
.seg button:active{background:#d9d9d9}
.seg button.on:active{background:#4a4a4a}
.title2{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 8px;padding:16px 16px 12px}
.title2>div{flex:1 1 100%}
.title2 h1{font-size:26px;line-height:1.1;font-weight:700}
.title2 p{font-size:14px;color:var(--mut);margin-top:4px}
.dock{position:sticky;bottom:0;z-index:3;background:#fff;border-top:1px solid var(--ink);display:grid;grid-template-columns:repeat(4,1fr);padding:0 env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}
.dock a{min-height:58px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;text-decoration:none;font-size:12px;font-weight:600;color:var(--mut);position:relative;border-top:3px solid transparent;margin-top:-1px}
.dock a.on{color:var(--ink);border-top-color:var(--ink)}
.dock a:active{background:var(--band)}
.dock svg{fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.dock .bd{position:absolute;top:4px;left:calc(50% + 6px);min-width:20px;height:20px;padding:0 5px;border-radius:10px;background:var(--ink);color:#fff;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center}
.foot{padding:20px 16px 8px;color:var(--mut);font-size:14px}
.foot .btn{margin-top:10px;width:100%}
.res{display:grid;gap:0}
.cmdlist .row{min-height:56px}
.k{font-size:13px;color:var(--mut)}
/* ---------- PC ---------- */
@media (min-width:900px){
 body{font-size:14px}
 .rail{display:flex;flex-direction:column;width:224px;flex:none;border-right:1px solid var(--ink);padding:16px 12px;align-self:stretch;min-height:100vh;gap:2px}
 .brand{font-weight:700;font-size:15px;padding:4px 10px 14px}
 .rail a{display:flex;align-items:center;justify-content:space-between;min-height:36px;padding:0 10px;border-radius:6px;text-decoration:none;font-weight:600;font-size:14px}
 .rail a svg{margin-right:10px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;flex:none}
 .rail a .l{display:flex;align-items:center}
 .rail a:hover{background:var(--band)}
 .rail a.on{background:var(--ink);color:#fff}
 .rail a .c{font-weight:600;font-size:13px}
 .rail .grp{margin-top:16px;padding:0 10px 4px;font-size:12px;font-weight:700;color:var(--mut)}
 .rail a.sub{font-weight:500;color:#333;min-height:32px;padding-left:34px;font-size:13.5px}
 .rail .who{margin-top:auto;border-top:1px solid var(--line);padding:12px 10px 0;font-size:13px;color:var(--mut)}
 .rail .who a{padding:0;margin-top:6px;min-height:32px;font-weight:600;color:var(--ink);text-decoration:underline;text-underline-offset:3px}
 .dock{display:none}
 .top{padding:12px 24px;gap:16px}
 .search{flex:0 1 520px;min-height:38px;font-size:14px}
 .search kbd{display:inline}
 .fresh{margin-left:auto;min-height:38px}
 .verdict,.title2{padding-left:24px;padding-right:24px}
 .verdict h1{font-size:28px}
 .bar{padding:8px 24px 14px;justify-content:flex-start}
 .btn{min-height:34px;font-size:14px;padding:0 12px}
 .sec{padding-left:24px;padding-right:24px;margin-top:22px}
 .seg{margin:10px 24px 6px;max-width:560px}
 .seg button{min-height:34px;font-size:14px}
 .row>summary,a.row{grid-template-columns:150px minmax(0,1fr) 210px 190px 130px 24px;column-gap:12px;padding:0 24px;min-height:46px}
 .meta{display:contents}
 .meta .st{grid-area:1/1;font-size:14px}
 .meta .mc,.meta .wh{font-size:14px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
 .meta .mc{grid-area:1/3}
 .meta .wh{grid-area:1/4}
 .linkrow .meta .mc{grid-column:3/5}
 .t{grid-area:1/2;font-size:15px}
 .x,.x.btnx{grid-area:1/5;font-size:14px}
 .x .btn{min-width:0;min-height:32px;padding:0 12px}
 .chev{grid-area:1/6}
 a.row .chev{grid-area:1/6}
 .body{padding:6px 24px 20px 186px;display:grid;grid-template-columns:minmax(0,1fr);column-gap:32px}
 .body.two{grid-template-columns:minmax(0,1fr) 340px}
 .body.two.wide{grid-template-columns:minmax(0,1fr) minmax(0,1.25fr)}
 .body>*+*{margin-top:0}
 .x.pcx{display:flex;justify-content:flex-end}
 .acts .btn.fill{flex:0 1 auto}
 .kv dd a{padding:0}
 .title2>div{flex:1 1 auto}
 .empty{padding:0 24px}
 .sec .r{min-height:0;margin:0 0 0 auto;padding:0}
 .btn.ic{min-width:34px}
 .kv{grid-template-columns:120px minmax(0,1fr)}
 .confirm{max-width:560px}
 .cv.m{display:none}.cv.d{display:block}
 .pick{max-width:560px}
 .pick label{min-height:46px;padding:8px 0}
 .foot{display:none}
 .linkrow .t{font-size:15px}
}
`;

/* ---------- Symboles ---------- */
const SPRITE = `<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="g-fail" viewBox="0 0 12 12"><path d="M6 1 11.5 11h-11z"/></symbol>
<symbol id="g-run" viewBox="0 0 12 12"><circle cx="6" cy="6" r="5.2"/></symbol>
<symbol id="g-queue" viewBox="0 0 12 12"><circle cx="6" cy="6" r="4.4" fill="none" stroke-width="1.8" stroke-dasharray="2.6 2.2"/></symbol>
<symbol id="g-free" viewBox="0 0 12 12"><circle cx="6" cy="6" r="4.4" fill="none" stroke-width="1.8"/></symbol>
<symbol id="g-pause" viewBox="0 0 12 12"><rect x="2" y="1.5" width="3" height="9"/><rect x="7" y="1.5" width="3" height="9"/></symbol>
<symbol id="g-off" viewBox="0 0 12 12"><path d="M6 .8 11.2 6 6 11.2.8 6z" fill="none" stroke-width="1.7"/></symbol>
<symbol id="g-ok" viewBox="0 0 12 12"><rect x="1.5" y="1.5" width="9" height="9"/></symbol>
<symbol id="g-check" viewBox="0 0 12 12"><path d="M1.5 6.5 5 10l5.5-8" fill="none" stroke-width="2"/></symbol>
</svg>`;
const g = (n) => `<svg class="g" aria-hidden="true"><use href="#g-${n}"/></svg>`;
const ICON = {
  fil: '<svg width="24" height="24" viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
  mach: '<svg width="24" height="24" viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4"/></svg>',
  res: '<svg width="24" height="24" viewBox="0 0 24 24"><path d="M5 20V11M12 20V4M19 20v-6"/></svg>',
  plus: '<svg width="24" height="24" viewBox="0 0 24 24"><circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/></svg>',
  search: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
  more: '<svg width="18" height="18" viewBox="0 0 24 24"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>',
  star: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#111" stroke-width="2" stroke-linejoin="round"><path d="M12 3.5l2.6 5.5 6 .8-4.4 4.2 1.1 6-5.3-2.9-5.3 2.9 1.1-6L3.4 9.8l6-.8z"/></svg>',
  caret: '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="#111" stroke-width="2"><path d="M2 4l4 4 4-4"/></svg>',
  plusb: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
};

/* ---------- Shell ---------- */
function shell({ title, active, body, counts = { fil: 2, mach: 4 }, search = null, rail = 'plus-closed', railActive = null }) {
  const sr = search
    ? `<div class="search on" role="search">${ICON.search}<span>${search}</span><kbd>Échap</kbd></div>`
    : `<button class="search" type="button">${ICON.search}<span>Rechercher ou agir</span><kbd>Ctrl K</kbd></button>`;
  const ra = railActive || active;
  const ritem = (k, ic, l, c) =>
    `<a href="#" class="${ra === k ? 'on' : ''}"><span class="l">${ic}${l}</span>${c ? `<span class="c">${c}</span>` : ''}</a>`;
  const sub = (l, on) => `<a class="sub${on ? ' on' : ''}" href="#">${l}</a>`;
  const nav = (k, ic, l, bd) =>
    `<a href="#" class="${active === k ? 'on' : ''}" ${active === k ? 'aria-current="page"' : ''}>${bd ? `<span class="bd">${bd}</span>` : ''}${ic}<span>${l}</span></a>`;
  return `<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${title} · Coordinateur OpenFront SI, concept C</title>
<style>${CSS}</style></head><body>
${SPRITE}
<div class="app">
<aside class="rail" aria-label="Navigation">
 <div class="brand">OpenFront SI</div>
 ${ritem('fil', ICON.fil, 'Fil', counts.fil ? counts.fil + ' à traiter' : '')}
 ${ritem('mach', ICON.mach, 'Machines', counts.mach)}
 ${ritem('res', ICON.res, 'Résultats', '')}
 ${ritem('plus', ICON.plus, 'Plus', '')}
 <div class="grp">Dans Plus</div>
 ${sub('Versions du code')}${sub('Pilotage automatique')}${sub('Journaux')}${sub('Stockage et publication')}${sub('Accès et jetons')}${sub('Diagnostics')}${sub('Atelier')}${sub('Préférences')}
 <div class="who">Aubin · Administrateur<br><a href="#">Se déconnecter</a></div>
</aside>
<div class="main">
 <header class="top">${sr}<button class="fresh" type="button">${g('run')}En direct · 18:10</button></header>
 <main class="thread">${body}</main>
 <nav class="dock" aria-label="Sections">
  ${nav('fil', ICON.fil, 'Fil', counts.fil)}${nav('mach', ICON.mach, 'Machines')}${nav('res', ICON.res, 'Résultats')}${nav('plus', ICON.plus, 'Plus')}
 </nav>
</div></div></body></html>`;
}

/* ---------- Composants ---------- */
const row = (o) => `<details class="row${o.cls ? ' ' + o.cls : ''}"${o.open ? ' open' : ''}><summary>
<span class="t">${o.t}</span>
<span class="meta"><span class="st">${g(o.g)}${o.st}</span>${o.mc ? `<span class="mc">${o.mc}</span>` : ''}${o.wh ? `<span class="wh">${o.wh}</span>` : ''}</span>
${o.x ? `<span class="x${o.xb ? ' btnx' : ''}${o.pcx ? ' pcx' : ''}">${o.x}</span>` : ''}<i class="chev"></i></summary>
${o.body ? `<div class="body${o.two ? ' two' + (o.two === 'wide' ? ' wide' : '') : ''}">${o.body}</div>` : ''}</details>`;
const link = (t, meta, x) => `<a class="row linkrow" href="#"><span class="t">${t}</span>${meta ? `<span class="meta"><span class="mc">${meta}</span></span>` : ''}${x ? `<span class="x">${x}</span>` : ''}<i class="chev"></i></a>`;
const sec = (l, n, r) => `<h2 class="sec"><span>${l}</span>${n !== undefined && n !== '' ? `<span class="n">${n}</span>` : ''}${r ? `<a class="r" href="#">${r}</a>` : ''}</h2>`;
const kv = (a) => `<dl class="kv">${a.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`;
const gauge = (l, p, v) => `<div class="gauge"><span>${l}</span><span class="tr"><i style="width:${p}%"></i></span><span class="v">${v}</span></div>`;
const bar2 = (l, p, v, light) => `<div class="rb2"><span>${l}</span><span class="tr"><i class="${light ? 'l' : ''}" style="width:${p}%"></i></span><span class="v">${v}</span></div>`;

const CAUSE = `<div class="cause"><div class="lbl">Raison de l'échec</div><code>Moteur introuvable : node a quitté avec le code 1 (tsconfig)</code></div>`;
const btn = (t, c = '', extra = '') => `<button class="btn ${c}" type="button" ${extra}>${t}</button>`;

/* ---------- Courbe ---------- */
function curve(w, h, cls) {
  const m = { l: 34, r: 40, t: 14, b: 26 };
  const X = (x) => m.l + (x / 300) * (w - m.l - m.r);
  const Y = (y) => m.t + (1 - (y - 0.3) / 0.4) * (h - m.t - m.b);
  const pts = [];
  for (let x = 0; x <= 212; x += 4) {
    let y = 0.3 + 0.31 * (1 - Math.exp(-x / 80)) + 0.010 * Math.sin(x * 0.21) + 0.006 * Math.sin(x * 0.53) + 0.03 * Math.exp(-(((x - 188) / 10) ** 2));
    pts.push([x, Math.min(0.62, y)]);
  }
  pts.push([212, 0.59]);
  const d = pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
  const grid = [0.3, 0.4, 0.5, 0.6, 0.7].map((v) => `<line x1="${m.l}" x2="${w - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#d2d2d2"/><text x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end" font-size="12" fill="#595959">${String(v).replace('.', ',')}</text>`).join('');
  const xt = [0, 100, 200, 300].map((v) => `<text x="${X(v)}" y="${h - 6}" text-anchor="${v === 0 ? 'start' : v === 300 ? 'end' : 'middle'}" font-size="12" fill="#595959">${v}</text>`).join('');
  return `<svg class="cv ${cls}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Taux de victoire par mise à jour, 0,59 à la mise à jour 212, meilleur 0,62">
${grid}${xt}
<line x1="${m.l}" x2="${w - m.r}" y1="${Y(0.62)}" y2="${Y(0.62)}" stroke="#595959" stroke-dasharray="5 4"/>
<text x="${m.l + 4}" y="${Y(0.62) - 5}" font-size="12" fill="#111" font-weight="600">Meilleur 0,62</text>
<path d="${d}" fill="none" stroke="#111" stroke-width="2.2" stroke-linejoin="round"/>
<circle cx="${X(212)}" cy="${Y(0.59)}" r="4" fill="#111"/>
<text x="${X(212) + 8}" y="${Y(0.59) + 4}" font-size="13" font-weight="700" fill="#111">0,59</text>
</svg>`;
}
const CURVE = curve(358, 150, 'm') + curve(480, 190, 'd');

/* ---------- Pièces de l'accueil ---------- */
const pickPanel = `<div class="c"><div><div class="lbl">Relancer sur</div>
<div class="pick" role="radiogroup" aria-label="Machine">
 <label class="on"><i class="rb"></i><div><b>MSI</b><span class="s">Occupée · Entraînement PPO it5, fin estimée vers 18:47</span></div></label>
 <label class="off"><i class="rb"></i><div><b>cloud-ovh-1</b><span class="s">Moteur introuvable</span></div></label>
 <label class="off"><i class="rb"></i><div><b>Portable Aubin</b><span class="s">En pause</span></div></label>
 <label class="off"><i class="rb"></i><div><b>PC salon</b><span class="s">Hors ligne, moteur absent</span></div></label>
</div></div>
<div class="acts">${btn('Relancer sur MSI', 'pri fill')}${btn('Fermer', 'fill')}</div></div>`;

const failBody = (picker) => `<div class="c">${CAUSE}${kv([['Tentatives', '3 sur 3'], ['Machine', 'cloud-ovh-1']])}
<div class="acts">${btn('Relancer', 'pri fill')}${btn(picker ? 'Relancer ailleurs ▴' : 'Relancer ailleurs', 'fill', picker ? 'aria-expanded="true"' : '')}${btn('Voir le journal', 'fill')}${btn('Classer', 'fill')}${btn(ICON.more, 'ic', 'aria-label="Autres actions" title="Autres actions"')}</div></div>${picker ? pickPanel : ''}`;

const toTreat = (opts = {}) => {
  const i1 = row({
    open: opts.open1 !== false, g: 'fail', st: 'Échouée', t: 'Éval it5 carte Monde a échoué', mc: 'cloud-ovh-1', wh: 'il y a 30 min',
    x: btn('Relancer', 'pri'), pcx: true, xb: false, two: !!opts.picker, body: failBody(opts.picker),
  });
  const i2 = row({
    g: 'off', st: 'Hors ligne', t: 'PC salon hors ligne depuis 26 h', mc: 'moteur absent', wh: 'vue il y a 26 h',
    x: btn('Voir la machine'), pcx: true,
    body: `<div class="c">${kv([['Moteur', 'Absent, installation interrompue à « Collecting torch »'], ['Agent', '1.8, obsolète']])}<div class="acts">${btn('Voir la machine', 'pri fill')}${btn('Reporter 24 h', 'fill')}${btn('Classer', 'fill')}</div></div>`,
  });
  return sec('À traiter', 2, 'Tout classer') + i1 + i2;
};

const trainBody = () => `<div class="c">
<div><div class="big"><b>212/300</b><span>mises à jour · 71 %</span></div><div class="prog" role="progressbar" aria-valuenow="71" aria-valuemin="0" aria-valuemax="100"><i style="width:71%"></i></div></div>
${kv([['Fin estimée', 'vers 18:47'], ['Démarré', 'il y a 1 h 30'], ['Taux de victoire', '0,59 · meilleur 0,62'], ['Perte', '0,33']])}
<div class="acts">${btn('Voir le journal', '')}${btn('Suspendre', '')}${btn(ICON.star, 'ic', 'aria-label="Favori" title="Favori"')}${btn(ICON.more, 'ic', 'aria-label="Autres actions" title="Autres actions"')}</div></div>
<div class="c"><div><div class="lbl">Taux de victoire par mise à jour</div>${CURVE}</div>
<div><div class="lbl">MSI, en ce moment</div>${gauge('Processeur', 71, '71 %')}${gauge('Mémoire', 71, '22,6/32 Go')}${gauge('GPU', 88, '88 %')}${gauge('VRAM', 66, '7,9/12 Go')}</div></div>`;

const training = (open) => sec('En cours', 1) + row({
  open, g: 'run', st: 'En cours', t: 'Entraînement PPO it5', mc: 'MSI', wh: '212/300 · 71 %', x: 'vers 18:47', two: 'wide', body: trainBody(),
}) + row({
  g: 'queue', st: 'En file', t: '3 évaluations en file', mc: 'aucune machine', wh: '64 parties chacune',
  body: kv([['Tâches', 'Éval it5 lot 1, lot 2, lot 3'], ['Parties', '64 chacune, cartes de validation'], ['Attente', 'Aucune machine compatible : elles demandent le moteur réparé']]),
});

const machineRows = (o = {}) => {
  const pc = row({
    g: 'off', st: 'Hors ligne', t: 'PC salon', mc: 'vue il y a 26 h', wh: 'Moteur absent',
    body: kv([['Matériel', 'Intel Core i5-10400F · 6 cœurs · 16 Go · RTX 3060 12 Go'], ['Moteur', 'Absent, installation interrompue à « Collecting torch »'], ['Agent', '1.8, obsolète']]),
  });
  const pa = row({
    g: 'pause', st: 'En pause', t: 'Portable Aubin', mc: 'depuis 14:02', wh: 'Mise à jour 3.3 disponible',
    x: btn('Reprendre', o.showBtn ? 'pri' : ''), xb: true,
    body: `<div class="c">${kv([['Matériel', 'AMD Ryzen 7 5800U · 8 cœurs · 16 Go'], ['Agent', '3.2, 3.3 disponible']])}<div class="acts">${btn('Reprendre', 'pri fill')}${btn('Mettre à jour', 'fill')}${btn(ICON.more, 'ic', 'aria-label="Autres actions" title="Autres actions"')}</div></div>`,
  });
  const msiConfirm = o.confirm
    ? `<div class="confirm" role="alertdialog"><b>Mettre MSI en pause ?</b><p>L'entraînement PPO it5 (212/300) sera remis en file.</p><div class="acts">${btn('Mettre en pause', 'inv')}${btn('Garder', 'inv o')}</div></div>`
    : '';
  const msi = row({
    open: o.msiOpen, g: 'run', st: 'Occupée', t: 'MSI', mc: 'Entraînement PPO it5', wh: '212/300 · 71 %',
    x: btn('Pause', o.confirm ? 'pri' : ''), xb: true, two: true,
    body: `<div class="c">${msiConfirm}${kv([['Matériel', 'Intel Core i7-13700H · 16 cœurs · 32 Go · RTX 4070 12 Go'], ['Tâche', '<a href="#">Entraînement PPO it5 · 212/300 · vers 18:47</a>'], ['Agent', '3.3']])}
<div class="acts">${btn('Renommer', 'fill')}${btn(ICON.more, 'ic', 'aria-label="Autres actions" title="Autres actions"')}</div>
<div class="danger"><div class="lbl">Zone dangereuse</div><div class="acts">${btn('Arrêter le worker', 'fill')}${btn('Révoquer MSI', 'fill')}</div></div></div>
<div class="c"><div><div class="lbl">En ce moment</div>${gauge('Processeur', 71, '71 %')}${gauge('Mémoire', 71, '22,6/32 Go')}${gauge('GPU', 88, '88 %')}${gauge('VRAM', 66, '7,9/12 Go')}${gauge('Disque', 0, '212 Go libres').replace('<span class="tr"><i style="width:0%"></i></span>', '<span class="tr"></span>')}</div></div>`,
  });
  const co = row({
    g: 'free', st: 'Libre', t: 'cloud-ovh-1', mc: 'aucune tâche compatible', wh: 'Processeur 12 %',
    x: btn('Pause'), xb: true,
    body: `<div class="c">${kv([['Matériel', 'AMD EPYC 7543 · 8 cœurs · 16 Go · sans GPU'], ['Raison', 'Les 3 tâches en file demandent le moteur réparé'], ['Agent', '3.3']])}<div class="acts">${btn('Pause', 'fill')}${btn(ICON.more, 'ic', 'aria-label="Autres actions" title="Autres actions"')}</div></div>`,
  });
  return (o.pcFirst === false ? '' : '') + pc + pa + msi + co;
};

const recent = (n) => sec('Terminé récemment', '', 'Tous les résultats') +
  row({ g: 'ok', st: 'Réussie', t: 'Professeur contre aléatoire', mc: 'MSI', wh: '18:08', x: 'A meilleur', body: kv([['Verdict', 'A meilleur, p < 0,001'], ['Paires', '60']]) }) +
  row({ g: 'ok', st: 'Réussie', t: 'Éval professeur', mc: 'MSI', wh: 'il y a 2 h', x: '45/64 · 70 %', body: kv([['Victoires', '45 sur 64 (70 %)']]) }) +
  row({ g: 'ok', st: 'Réussie', t: 'Éval élève it4', mc: 'MSI', wh: 'il y a 2 h', x: '22/64 · 34 %', body: kv([['Victoires', '22 sur 64 (34 %)']]) });

const filterBar = () => `<div class="bar"><button class="btn ghost" type="button">Afficher : À suivre ${ICON.caret}</button>${btn(ICON.plusb + 'Créer une tâche', 'ghost', 'id="nt"')}</div>`;
const verdictBad = `<section class="verdict"><h1>${g('fail')}2 à traiter</h1><p>1 entraînement en cours · 3 en file · 4 machines</p></section>`;

const machinesHome = () => sec('Machines', 4, 'Gérer') + machineRows();

/* ---------- Écrans ---------- */
const screens = {};

// E1 ouverture
screens.E1 = shell({
  title: 'E1 Ouverture', active: 'fil',
  body: verdictBad + filterBar() + toTreat({ open1: true }) + training(false) + machinesHome() + recent(),
});

// E2 traiter l'échec, relancer ailleurs
screens.E2 = shell({
  title: 'E2 Traiter un échec', active: 'fil',
  body: verdictBad + toTreat({ open1: true, picker: true }) + training(false),
});

// E3 suivi de l'entraînement
screens.E3 = shell({
  title: 'E3 Suivi de l\'entraînement', active: 'fil',
  body: verdictBad + toTreat({ open1: false }).replace(/<details class="row" open>/, '<details class="row">') + training(true) + machinesHome(),
});

// E4 machines
screens.E4 = shell({
  title: 'E4 Machines', active: 'mach',
  body: `<div class="title2"><div><h1>Machines</h1><p>4 · 1 hors ligne · 1 en pause</p></div>${btn(ICON.plusb + 'Ajouter un ordinateur', 'ghost')}</div>
${sec('Problèmes d\'abord', '')}${machineRows({ msiOpen: true, confirm: true, showBtn: false })}
${sec('À mettre à jour', 2)}<div class="empty" style="justify-content:space-between;gap:12px;flex-wrap:wrap"><span><b style="color:#111">2 machines</b> : Portable Aubin, PC salon</span>${btn('Mettre à jour', 'ghost')}</div>`.replace(sec('Problèmes d\'abord', ''), ''),
});

// E5 résultats
const duel = row({
  open: true, g: 'ok', st: 'Réussie', t: 'Professeur contre aléatoire', mc: 'Duel · MSI', wh: '18:08', x: 'A meilleur', two: true,
  body: `<div class="c"><div class="verd"><b>A meilleur</b><span>p < 0,001 · 60 paires</span></div>
<div><div class="lbl">A : Professeur · B : aléatoire</div>${bar2('A gagne', 52 / 60 * 100, '52')}${bar2('B gagne', 17 / 60 * 100, '17', true)}${bar2('A seul', 38 / 60 * 100, '38')}${bar2('B seul', 3 / 60 * 100, '3', true)}</div></div>
<div class="c"><div class="acts">${btn('Relancer une copie', 'pri fill')}${btn('Ajouter une note', 'fill')}${btn(ICON.more + 'Exporter', 'fill')}</div></div>`,
});
const ev = row({
  open: true, g: 'ok', st: 'Réussie', t: 'Éval professeur', mc: 'Évaluation · MSI', wh: 'il y a 2 h', x: '45/64 · 70 %', two: true,
  body: `<div class="c"><div class="verd"><b>70 %</b><span>45 victoires sur 64 parties</span></div>
<div><div class="lbl">Victoires par difficulté</div>${bar2('Easy', 87.5, '14/16')}${bar2('Medium', 75, '12/16')}${bar2('Hard', 50, '8/16')}${bar2('Impossible', 18.75, '3/16')}</div></div>
<div class="c"><div class="acts">${btn('Relancer une copie', 'pri fill')}${btn('Ajouter une note', 'fill')}${btn(ICON.more + 'Exporter', 'fill')}</div></div>`,
});
screens.E5 = shell({
  title: 'E5 Résultats', active: 'res',
  body: `<div class="title2"><div><h1>Résultats</h1></div>${btn(ICON.plusb + 'Créer une évaluation', 'ghost')}</div>
<div class="seg" role="tablist"><button class="on" type="button">Tout</button><button type="button">Évaluations</button><button type="button">Duels</button><button type="button">Parties</button><button type="button">Modèles</button></div>
${sec('Aujourd\'hui', 5)}${duel}${ev}
${row({ g: 'ok', st: 'Réussie', t: 'Éval élève it4', mc: 'Évaluation · MSI', wh: 'il y a 2 h', x: '22/64 · 34 %', body: kv([['Victoires', '22 sur 64 (34 %)']]) })}
${row({ g: 'ok', st: 'Réussie', t: 'Éval aléatoire', mc: 'Évaluation · cloud-ovh-1', wh: 'il y a 2 h', x: '12/64 · 19 %', body: kv([['Victoires', '12 sur 64 (19 %)']]) })}
${row({ g: 'ok', st: 'Réussie', t: 'Replay A/B it4 contre it3', mc: 'Duel · MSI', wh: 'il y a 2 h', x: '4 paires', body: `<div class="acts">${btn('Ouvrir le replay', 'pri')}</div>` })}
${sec('Expériences', 1)}
${row({ g: 'ok', st: 'Terminée', t: 'D1 it4 contre it3, NorthAmerica', mc: 'Expérience', wh: '24,4 % contre 14,3 %', x: 'it4 meilleur', body: kv([['it4', '263/1080 (24,4 %)'], ['it3', '154/1080 (14,3 %)'], ['Historique', 'D1 succès · E6 non confirmé · E5 succès · E4 succès · E2 non confirmé']]) })}`,
});

// E6 Plus
const verConfirm = `<div class="confirm" role="alertdialog"><b>Approuver ea67dc90 ?</b><p>Toutes les machines pourront l'exécuter.</p><div class="acts">${btn('Approuver ea67dc90', 'inv')}${btn('Garder', 'inv o')}</div></div>`;
const plusBody = `<div class="title2"><div><h1>Plus</h1></div></div>
${sec('Administration', 6)}
${row({
  open: true, g: 'queue', st: 'À approuver', t: 'Versions du code', mc: 'ea67dc90 en essai', wh: 'd4865a22 approuvée', two: true,
  body: `<div class="c">${verConfirm}</div><div class="c">${kv([['d4865a22', 'Approuvée · toutes les machines'], ['ea67dc90', 'En essai · 1 machine']])}<div class="danger"><div class="lbl">Zone dangereuse</div><div class="acts">${btn('Révoquer ea67dc90', 'fill')}</div></div></div>`,
})}
${link('Pilotage automatique')}
${link('Journaux', '18:08 tâche réussie « Professeur contre aléatoire »')}
${link('Stockage et publication', '275 Ko sur 5 Go · 8 artefacts')}
${link('Accès et jetons')}
${link('Diagnostics')}
${sec('Atelier', 5)}
${link('Campagnes')}${link('Calcul')}${link('Suivi du projet')}${link('Studio')}${link('Stratégie')}
${sec('Application', '')}
${link('Préférences', 'Thème Système · notifications · vues enregistrées')}
<div class="foot">Aubin · Administrateur<br>${btn('Se déconnecter', 'ghost')}</div>`;
screens.E6 = shell({ title: 'E6 Plus', active: 'plus', body: plusBody });

// E6b recherche / commande
const cmd = (kind, t, meta) => `<a class="row linkrow" href="#"><span class="t">${t}</span><span class="meta"><span class="st" style="font-weight:500;color:#595959">${kind}</span><span class="mc">${meta}</span></span><i class="chev"></i></a>`;
screens.E6b = shell({
  title: 'E6b Recherche', active: 'plus', search: 'pause', counts: { fil: 2, mach: 4 },
  body: `${sec('Actions', 2)}${cmd('Action', 'Mettre MSI en pause', 'Machine occupée, confirmation demandée')}${cmd('Action', 'Reprendre Portable Aubin', 'En pause depuis 14:02')}
${sec('Machines', 1)}${cmd('Machine', 'Portable Aubin', 'En pause · depuis 14:02')}
${sec('Pages', 1)}${cmd('Page', 'Pilotage automatique', 'Plus · pause du pilotage')}`,
});

// E7 tout va bien
screens.E7 = shell({
  title: 'E7 Tout tourne', active: 'fil', counts: { fil: 0, mach: 4 },
  body: `<section class="verdict"><h1>${g('check')}Tout tourne</h1><p>1 entraînement en cours · 4 en file · 4 machines</p></section>
${filterBar()}
${sec('À traiter', 0)}<div class="empty">Rien à traiter</div>
${sec('En cours', 1)}${row({ g: 'run', st: 'En cours', t: 'Entraînement PPO it5', mc: 'MSI', wh: '212/300 · 71 %', x: 'vers 18:47', two: 'wide', body: trainBody() })}
${row({ g: 'queue', st: 'En file', t: '4 évaluations en file', mc: 'cloud-ovh-1 libre', wh: 'Éval it5 carte Monde, lots 1 à 3', body: kv([['Tâches', 'Éval it5 carte Monde, Éval it5 lot 1, lot 2, lot 3']]) })}
${sec('Machines', 4, 'Gérer')}
${row({ g: 'run', st: 'Occupée', t: 'MSI', mc: 'Entraînement PPO it5', wh: '212/300 · 71 %', x: btn('Pause'), xb: true, body: kv([['Matériel', 'Intel Core i7-13700H · 16 cœurs · 32 Go · RTX 4070 12 Go']]) })}
${row({ g: 'free', st: 'Libre', t: 'cloud-ovh-1', mc: 'moteur réparé', wh: 'Processeur 12 %', x: btn('Pause'), xb: true, body: kv([['Matériel', 'AMD EPYC 7543 · 8 cœurs · 16 Go · sans GPU']]) })}
${row({ g: 'free', st: 'Libre', t: 'Portable Aubin', mc: 'agent 3.3', wh: '', x: btn('Pause'), xb: true, body: kv([['Matériel', 'AMD Ryzen 7 5800U · 8 cœurs · 16 Go']]) })}
${row({ g: 'free', st: 'Libre', t: 'PC salon', mc: 'en ligne', wh: '', x: btn('Pause'), xb: true, body: kv([['Matériel', 'Intel Core i5-10400F · 6 cœurs · 16 Go · RTX 3060 12 Go']]) })}
${recent()}`,
});

/* ---------- Écriture ---------- */
function fr(html) {
  // espaces insécables dans le texte visible seulement (hors balises, style, svg)
  const fix = (t) => t
    .replace(/([^\s>]) :/g, '$1\u00a0:')
    .replace(/(\d) (%|Go|Ko|min\b|h\b|j\b|cœurs|parties|paires|mises)/g, '$1\u00a0$2')
    .replace(/(\d) (\d{3})\b/g, '$1\u00a0$2')
    .replace(/(\d) h (\d)/g, '$1\u00a0h\u00a0$2');
  return html.replace(/(<style>[\s\S]*?<\/style>|<svg[\s\S]*?<\/svg>|<[^>]*>)|([^<]+)/g, (m, a, b) => (a ? a : fix(b)));
}
for (const [k, v] of Object.entries(screens)) {
  fs.writeFileSync(path.join(__dirname, k + '.html'), fr(v));
}
console.log('écrit :', Object.keys(screens).join(', '));
