// Balayage : toutes routes × viewports × thèmes. node sweep.js <thème> <largeur>
const { chromium } = require('playwright'); const fs = require('fs');
const THEME = process.argv[2] || 'dark', W = +(process.argv[3] || 390), H = ({360:780,390:844,768:1024,1280:800})[W], MOB = W < 700;
const ROUTES = (process.env.ROUTES || 'accueil,taches,entrainements,experiences,machines,comparateur,comparateur?t=evals,comparateur?t=paired,comparateur?t=league,comparateur?t=curves,comparateur?t=notes,comparateur?t=pareto,comparateur?t=games,arene,modeles,donnees,versions,pilotage,journaux,admin,admin?s=storage,diagnostics,atelier,campagnes,calcul,suivi,studio,studio?t=a,strategie,plus,preferences,resultats,resultats?t=evals').split(',');
(async () => { const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: MOB, hasTouch: MOB });
  const p = await ctx.newPage(); const errs = [], fails = [];
  p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (['error','warning'].includes(m.type())) errs.push(m.type() + ' ' + m.text().slice(0, 160)) });
  p.on('requestfailed', r => fails.push('REQFAIL ' + r.url())); p.on('response', r => { if (r.status() >= 400) fails.push(r.status() + ' ' + r.url()) });
  await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, THEME);
  await p.goto('http://127.0.0.1:8791'); await p.waitForSelector('#tok'); await p.screenshot({ path: `shots/${THEME}-${W}-connexion.png` });
  await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1500);
  const out = [];
  for (const r of ROUTES) { errs.length = 0; fails.length = 0; await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1500);
    const name = r.replace(/[?=&]/g, '-'); await p.screenshot({ path: `shots/${THEME}-${W}-${name}.png` });
    const m = await p.evaluate(W => {
      const sw = document.documentElement.scrollWidth, bsw = document.body.scrollWidth;
      const wide = [...document.querySelectorAll('#view *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > W + 1 && getComputedStyle(e).position !== 'fixed' }).filter(e => { let a = e.parentElement; while (a && a.id !== 'view') { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return false; a = a.parentElement } return true }).slice(0, 4).map(e => `${e.tagName.toLowerCase()}.${String(e.className).split(' ')[0]}→${Math.round(e.getBoundingClientRect().right)}`);
      const vis = e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' };
      const clipped = [...document.querySelectorAll('#view *, header *, nav *')].filter(e => vis(e) && e.children.length === 0 && e.textContent.trim() && e.scrollWidth > e.clientWidth + 1 && ['hidden','clip'].includes(getComputedStyle(e).overflowX) && getComputedStyle(e).textOverflow !== 'ellipsis').slice(0, 5).map(e => (e.className || e.tagName) + ':' + e.textContent.trim().slice(0, 30));
      const ell = [...document.querySelectorAll('#view *')].filter(e => vis(e) && e.children.length === 0 && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).textOverflow === 'ellipsis').slice(0, 6).map(e => e.textContent.trim().slice(0, 40));
      const tgt = [...document.querySelectorAll('a[href], button, [role=button], [role=tab], [role=radio], [role=switch], input:not([type=hidden]), select, summary, [data-act], [tabindex="0"]')].filter(e => vis(e) && !e.closest('[hidden]') && !e.disabled).filter(e => { const r = e.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight * 3 }).map(e => { const r = e.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height), t: (e.getAttribute('aria-label') || e.textContent || e.className).trim().slice(0, 25), c: String(e.className).split(' ')[0], tag: e.tagName } }).filter(x => (x.h < 44 || x.w < 44));
      const inputs = [...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), select, textarea')].filter(vis).map(e => ({ id: e.id || e.name || e.className, fs: parseFloat(getComputedStyle(e).fontSize) })).filter(x => x.fs < 16);
      const blur = [...document.querySelectorAll('body *')].filter(e => { const cs = getComputedStyle(e); const f = cs.backdropFilter || cs.webkitBackdropFilter; if (!f || f === 'none') return false; const r = e.getBoundingClientRect(); return vis(e) && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth }).map(e => e.className || e.tagName);
      const txt = document.getElementById('view').innerText;
      return { sw, bsw, wide, clipped, ell, tgt, inputs, blur, h1: (document.querySelector('h1,.pg-title')||{}).textContent, txtlen: txt.length, scrollH: document.documentElement.scrollHeight } }, W);
    out.push({ route: r, ...m, errs: [...errs], fails: [...fails] }); }
  fs.writeFileSync(`mesures/${THEME}-${W}.json`, JSON.stringify(out, null, 1)); console.log('ok', THEME, W, out.length); await b.close(); })();
