// Concept B : contexte et master-detail. Génère les maquettes statiques (HTML + CSS intégré).
// Usage : node build.js  (écrit m-E1.html … m-E7.html et d-E1.html … d-E6.html dans ce dossier)
const fs = require('fs');
const path = require('path');
const OUT = __dirname;
const N = '&nbsp;'; // espace insécable avant % et unités

// ---------- Icônes (formes, jamais de couleur) ----------
const IC = {
  run: '<circle cx="7" cy="7" r="5.5" fill="currentColor"/>',
  free: '<circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.6"/>',
  pause: '<rect x="2.5" y="1.5" width="3.2" height="11" fill="currentColor"/><rect x="8.3" y="1.5" width="3.2" height="11" fill="currentColor"/>',
  off: '<circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M2.8 11.2 11.2 2.8" stroke="currentColor" stroke-width="1.6"/>',
  fail: '<path d="M7 .8 13.6 12.8H.4Z" fill="currentColor"/><rect x="6.2" y="4.6" width="1.6" height="4.4" fill="#fff"/><rect x="6.2" y="10" width="1.6" height="1.6" fill="#fff"/>',
  queue: '<rect x="2" y="2" width="10" height="10" fill="none" stroke="currentColor" stroke-width="1.6"/>',
  ok: '<circle cx="7" cy="7" r="5.6" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M4.3 7.2 6.2 9.1 9.9 5" fill="none" stroke="currentColor" stroke-width="1.6"/>',
  trial: '<circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M7 2a5 5 0 0 1 0 10Z" fill="currentColor"/>',
  later: '<circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="2 1.6"/><path d="M7 4v3.4l2.2 1.4" fill="none" stroke="currentColor" stroke-width="1.4"/>',
};
const st = (k, cls = '') => `<svg class="st ${cls}" viewBox="0 0 14 14" aria-hidden="true">${IC[k]}</svg>`;
const UI = {
  home: '<path d="M3.5 10.5 12 3.5l8.5 7V20.5h-6v-6h-5v6h-6Z"/>',
  tasks: '<path d="M8 6.5h12M8 12h12M8 17.5h12"/><path d="M3.5 6.5h1M3.5 12h1M3.5 17.5h1"/>',
  results: '<path d="M3 20.5h18M6 20V12M11 20V5M16 20v-9M21 20v-4"/>',
  more: '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/>',
  chev: '<path d="M9 5.5 15.5 12 9 18.5"/>',
  back: '<path d="M15 5 8 12l7 7"/>',
  star: '<path d="M12 3.2l2.6 5.5 6 .8-4.4 4.1 1.1 5.9L12 16.6 6.7 19.5l1.1-5.9L3.4 9.5l6-.8Z"/>',
  dots: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
};
const ui = (k, s = 22) => `<svg class="ui" width="${s}" height="${s}" viewBox="0 0 24 24" aria-hidden="true">${UI[k]}</svg>`;

// ---------- CSS ----------
const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%}
:root{--ink:#111;--ink2:#383838;--ink3:#5f5f5f;--line:#d6d6d6;--line2:#858585;--bg2:#f3f3f3;--sel:#e3e3e3}
body{font:15px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;color:var(--ink);background:#fff;font-variant-numeric:tabular-nums;-webkit-tap-highlight-color:transparent}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.ui{fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;flex:none}
.ui circle{fill:currentColor;stroke:none}
.ui path[d^="M10.5"]{}
svg.st{width:14px;height:14px;flex:none;display:inline-block;vertical-align:-2px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.92em}
.g{color:var(--ink3)}
.b{font-weight:600}
/* boutons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;padding:0 16px;border:1.5px solid var(--ink);border-radius:8px;font-weight:600;background:#fff;white-space:nowrap}
.btn:active{background:var(--sel)}
.btn.pri{background:var(--ink);color:#fff}
.btn.pri:active{background:#3a3a3a}
.btn.txt{border-color:transparent;padding:0 8px}
.btn.wide{width:100%}
.ib{width:44px;height:44px;display:inline-grid;place-items:center;border-radius:8px;flex:none}
.ib:active{background:var(--sel)}
/* barres de progression et jauges */
.bar{height:4px;background:#d9d9d9;border-radius:2px;overflow:hidden}
.bar>i{display:block;height:100%;background:var(--ink)}
/* lignes de l'arbre de contexte */
.tree{border-top:1px solid var(--line)}
.grp{border-bottom:1px solid var(--line);position:relative}
.node{display:grid;grid-template-columns:22px 1fr auto;column-gap:10px;align-items:start;padding:12px 16px;min-height:56px;position:relative}
.node:active,.node.sel{background:var(--sel)}
.node>svg.st{margin-top:4px}
.node .nm{font-size:16px;font-weight:600;line-height:1.3}
.node .l2{font-size:14px;color:var(--ink2);margin-top:1px}
.node .l3{font-size:14px;color:var(--ink3);margin-top:2px}
.node .aside{align-self:center;display:flex;align-items:center;gap:4px;color:var(--ink3)}
.node .aside .btn{color:var(--ink)}.node .aside .btn.pri{color:#fff}
.row .v{white-space:nowrap}
.node.child{padding-left:48px;grid-template-columns:18px 1fr auto}
.node.child::before{content:"";position:absolute;left:22px;top:0;bottom:50%;border-left:1.5px solid var(--line2)}
.node.child::after{content:"";position:absolute;left:22px;top:50%;width:14px;border-top:1.5px solid var(--line2)}
.node.child.mid::before{bottom:0}
.node.todo{box-shadow:inset 5px 0 0 var(--ink)}
.node .cause{font-size:14px;color:var(--ink2);margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.node .bar{margin-top:7px;width:100%}
.sec-h{display:flex;align-items:baseline;justify-content:space-between;gap:8px;padding:20px 16px 8px;font-size:13px;font-weight:600;color:var(--ink3)}
.sec-h a{font-weight:400;min-height:44px;display:inline-flex;align-items:center;margin:-14px 0 -14px;padding:0 0 0 12px;text-decoration:underline;text-underline-offset:2px}
.row{display:flex;align-items:center;gap:10px;padding:10px 16px;min-height:48px;border-bottom:1px solid var(--line)}
.row:active{background:var(--sel)}
.row .k{flex:1;min-width:0}
.row .v{color:var(--ink3);text-align:right}
.rows{border-top:1px solid var(--line)}
/* ---------- iPhone ---------- */
.m{min-height:100dvh;padding:env(safe-area-inset-top) env(safe-area-inset-right) calc(72px + env(safe-area-inset-bottom)) env(safe-area-inset-left)}
.top{display:flex;align-items:center;gap:4px;padding:4px 4px 0 16px;min-height:52px}
.top .grow{flex:1;min-width:0}
.top.nav{padding-left:4px}
.back{display:inline-flex;align-items:center;gap:2px;min-height:44px;padding:0 10px 0 2px;font-size:16px;border-radius:8px}
.back:active{background:var(--sel)}
.verdict{padding:0 16px 14px}
.verdict h1{font-size:30px;line-height:1.15;font-weight:700;letter-spacing:-.01em}
.verdict .meta{font-size:14px;color:var(--ink2);margin-top:4px;display:flex;flex-wrap:wrap;gap:4px 10px}
.fresh{display:inline-flex;align-items:center;gap:6px}
.fresh::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--ink)}
.page-h{padding:0 16px 12px}
.page-h h1{font-size:26px;line-height:1.2;font-weight:700}
.ctx{display:flex;flex-wrap:wrap;align-items:center;gap:2px 6px;font-size:14px;color:var(--ink3);margin-bottom:4px}
.ctx a{text-decoration:underline;text-underline-offset:2px;color:var(--ink2);min-height:44px;min-width:44px;display:inline-flex;align-items:center}
.m .ctx{margin:-8px 0 -6px;min-height:44px}
.d .ctx a{min-height:0;min-width:0}
.state{display:flex;align-items:center;gap:8px;font-size:15px;margin-top:6px;color:var(--ink2)}
.state b{color:var(--ink)}
.tabbar{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid var(--line);padding:0 env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);display:grid;grid-template-columns:repeat(4,1fr);z-index:5}
.tab{height:58px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;font-size:12px;color:var(--ink3);position:relative}
.tab.on{color:var(--ink);font-weight:700}
.tab.on::before{content:"";position:absolute;top:0;left:28%;right:28%;border-top:3px solid var(--ink)}
.tab .bdg{position:absolute;top:6px;left:calc(50% + 6px);min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:var(--ink);color:#fff;font-size:11px;font-weight:700;display:grid;place-items:center}
.blk{padding:16px}
.blk+.blk{padding-top:0}
.lbl{font-size:13px;font-weight:600;color:var(--ink3);margin-bottom:6px}
.causebox{border-left:4px solid var(--ink);padding:2px 0 2px 12px;font-size:16px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}
.acts{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.acts .full{grid-column:1/-1}
.choose{margin-top:12px;border:1.5px solid var(--ink);border-radius:10px;overflow:hidden}
.choose .ch-h{padding:12px 14px 6px;font-weight:700}
.opt{display:grid;grid-template-columns:24px 1fr;gap:10px;align-items:center;padding:10px 14px;min-height:56px;border-top:1px solid var(--line)}
.opt .r{width:20px;height:20px;border-radius:50%;border:1.6px solid var(--ink)}
.opt.on .r{box-shadow:inset 0 0 0 4px #fff;background:var(--ink)}
.opt.dis{color:var(--ink3)}
.opt.dis .r{border-style:dashed;border-color:var(--ink3)}
.opt .t{font-weight:600}
.opt .s{font-size:14px;color:var(--ink3)}
.choose .ch-f{display:flex;gap:8px;padding:12px 14px;border-top:1px solid var(--line)}
.choose .ch-f .btn.pri{flex:1}
.confirm{border:1.5px solid var(--ink);border-radius:10px;padding:14px;margin-top:12px}
.confirm h3{font-size:16px;margin-bottom:4px}
.confirm p{font-size:15px;color:var(--ink2);margin-bottom:12px}
.confirm .f{display:flex;gap:8px}
.confirm .f .btn.pri{flex:1}
.log{font-size:14px}
.log li{list-style:none;display:grid;grid-template-columns:48px 1fr;gap:8px;padding:8px 0;border-bottom:1px solid var(--line)}
.log li.err{font-weight:600}
.log time{color:var(--ink3)}
.kv{display:grid;grid-template-columns:auto 1fr;column-gap:0;font-size:15px}
.kv dt{color:var(--ink3);padding:7px 0;border-bottom:1px solid var(--line)}
.kv dd{padding:7px 0 7px 16px;border-bottom:1px solid var(--line);text-align:right}
.gauges{display:grid;grid-template-columns:1fr 1fr;gap:12px 20px}
.gauge .t{display:flex;justify-content:space-between;gap:8px;font-size:14px;margin-bottom:5px}
.gauge .t span:first-child{color:var(--ink3)}
.big{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.big .n{font-size:28px;font-weight:700;line-height:1.1}
.big .u{color:var(--ink2)}
.chart{width:100%;height:auto;display:block}
.chart text{font:12px -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;fill:var(--ink3)}
.chart .end{fill:var(--ink);font-weight:700;font-size:13px}
.seg{display:flex;border:1.5px solid var(--ink);border-radius:9px;overflow:hidden;margin:0 16px 4px}
.seg a{flex:1;min-height:44px;display:grid;place-items:center;font-size:14px;font-weight:600;border-left:1px solid var(--ink)}
.seg a:first-child{border-left:0}
.seg a.on{background:var(--ink);color:#fff}
.danger{border-top:1px solid var(--line);margin-top:8px;padding:16px}
.danger .btn{border-style:dashed}
.res .vd{font-size:16px;font-weight:700}
.diffs{display:grid;grid-template-columns:auto 1fr auto;gap:6px 10px;align-items:center;font-size:14px}
.diffs .bar{height:6px}
/* ---------- PC ---------- */
.d{display:grid;grid-template-columns:220px 400px minmax(0,1fr);min-height:100vh;font-size:14px}
.rail{background:var(--bg2);border-right:1px solid var(--line);padding:16px 10px;display:flex;flex-direction:column;gap:2px}
.rail .brand{font-weight:700;font-size:15px;padding:4px 10px 12px}
.rail .srch{display:flex;align-items:center;gap:8px;height:36px;border:1.5px solid var(--line2);border-radius:8px;padding:0 10px;color:var(--ink3);background:#fff;margin:0 0 12px}
.rail .srch kbd{margin-left:auto;font:12px ui-monospace,Menlo,monospace;border:1px solid var(--line2);border-radius:4px;padding:0 4px}
.rail a.it{display:flex;align-items:center;gap:10px;height:34px;padding:0 10px;border-radius:7px}
.rail a.it:hover{background:var(--sel)}
.rail a.it.on{background:var(--ink);color:#fff;font-weight:600}
.rail a.it .n{margin-left:auto;font-weight:700}
.rail .grp-t{font-size:12px;font-weight:600;color:var(--ink3);padding:16px 10px 4px}
.rail .foot{margin-top:auto;padding:12px 10px 0;font-size:13px;color:var(--ink2);display:flex;flex-direction:column;gap:4px}
.master{border-right:1px solid var(--line);min-width:0}
.master .mh{padding:18px 16px 12px}
.master .mh h1{font-size:24px;font-weight:700;line-height:1.2}
.master .mh .meta{font-size:13px;color:var(--ink2);margin-top:4px;display:flex;gap:10px;flex-wrap:wrap}
.d .node{min-height:48px;padding:10px 14px}
.d .node.child{padding-left:46px}
.d .node .nm{font-size:15px}
.d .node .l2,.d .node .l3,.d .node .cause{font-size:13px}
.d .btn{min-height:34px;padding:0 12px;font-size:14px}
.d .btn.sm{min-height:30px;padding:0 10px;font-size:13px}
.d .sec-h{padding:16px 14px 6px;font-size:12px}
.d .row{min-height:40px;padding:8px 14px}
.detail{min-width:0;padding:16px 32px 40px}
.crumb{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink3);min-height:32px}
.crumb a{color:var(--ink2);text-decoration:underline;text-underline-offset:2px}
.crumb a.btn,.crumb a.ib{text-decoration:none;color:var(--ink)}
.crumb .sp{flex:1}
.d .ib{width:34px;height:34px}
.dh{margin:6px 0 16px}
.dh h2{font-size:24px;line-height:1.2;font-weight:700}
.rel{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border:1px solid var(--line);border-radius:8px;margin-bottom:20px}
.rel a{padding:10px 12px;border-left:1px solid var(--line);display:block}
.rel a:first-child{border-left:0}
.rel a:hover{background:var(--bg2)}
.rel .k{font-size:12px;color:var(--ink3)}
.rel .v{font-weight:600;display:flex;align-items:center;gap:6px;margin-top:2px}
.rel .s{font-size:13px;color:var(--ink2)}
.cols{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:28px}
.cols>div:last-child .gauges{grid-template-columns:1fr}
.dsec{margin-bottom:22px}
.dsec>.lbl{font-size:12px}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin:4px 0 14px}
.tabs a{padding:8px 12px;font-weight:600;color:var(--ink3);border-bottom:3px solid transparent;margin-bottom:-1px}
.tabs a.on{color:var(--ink);border-color:var(--ink)}
.d .causebox{font-size:15px}
.d .acts{display:flex;gap:8px;flex-wrap:wrap}
.d .opt{min-height:46px;padding:8px 14px}
.d .confirm p{font-size:14px}
.d .log{font-size:13px}
.d .kv{font-size:14px}
.d .kv dt{padding:6px 0}.d .kv dd{padding:6px 0 6px 16px}
`;

// ---------- Gabarits ----------
const doc = (title, body, cls) => `<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${title}</title>
<style>${CSS}</style></head>
<body class="${cls}">${body}</body></html>`;

const TABS = [['home', 'Accueil'], ['tasks', 'Tâches'], ['results', 'Résultats'], ['more', 'Plus']];
const tabbar = (on, badge = 2) => `<nav class="tabbar" aria-label="Sections">${TABS.map(([k, l]) =>
  `<a class="tab${l === on ? ' on' : ''}" href="#" ${l === on ? 'aria-current="page"' : ''}>${ui(k, 24)}<span>${l}</span>${k === 'home' && badge ? `<span class="bdg">${badge}</span>` : ''}</a>`).join('')}</nav>`;

const searchBtn = `<a class="ib" href="#" aria-label="Rechercher">${ui('search')}</a>`;
const moreBtn = `<a class="ib" href="#" aria-label="Autres actions">${ui('dots')}</a>`;
const favBtn = `<a class="ib" href="#" aria-label="Favori" aria-pressed="false">${ui('star')}</a>`;
const chev = `<span class="aside">${ui('chev', 18)}</span>`;

const RAIL_PLUS = ['Versions du code', 'Pilotage automatique', 'Journaux', 'Stockage et publication', 'Accès et jetons', 'Diagnostics', 'Atelier', 'Préférences'];
const rail = (on, badge = 2) => `<aside class="rail">
  <div class="brand">OpenFront SI</div>
  <div class="srch">${ui('search', 16)}<span>Rechercher</span><kbd>Ctrl K</kbd></div>
  ${TABS.slice(0, 3).map(([k, l]) => `<a class="it${l === on ? ' on' : ''}" href="#">${ui(k, 18)}<span>${l}</span>${k === 'home' && badge ? `<span class="n">${badge}</span>` : ''}</a>`).join('')}
  <div class="grp-t">Plus</div>
  ${RAIL_PLUS.map(l => `<a class="it${l === on ? ' on' : ''}" href="#"><span>${l}</span></a>`).join('')}
  <div class="foot"><span class="fresh">En direct · 18:10</span><span class="g">Aubin · administrateur</span></div>
</aside>`;

// ---------- Contenus partagés ----------
// Arbre de contexte : machines et leurs tâches, problèmes d'abord.
function tree({ desk = false, sel = '', allGood = false } = {}) {
  const S = (k) => (sel === k ? ' sel' : '');
  const inl = (html) => (desk ? `<span class="aside">${html}</span>` : chev);
  if (allGood) {
    return `<div class="tree">
  <div class="grp">
    <a class="node${S('msi')}" href="#">${st('run')}<div><div class="nm">MSI</div><div class="l2">Occupée</div></div>${chev}</a>
    <a class="node child${S('ppo')}" href="#">${st('run')}<div><div class="nm">Entraînement PPO it5</div><div class="l2">En cours · 212/300 · 71${N}%</div><div class="bar"><i style="width:71%"></i></div><div class="l3">Fin estimée vers 18:47</div></div>${chev}</a>
  </div>
  <div class="grp">
    <a class="node" href="#">${st('free')}<div><div class="nm">cloud-ovh-1</div><div class="l2">Libre</div><div class="l3">Aucune tâche compatible</div></div>${chev}</a>
  </div>
  <div class="grp">
    <div class="node">${st('pause')}<div><div class="nm">Portable Aubin</div><div class="l2">En pause depuis 14:02</div><div class="l3">Mise à jour 3.3 disponible</div></div><span class="aside"><a class="btn" href="#">Reprendre</a></span></div>
  </div>
  <div class="grp">
    <a class="node" href="#">${st('later')}<div><div class="nm">PC salon</div><div class="l2">Hors ligne · vue il y a 26${N}h</div><div class="l3">Reporté jusqu'à demain 18:10</div></div>${chev}</a>
  </div>
  <div class="grp">
    <a class="node" href="#">${st('queue')}<div><div class="nm">File d'attente</div><div class="l2">4 en file</div><div class="l3">Éval it5 carte Monde, lots 1 à 3</div></div>${chev}</a>
  </div>
</div>`;
  }
  return `<div class="tree">
  <div class="grp">
    <a class="node${S('ovh')}" href="#">${st('free')}<div><div class="nm">cloud-ovh-1</div><div class="l2">Libre · aucune tâche compatible</div></div>${chev}</a>
    <${desk ? 'div' : 'a href="#"'} class="node child todo${S('eval')}">${st('fail')}<div><div class="nm">Éval it5 carte Monde</div><div class="l2"><b>Échouée</b> · il y a 30${N}min</div><div class="cause">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</div><div class="l3">3 tentatives sur 3</div></div>${inl('<a class="btn sm pri" href="#">Relancer</a>')}</${desk ? 'div' : 'a'}>
  </div>
  <div class="grp">
    <${desk ? 'div' : 'a href="#"'} class="node todo${S('salon')}">${st('off')}<div><div class="nm">PC salon</div><div class="l2"><b>Hors ligne</b> · vue il y a 26${N}h</div><div class="l3">Moteur absent · agent trop ancien</div></div>${inl('<a class="btn sm" href="#">Reporter 24 h</a>')}</${desk ? 'div' : 'a'}>
  </div>
  <div class="grp">
    <a class="node${S('msi')}" href="#">${st('run')}<div><div class="nm">MSI</div><div class="l2">Occupée</div></div>${chev}</a>
    <a class="node child${S('ppo')}" href="#">${st('run')}<div><div class="nm">Entraînement PPO it5</div><div class="l2">En cours · 212/300 · 71${N}%</div><div class="bar"><i style="width:71%"></i></div><div class="l3">Fin estimée vers 18:47</div></div>${chev}</a>
  </div>
  <div class="grp">
    <div class="node${S('portable')}">${st('pause')}<div><div class="nm">Portable Aubin</div><div class="l2">En pause depuis 14:02</div><div class="l3">Mise à jour 3.3 disponible</div></div><span class="aside"><a class="btn${desk ? ' sm' : ''}" href="#">Reprendre</a></span></div>
  </div>
  <div class="grp">
    <a class="node" href="#">${st('queue')}<div><div class="nm">File d'attente</div><div class="l2">3 en file · attendent le moteur réparé</div><div class="l3">Éval it5 lot 1, lot 2, lot 3</div></div>${chev}</a>
  </div>
</div>`;
}

const treeFoot = (desk) => `
<div class="sec-h"><span>Code</span></div>
<div class="rows">
  <a class="row" href="#">${st('ok')}<span class="k mono">d4865a22</span><span class="v">Approuvée · toutes</span></a>
  <a class="row" href="#">${st('trial')}<span class="k mono">ea67dc90</span><span class="v">En essai · à approuver</span>${ui('chev', 18)}</a>
</div>
<div class="sec-h"><span>Dernier résultat</span><a href="#">Résultats</a></div>
<div class="rows">
  <a class="row" href="#">${st('ok')}<span class="k">Professeur contre aléatoire</span><span class="v"><b style="color:var(--ink)">A meilleur</b> · 18:08</span>${ui('chev', 18)}</a>
</div>
<div class="rows" style="margin-top:20px">
  <a class="row" href="#">${ui('plus', 20)}<span class="k b">Ajouter un ordinateur</span></a>
  <a class="row" href="#"><span style="width:20px"></span><span class="k">Machines révoquées</span>${ui('chev', 18)}</a>
</div>`;

// Détail de la tâche échouée
function evalDetail({ desk = false, choose = false, tab = 'Résumé' } = {}) {
  const chooser = choose ? `
  <div class="choose" role="radiogroup" aria-label="Relancer sur">
    <div class="ch-h">Relancer sur</div>
    <label class="opt on"><span class="r"></span><span><span class="t">MSI</span><br><span class="s">Occupée · libre vers 18:47 · proposée</span></span></label>
    <label class="opt"><span class="r"></span><span><span class="t">Portable Aubin</span><br><span class="s">En pause · sera reprise</span></span></label>
    <label class="opt dis"><span class="r"></span><span><span class="t">cloud-ovh-1</span><br><span class="s">Moteur à réparer</span></span></label>
    <label class="opt dis"><span class="r"></span><span><span class="t">PC salon</span><br><span class="s">Hors ligne</span></span></label>
    <div class="ch-f"><a class="btn pri" href="#">Relancer sur MSI</a><a class="btn" href="#">Fermer</a></div>
  </div>` : '';
  const actions = desk
    ? `<div class="acts"><a class="btn pri" href="#">Relancer</a><a class="btn" href="#">Relancer ailleurs</a><a class="btn" href="#">Classer</a></div>${chooser}`
    : `<div class="acts"><a class="btn pri full" href="#">Relancer</a><a class="btn" href="#">Relancer ailleurs</a><a class="btn" href="#">Classer</a></div>${chooser}`;
  const cause = `<div class="lbl">Cause</div><div class="causebox">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</div>`;
  const log = `<ul class="log">
      <li class="err"><time>17:40</time><span>Échec, tentative 3 sur 3 sur cloud-ovh-1<br><span class="mono" style="font-weight:400">Moteur introuvable : node a quitté avec le code 1 (tsconfig)</span></span></li>
    </ul>`;
  const related = `<div class="rows">
      <a class="row" href="#">${st('free')}<span class="k">cloud-ovh-1 <span class="g">· moteur à réparer</span></span>${ui('chev', 18)}</a>
      <a class="row" href="#">${st('queue')}<span class="k">3 évals en file l'attendent <span class="g">· lot 1, 2, 3</span></span>${ui('chev', 18)}</a>
      <a class="row" href="#">${st('run')}<span class="k">Entraînement PPO it5 <span class="g">· même expérience</span></span>${ui('chev', 18)}</a>
    </div>`;
  if (!desk) {
    return `
<header class="top nav"><a class="back" href="#">${ui('back')}<span>Accueil</span></a><span class="grow"></span>${favBtn}${moreBtn}</header>
<div class="page-h">
  <div class="ctx"><a href="#">Expérience it5</a><span>·</span><span>Évaluation</span></div>
  <h1>Éval it5 carte Monde</h1>
  <div class="state">${st('fail')}<span><b>Échouée</b> · il y a 30${N}min · 3 tentatives sur 3</span></div>
</div>
<div class="blk">${cause}</div>
<div class="blk">${actions}</div>
<div class="sec-h"><span>Liée à</span></div>
${related}
<div class="sec-h"><span>Journal de la tâche</span><a href="#">Tout le journal</a></div>
<div style="padding:0 16px">${log}</div>
<div class="rows" style="margin-top:16px">
  <a class="row" href="#"><span class="k">Configuration</span>${ui('chev', 18)}</a>
  <a class="row" href="#"><span class="k">Identifiant</span>${ui('chev', 18)}</a>
</div>`;
  }
  return `
<div class="crumb"><a href="#">Accueil</a>›<a href="#">cloud-ovh-1</a>›<span>Éval it5 carte Monde</span><span class="sp"></span>${favBtn}<a class="ib" href="#" aria-label="Copier le lien">${ui('link', 18)}</a>${moreBtn}</div>
<div class="dh">
  <div class="ctx"><a href="#">Expérience it5</a><span>·</span><span>Évaluation</span></div>
  <h2>Éval it5 carte Monde</h2>
  <div class="state">${st('fail')}<span><b>Échouée</b> · il y a 30${N}min · 3 tentatives sur 3</span></div>
</div>
<div class="rel">
  <a href="#"><div class="k">Dernière machine</div><div class="v">${st('free')}cloud-ovh-1</div><div class="s">Libre · moteur à réparer</div></a>
  <a href="#"><div class="k">Expérience</div><div class="v">it5</div><div class="s">1 en cours · 3 en file · 1 échouée</div></a>
  <a href="#"><div class="k">Bloque aussi</div><div class="v">${st('queue')}3 évals en file</div><div class="s">Éval it5 lot 1, 2, 3</div></a>
</div>
<div class="tabs"><a class="${tab === 'Résumé' ? 'on' : ''}" href="#">Résumé</a><a href="#">Métriques</a><a class="${tab === 'Journal' ? 'on' : ''}" href="#">Journal</a><a href="#">Configuration</a></div>
<div class="cols">
  <div>
    <div class="dsec">${cause}</div>
    <div class="dsec">${actions}</div>
  </div>
  <div>
    <div class="dsec"><div class="lbl">Journal, première erreur</div>${log}<div style="margin-top:8px"><a class="g" href="#" style="text-decoration:underline">Tout le journal de la tâche</a></div></div>
    <div class="dsec"><div class="lbl">Tâche</div><dl class="kv"><dt>Type</dt><dd>Évaluation</dd><dt>Tentatives</dt><dd>3 sur 3</dd><dt>Identifiant</dt><dd><a class="g" href="#" style="text-decoration:underline">Copier</a></dd></dl></div>
  </div>
</div>`;
}

// Courbe : taux de victoire (seules les valeurs 0,59 et 0,62 viennent de CONTENU.md ; le tracé est illustratif)
function chart(w = 358, h = 170) {
  const pl = 34, pr = 56, pt = 12, pb = 24;
  const X = (u) => pl + (u / 300) * (w - pl - pr);
  const Y = (v) => pt + (1 - (v - 0.1) / 0.6) * (h - pt - pb);
  const pts = [[0, .18], [20, .22], [40, .27], [60, .33], [80, .38], [100, .43], [120, .47], [140, .52], [160, .55], [175, .62], [190, .58], [200, .60], [212, .59]];
  const poly = pts.map(([u, v]) => `${X(u).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
  const grid = [.2, .4, .6].map(v => `<line x1="${pl}" x2="${w - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="#d6d6d6"/><text x="${pl - 6}" y="${Y(v) + 4}" text-anchor="end">${String(v).replace('.', ',')}</text>`).join('');
  const xt = [0, 100, 200, 300].map(u => `<text x="${X(u)}" y="${h - 6}" text-anchor="middle">${u}</text>`).join('');
  return `<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Taux de victoire selon les mises à jour, dernier 0,59, meilleur 0,62">
  ${grid}${xt}
  <line x1="${X(212)}" x2="${X(212)}" y1="${pt}" y2="${h - pb}" stroke="#858585" stroke-dasharray="3 3"/>
  <line x1="${X(212)}" x2="${X(300)}" y1="${h - pb}" y2="${h - pb}" stroke="#111" stroke-width="1" stroke-dasharray="1 3"/>
  <polyline points="${poly}" fill="none" stroke="#111" stroke-width="2" stroke-linejoin="round"/>
  <circle cx="${X(175)}" cy="${Y(.62)}" r="3.5" fill="#fff" stroke="#111" stroke-width="1.5"/>
  <text x="${X(175)}" y="${Y(.62) - 8}" text-anchor="middle">meilleur 0,62</text>
  <circle cx="${X(212)}" cy="${Y(.59)}" r="4" fill="#111"/>
  <text class="end" x="${X(212) + 8}" y="${Y(.59) + 4}">0,59</text>
  <text x="${X(300)}" y="${h - pb - 6}" text-anchor="end">reste 88</text>
</svg>`;
}

const msiGauges = `<div class="gauges">
  <div class="gauge"><div class="t"><span>Processeur</span><span>71${N}%</span></div><div class="bar"><i style="width:71%"></i></div></div>
  <div class="gauge"><div class="t"><span>GPU</span><span>88${N}%</span></div><div class="bar"><i style="width:88%"></i></div></div>
  <div class="gauge"><div class="t"><span>Mémoire</span><span>22,6/32${N}Go</span></div><div class="bar"><i style="width:71%"></i></div></div>
  <div class="gauge"><div class="t"><span>VRAM</span><span>7,9/12${N}Go</span></div><div class="bar"><i style="width:66%"></i></div></div>
</div>`;

function trainDetail({ desk = false } = {}) {
  const prog = `<div class="big"><span class="n">212/300</span><span class="u">mises à jour · 71${N}%</span></div>
  <div class="bar" style="height:6px;margin:10px 0 8px"><i style="width:71%"></i></div>
  <div style="font-size:15px"><b>Fin estimée vers 18:47</b> <span class="g">· démarré à 16:40, il y a 1${N}h${N}30</span></div>`;
  const metrics = `<dl class="kv"><dt>Taux de victoire</dt><dd><b>0,59</b> <span class="g">· meilleur 0,62</span></dd><dt>Perte</dt><dd>0,33</dd></dl>`;
  const fam = `<div class="rows">
    <a class="row" href="#">${st('fail')}<span class="k">Éval it5 carte Monde <span class="g">· échouée</span></span>${ui('chev', 18)}</a>
    <a class="row" href="#">${st('queue')}<span class="k">Éval it5 lot 1, lot 2, lot 3 <span class="g">· en file</span></span>${ui('chev', 18)}</a>
  </div>`;
  const log = `<ul class="log"><li><time>16:40</time><span>Entraînement démarré sur MSI</span></li></ul>`;
  if (!desk) {
    return `
<header class="top nav"><a class="back" href="#">${ui('back')}<span>Accueil</span></a><span class="grow"></span>${favBtn}${moreBtn}</header>
<div class="page-h">
  <div class="ctx"><a href="#">Expérience it5</a><span>·</span><span>Entraînement sur</span><a href="#">MSI</a></div>
  <h1>Entraînement PPO it5</h1>
  <div class="state">${st('run')}<span><b>En cours</b> · mis à jour à 18:10</span></div>
</div>
<div class="blk">${prog}</div>
<div class="seg" role="tablist"><a class="on" href="#">Résumé</a><a href="#">Journal</a><a href="#">Configuration</a></div>
<div class="blk"><div class="lbl">Taux de victoire</div>${chart()}</div>
<div class="blk" style="padding-top:0">${metrics}</div>
<div class="sec-h"><span>Sur MSI en ce moment</span><a href="#">Fiche de MSI</a></div>
<div class="blk" style="padding-top:4px">${msiGauges}</div>
<div class="sec-h"><span>Même expérience</span><a href="#">Expérience it5</a></div>
${fam}
<div class="sec-h"><span>Journal</span><a href="#">Tout le journal</a></div>
<div style="padding:0 16px">${log}</div>`;
  }
  return `
<div class="crumb"><a href="#">Accueil</a>›<a href="#">MSI</a>›<span>Entraînement PPO it5</span><span class="sp"></span>${favBtn}<a class="ib" href="#" aria-label="Copier le lien">${ui('link', 18)}</a>${moreBtn}</div>
<div class="dh">
  <div class="ctx"><a href="#">Expérience it5</a><span>·</span><span>Entraînement</span></div>
  <h2>Entraînement PPO it5</h2>
  <div class="state">${st('run')}<span><b>En cours</b> · mis à jour à 18:10</span></div>
</div>
<div class="rel">
  <a href="#"><div class="k">Machine</div><div class="v">${st('run')}MSI</div><div class="s">Occupée · GPU 88${N}%</div></a>
  <a href="#"><div class="k">Expérience</div><div class="v">it5</div><div class="s">1 en cours · 3 en file · 1 échouée</div></a>
  <a href="#"><div class="k">Ensuite</div><div class="v">${st('queue')}3 évals en file</div><div class="s">Éval it5 lot 1, 2, 3</div></a>
</div>
<div class="tabs"><a class="on" href="#">Résumé</a><a href="#">Métriques</a><a href="#">Journal</a><a href="#">Configuration</a></div>
<div class="cols">
  <div>
    <div class="dsec">${prog}</div>
    <div class="dsec"><div class="lbl">Taux de victoire selon les mises à jour</div>${chart(420, 200)}</div>
  </div>
  <div>
    <div class="dsec"><div class="lbl">Métriques</div>${metrics}</div>
    <div class="dsec"><div class="lbl">MSI en ce moment</div>${msiGauges}</div>
    <div class="dsec"><div class="lbl">Journal</div>${log}</div>
  </div>
</div>`;
}

function msiFiche({ desk = false, confirm = false } = {}) {
  const conf = confirm ? `<div class="confirm" role="alertdialog" aria-label="Mettre MSI en pause">
    <h3>Mettre MSI en pause ?</h3>
    <p>Entraînement PPO it5 (212/300, 71${N}%) sera remis en file. MSI ne prendra plus de tâche.</p>
    <div class="f"><a class="btn pri" href="#">Mettre en pause</a><a class="btn" href="#">Garder</a></div>
  </div>` : '';
  const task = `<div class="rows"><a class="row" href="#">${st('run')}<span class="k"><b>Entraînement PPO it5</b><br><span class="g" style="font-size:14px">212/300 · 71${N}% · fin vers 18:47</span></span>${ui('chev', 18)}</a></div>`;
  const results = `<div class="rows">
    <a class="row" href="#">${st('ok')}<span class="k">Professeur contre aléatoire</span><span class="v">A meilleur</span>${ui('chev', 18)}</a>
    <a class="row" href="#">${st('ok')}<span class="k">Éval professeur</span><span class="v">70${N}%</span>${ui('chev', 18)}</a>
    <a class="row" href="#">${st('ok')}<span class="k">Éval élève it4</span><span class="v">34${N}%</span>${ui('chev', 18)}</a>
  </div>`;
  const hw = `<dl class="kv"><dt>Processeur</dt><dd>Intel Core i7-13700H, 16 cœurs</dd><dt>Mémoire</dt><dd>32${N}Go</dd><dt>GPU</dt><dd>RTX 4070 12${N}Go</dd><dt>Agent</dt><dd>3.3 · à jour</dd></dl>`;
  const log = `<ul class="log"><li><time>18:08</time><span>Tâche réussie « Professeur contre aléatoire »</span></li><li><time>16:40</time><span>Entraînement PPO it5 démarré</span></li></ul>`;
  const danger = `<div class="danger"><div class="lbl">Zone dangereuse</div><div class="acts" style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn" href="#">Arrêter le worker</a><a class="btn" href="#">Révoquer MSI</a></div></div>`;
  if (!desk) {
    return `
<header class="top nav"><a class="back" href="#">${ui('back')}<span>Accueil</span></a><span class="grow"></span>${favBtn}${moreBtn}</header>
<div class="page-h">
  <div class="ctx"><span>Machine</span></div>
  <h1>MSI</h1>
  <div class="state">${st('run')}<span><b>Occupée</b> · en direct</span></div>
</div>
<div class="blk"><a class="btn wide" href="#">Mettre en pause</a>${conf}</div>
<div class="sec-h"><span>Tâche en cours</span></div>
${task}
<div class="sec-h"><span>En ce moment</span></div>
<div class="blk" style="padding-top:4px">${msiGauges}</div>
<div class="sec-h"><span>Résultats produits ici</span><a href="#">Tous les résultats</a></div>
${results}
<div class="sec-h"><span>Journal de MSI</span><a href="#">Tout le journal</a></div>
<div style="padding:0 16px">${log}</div>
<div class="sec-h"><span>Matériel</span></div>
<div style="padding:0 16px">${hw}</div>
<div class="rows" style="margin-top:16px">
  <a class="row" href="#"><span class="k">Démarrage automatique</span>${ui('chev', 18)}</a>
  <a class="row" href="#"><span class="k">Mode et performances</span>${ui('chev', 18)}</a>
</div>
${danger}`;
  }
  return `
<div class="crumb"><a href="#">Accueil</a>›<span>MSI</span><span class="sp"></span>${favBtn}<a class="ib" href="#" aria-label="Copier le lien">${ui('link', 18)}</a>${moreBtn}</div>
<div class="dh" style="display:flex;align-items:flex-end;gap:16px">
  <div style="flex:1"><div class="ctx"><span>Machine</span></div><h2>MSI</h2>
  <div class="state">${st('run')}<span><b>Occupée</b> · en direct</span></div></div>
  <a class="btn pri" href="#">Mettre en pause</a>
</div>
${conf}
<div class="tabs"><a class="on" href="#">Résumé</a><a href="#">Performances</a><a href="#">Journal</a><a href="#">Mises à jour</a></div>
<div class="cols">
  <div>
    <div class="dsec"><div class="lbl">Tâche en cours</div>${task}</div>
    <div class="dsec"><div class="lbl">En ce moment</div>${msiGauges}</div>
    <div class="dsec"><div class="lbl">Résultats produits ici</div>${results}</div>
  </div>
  <div>
    <div class="dsec"><div class="lbl">Matériel</div>${hw}</div>
    <div class="dsec"><div class="lbl">Journal de MSI</div>${log}</div>
    <div class="dsec" style="border-top:1px solid var(--line);padding-top:12px"><div class="lbl">Zone dangereuse</div><div class="acts"><a class="btn" href="#" style="border-style:dashed">Arrêter le worker</a><a class="btn" href="#" style="border-style:dashed">Révoquer MSI</a></div></div>
  </div>
</div>`;
}

// Résultats : chaque ligne porte son verdict et son origine (tâche, machine)
function resultsList({ desk = false, sel = '' } = {}) {
  const S = (k) => (sel === k ? ' sel' : '');
  return `<div class="tree">
  <div class="grp"><a class="node${S('duel')}" href="#">${st('ok')}<div><div class="nm">Professeur contre aléatoire</div><div class="l2"><b>A meilleur</b> · 52 contre 17 sur 60 paires · p${N}&lt;${N}0,001</div><div class="l3">Duel · MSI · 18:08</div></div>${chev}</a></div>
  <div class="grp"><a class="node${S('prof')}" href="#">${st('ok')}<div><div class="nm">Éval professeur</div><div class="l2"><b>70${N}%</b> · 45/64 victoires</div><div class="bar" style="width:70%"><i style="width:100%"></i></div><div class="l3">Évaluation · MSI · il y a 2${N}h</div></div>${chev}</a></div>
  <div class="grp"><a class="node" href="#">${st('ok')}<div><div class="nm">Éval élève it4</div><div class="l2"><b>34${N}%</b> · 22/64 victoires</div><div class="bar" style="width:34%"><i style="width:100%"></i></div><div class="l3">Évaluation · MSI · il y a 2${N}h</div></div>${chev}</a></div>
  <div class="grp"><a class="node" href="#">${st('ok')}<div><div class="nm">Éval aléatoire</div><div class="l2"><b>19${N}%</b> · 12/64 victoires</div><div class="bar" style="width:19%"><i style="width:100%"></i></div><div class="l3">Évaluation · cloud-ovh-1 · il y a 2${N}h</div></div>${chev}</a></div>
  <div class="grp"><a class="node" href="#">${st('ok')}<div><div class="nm">Replay A/B it4 contre it3</div><div class="l2">4 paires · replay image par image</div><div class="l3">Duel · MSI</div></div>${chev}</a></div>
  <div class="grp"><a class="node" href="#">${st('ok')}<div><div class="nm">D1 · it4 contre it3</div><div class="l2"><b>it4 meilleur</b> · 24,4${N}% contre 14,3${N}% sur 1${N}080 parties</div><div class="l3">Expérience · NorthAmerica</div></div>${chev}</a></div>
  <div class="grp"><a class="node" href="#">${st('fail')}<div><div class="nm">Éval it5 carte Monde</div><div class="l2">Pas de résultat · échouée</div><div class="l3">Ouvrir la tâche</div></div>${chev}</a></div>
</div>`;
}

const resFilter = (desk) => `<div class="seg" role="tablist" style="${desk ? 'margin:0 14px 10px' : ''}"><a class="on" href="#">Tout</a><a href="#">Évals</a><a href="#">Duels</a><a href="#">Parties</a><a href="#">Modèles</a></div>`;

function duelDetail() {
  return `
<div class="crumb"><a href="#">Résultats</a>›<span>Professeur contre aléatoire</span><span class="sp"></span><a class="btn sm" href="#">Ajouter une note</a><a class="btn sm" href="#">Exporter</a></div>
<div class="dh">
  <div class="ctx"><span>Duel apparié</span><span>·</span><span>produit par la tâche du même nom sur</span><a href="#">MSI</a><span>à 18:08</span></div>
  <h2>Professeur contre aléatoire</h2>
  <div class="state">${st('ok')}<span><b>A meilleur</b> · p${N}&lt;${N}0,001 sur 60 paires</span></div>
</div>
<div class="cols">
  <div>
    <div class="dsec"><div class="lbl">Paires</div>
      <dl class="kv"><dt>A gagne</dt><dd><b>52</b></dd><dt>B gagne</dt><dd>17</dd><dt>A seul gagne</dt><dd><b>38</b></dd><dt>B seul gagne</dt><dd>3</dd><dt>Paires</dt><dd>60</dd></dl>
    </div>
    <div class="dsec"><div class="lbl">Les deux joueurs</div>
      <div class="rows">
        <a class="row" href="#"><span class="b" style="width:18px">A</span><span class="k">Professeur <span class="g">· Éval professeur</span></span><span class="v"><b style="color:var(--ink)">70${N}%</b> · 45/64</span>${ui('chev', 18)}</a>
        <a class="row" href="#"><span class="b" style="width:18px">B</span><span class="k">Aléatoire <span class="g">· Éval aléatoire</span></span><span class="v">19${N}% · 12/64</span>${ui('chev', 18)}</a>
      </div>
    </div>
  </div>
  <div>
    <div class="dsec"><div class="lbl">Éval professeur par difficulté</div>
      <div class="diffs">
        <span>Easy</span><div class="bar"><i style="width:87.5%"></i></div><span>14/16</span>
        <span>Medium</span><div class="bar"><i style="width:75%"></i></div><span>12/16</span>
        <span>Hard</span><div class="bar"><i style="width:50%"></i></div><span>8/16</span>
        <span>Impossible</span><div class="bar"><i style="width:18.75%"></i></div><span>3/16</span>
      </div>
    </div>
    <div class="dsec"><div class="lbl">Origine</div><dl class="kv"><dt>Tâche</dt><dd><a href="#" style="text-decoration:underline">Professeur contre aléatoire</a></dd><dt>Machine</dt><dd><a href="#" style="text-decoration:underline">MSI</a></dd><dt>Terminée</dt><dd>18:08</dd></dl></div>
  </div>
</div>`;
}

function plusList() {
  const r = (l, v = '') => `<a class="row" href="#"><span class="k">${l}</span>${v ? `<span class="v">${v}</span>` : ''}${ui('chev', 18)}</a>`;
  return `
<header class="top"><h1 class="grow" style="font-size:26px;font-weight:700">Plus</h1>${searchBtn}</header>
<div class="sec-h" style="padding-top:12px"><span>Code et pilotage</span></div>
<div class="rows">${r('Versions du code', `${st('trial')} ea67dc90 en essai`)}${r('Pilotage automatique')}${r('Journaux', 'dernier à 18:08')}</div>
<div class="sec-h"><span>Données et accès</span></div>
<div class="rows">${r('Stockage et publication', `275${N}Ko sur 5${N}Go`)}${r('Accès et jetons')}${r('Diagnostics', 'En direct')}</div>
<div class="sec-h"><span>Atelier</span></div>
<div class="rows">${r('Campagnes')}${r('Calcul')}${r('Suivi du projet')}${r('Studio')}${r('Stratégie')}</div>
<div class="sec-h"><span>Préférences</span></div>
<div class="rows">${r('Thème', 'Système')}${r('Notifications')}${r('Vues enregistrées')}</div>
<div class="rows" style="margin-top:28px"><a class="row" href="#"><span class="k">Se déconnecter</span></a></div>`;
}

function versionsDesk() {
  return `
<div class="master">
  <div class="mh"><h1>Versions du code</h1><div class="meta"><span>1 approuvée · 1 en essai</span></div></div>
  <div class="tree">
    <div class="grp"><a class="node sel" href="#">${st('trial')}<div><div class="nm mono">ea67dc90</div><div class="l2"><b>En essai</b> · 1 machine</div><div class="l3">À approuver ou révoquer</div></div>${chev}</a></div>
    <div class="grp"><a class="node" href="#">${st('ok')}<div><div class="nm mono">d4865a22</div><div class="l2"><b>Approuvée</b> · toutes les machines</div></div>${chev}</a></div>
  </div>
</div>
<main class="detail">
  <div class="crumb"><a href="#">Plus</a>›<a href="#">Versions du code</a>›<span>ea67dc90</span><span class="sp"></span>${moreBtn}</div>
  <div class="dh"><div class="ctx"><span>Version du code</span></div><h2 class="mono" style="font-size:24px">ea67dc90</h2>
  <div class="state">${st('trial')}<span><b>En essai</b> · sur 1 machine</span></div></div>
  <div class="cols">
    <div>
      <div class="dsec"><a class="btn pri" href="#">Approuver ea67dc90</a>
        <div class="confirm" role="alertdialog" aria-label="Approuver ea67dc90">
          <h3>Approuver ea67dc90 ?</h3>
          <p>Toutes les machines l'exécuteront à leur prochaine tâche, à la place de d4865a22.</p>
          <div class="f"><a class="btn pri" href="#">Approuver ea67dc90</a><a class="btn" href="#">Garder</a></div>
        </div>
      </div>
    </div>
    <div>
      <div class="dsec"><div class="lbl">Version</div><dl class="kv"><dt>Empreinte</dt><dd class="mono">ea67dc90</dd><dt>Machines en essai</dt><dd>1</dd><dt>Remplacerait</dt><dd><a href="#" class="mono" style="text-decoration:underline">d4865a22</a></dd></dl></div>
      <div class="dsec" style="border-top:1px solid var(--line);padding-top:12px"><div class="lbl">Zone dangereuse</div><a class="btn" href="#" style="border-style:dashed">Révoquer ea67dc90</a></div>
    </div>
  </div>
</main>`;
}

// ---------- Écrans ----------
const SCREENS = {};
const homeHeadM = (allGood) => `
<div class="verdict">
  <div style="display:flex;align-items:center;gap:8px;padding-top:10px"><h1 style="flex:1">${allGood ? 'Tout tourne' : '2 à traiter'}</h1><span style="margin-right:-12px">${searchBtn}</span></div>
  <div class="meta"><span class="fresh">En direct</span><span>18:10</span><span>·</span><span>4 machines</span><span>·</span><span>1 entraînement en cours</span></div>
</div>`;

SCREENS['m-E1'] = ['Accueil, 2 à traiter', `<div class="m">${homeHeadM(false)}${tree()}${treeFoot()}</div>${tabbar('Accueil')}`];
SCREENS['m-E2'] = ['Éval it5 carte Monde, relancer ailleurs', `<div class="m">${evalDetail({ choose: true })}</div>${tabbar('Accueil')}`];
SCREENS['m-E3'] = ['Entraînement PPO it5', `<div class="m">${trainDetail()}</div>${tabbar('Accueil')}`];
SCREENS['m-E4'] = ['MSI, mise en pause', `<div class="m">${msiFiche({ confirm: true })}</div>${tabbar('Accueil')}`];
SCREENS['m-E5'] = ['Résultats', `<div class="m"><header class="top"><h1 class="grow" style="font-size:26px;font-weight:700">Résultats</h1>${searchBtn}</header>${resFilter(false)}<div style="height:10px"></div>${resultsList()}</div>${tabbar('Résultats')}`];
SCREENS['m-E6'] = ['Plus', `<div class="m">${plusList()}</div>${tabbar('Plus')}`];
SCREENS['m-E7'] = ['Accueil, tout tourne', `<div class="m">${homeHeadM(true)}${tree({ allGood: true })}${treeFoot()}</div>${tabbar('Accueil', 0)}`];

const homeMaster = (sel) => `<div class="master">
  <div class="mh"><h1>2 à traiter</h1><div class="meta"><span>4 machines</span><span>1 entraînement en cours</span><span>3 en file</span></div></div>
  ${tree({ desk: true, sel })}${treeFoot(true)}
</div>`;
SCREENS['d-E1'] = ['Accueil, 2 à traiter', `<div class="d">${rail('Accueil')}${homeMaster('eval')}<main class="detail">${evalDetail({ desk: true })}</main></div>`];
SCREENS['d-E2'] = ['Éval it5 carte Monde, relancer ailleurs', `<div class="d">${rail('Accueil')}${homeMaster('eval')}<main class="detail">${evalDetail({ desk: true, choose: true })}</main></div>`];
SCREENS['d-E3'] = ['Entraînement PPO it5', `<div class="d">${rail('Accueil')}${homeMaster('ppo')}<main class="detail">${trainDetail({ desk: true })}</main></div>`];
SCREENS['d-E4'] = ['MSI', `<div class="d">${rail('Accueil')}${homeMaster('msi')}<main class="detail">${msiFiche({ desk: true, confirm: true })}</main></div>`];
SCREENS['d-E5'] = ['Résultats', `<div class="d">${rail('Résultats')}<div class="master"><div class="mh"><h1>Résultats</h1><div class="meta"><span>6 résultats · 1 échec sans résultat</span></div></div>${resFilter(true)}${resultsList({ desk: true, sel: 'duel' })}</div><main class="detail">${duelDetail()}</main></div>`];
SCREENS['d-E6'] = ['Versions du code', `<div class="d">${rail('Versions du code')}${versionsDesk()}</div>`];

for (const [name, [title, body]] of Object.entries(SCREENS)) {
  fs.writeFileSync(path.join(OUT, name + '.html'), doc(`${title} · concept B`, body, name[0] === 'm' ? 'mob' : 'desk'));
}
console.log('écrit :', Object.keys(SCREENS).join(', '));
