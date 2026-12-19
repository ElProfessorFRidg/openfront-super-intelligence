// Mesures d'audit (mobile 390x844) : cibles tactiles, polices, prose d'aide, HTML échappé, accessibilité.
const { chromium } = require('playwright'); const fs = require('fs');
const U = 'http://127.0.0.1:8791', TOK = 'admin-token-0123456789abcdef';
const PAGES = ['accueil','entrainements','taches','experiences','comparateur','arene','modeles','donnees','machines','journaux','versions','pilotage','campagnes','calcul','suivi','studio','strategie','diagnostics','admin'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch(); const out = { errors: [], pages: {} };
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 1 });
  const p = await ctx.newPage(); p.on('pageerror', e => out.errors.push((e.stack||e.message).slice(0,600)));
  p.on('console', m => { if (m.type()==='error') out.errors.push('console '+m.text().slice(0,300)) });
  await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
  out.chrome = await p.evaluate(() => {
    const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' };
    const m = sel => [...document.querySelectorAll(sel)].filter(vis).map(e => { const r = e.getBoundingClientRect(); return { t: (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 20), w: Math.round(r.width), h: Math.round(r.height), fs: getComputedStyle(e).fontSize } });
    return { tabbar: m('#tabbar a'), header: m('header.top button, header.top .badge'), tabbarLabelFs: getComputedStyle(document.querySelector('#tabbar a span')).fontSize, palVisible: vis(document.getElementById('pal')) };
  });
  for (const pg of PAGES) {
    await p.evaluate(x => { location.hash = '#/' + x }, pg); await sleep(1600);
    const r = await p.evaluate(() => {
      const V = document.getElementById('view'); const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' };
      const ctl = [...V.querySelectorAll('button, a[href], select, input, [role=tab], summary, [data-act]')].filter(vis);
      const small = ctl.filter(e => { const r = e.getBoundingClientRect(); return r.height < 44 || r.width < 24 }).length;
      const tiny = ctl.filter(e => { const r = e.getBoundingClientRect(); return r.height < 24 }).length;
      const hs = ctl.map(e => Math.round(e.getBoundingClientRect().height)).sort((a,b)=>a-b);
      const inputs = [...V.querySelectorAll('input:not([type=checkbox]):not([type=radio]), select, textarea')].filter(vis).map(e => parseFloat(getComputedStyle(e).fontSize));
      // prose d'aide : éléments de texte en couleur secondaire contenant au moins 40 caractères et un espace
      const fg3 = getComputedStyle(document.documentElement).getPropertyValue('--fg3').trim();
      const txtNodes = [...V.querySelectorAll('p, small, .sub, .hint, .muted, .dim, div, span, td')].filter(e => vis(e) && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 0));
      let prose = 0, samples = [];
      for (const e of txtNodes) { const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim(); if (own.length >= 60 && own.split(' ').length >= 8) { prose += own.length; if (samples.length < 4) samples.push(own.slice(0, 140)) } }
      const fsAll = {}; [...V.querySelectorAll('*')].filter(e => vis(e) && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).forEach(e => { const f = getComputedStyle(e).fontSize; fsAll[f] = (fsAll[f] || 0) + 1 });
      const escaped = (V.innerText.match(/<(div|button|svg|span|path)[ >]/g) || []).length;
      const raw = (V.innerText.match(/\b(t_[0-9a-f]{8,}|exp_[0-9a-f]{6,}|w_[0-9a-f]{6,})\b/g) || []).length;
      const nd = (V.innerText.match(/n\/d|inconnu/g) || []).length;
      const unlabeled = [...V.querySelectorAll('input, select, textarea')].filter(e => vis(e) && !e.labels?.length && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).length;
      const iconBtnsNoName = [...V.querySelectorAll('button')].filter(e => vis(e) && !e.innerText.trim() && !e.getAttribute('aria-label') && !e.title).length;
      const headings = [...V.querySelectorAll('h1,h2,h3,h4')].filter(vis).length;
      const cards = [...V.querySelectorAll('.card')].filter(vis).length;
      const tables = [...V.querySelectorAll('table')].filter(vis).map(t => { const w = t.getBoundingClientRect().width, pw = t.parentElement.getBoundingClientRect().width; return Math.round(w) + '/' + Math.round(pw) });
      return { sh: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth, ctl: ctl.length, smallLt44: small, tinyLt24: tiny, medianH: hs[Math.floor(hs.length/2)] || 0, inputsFs: [...new Set(inputs)], prose, samples, fsAll, escaped, rawIds: raw, nd, unlabeled, iconBtnsNoName, headings, cards, tables, txt: V.innerText.length };
    });
    out.pages[pg] = r;
  }
  fs.writeFileSync(__dirname + '/mesures-mobile.json', JSON.stringify(out, null, 1)); await b.close();
  console.log(JSON.stringify(out.errors), JSON.stringify(out.chrome));
  for (const [k, v] of Object.entries(out.pages)) console.log(k, JSON.stringify({ sh: v.sh, sw: v.sw, ctl: v.ctl, lt44: v.smallLt44, lt24: v.tinyLt24, medH: v.medianH, inFs: v.inputsFs, prose: v.prose, esc: v.escaped, ids: v.rawIds, nd: v.nd, unl: v.unlabeled, noname: v.iconBtnsNoName, cards: v.cards, tables: v.tables, txt: v.txt }));
})();
