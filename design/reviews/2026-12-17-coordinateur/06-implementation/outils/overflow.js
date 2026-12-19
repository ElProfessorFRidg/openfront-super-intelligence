// Débordement réel : largeur de mise en page comparée à la largeur DEMANDÉE (en émulation mobile, innerWidth grandit avec le contenu)
const { chromium } = require('playwright'); const PAGES = (process.argv[2] || '').split(','); const WIDTHS = (process.argv[3] || '390').split(',').map(Number);
(async () => { const b = await chromium.launch(); const bad = [];
  for (const W of WIDTHS) { const ctx = await b.newContext({ viewport: { width: W, height: 844 }, isMobile: true, hasTouch: true }); const p = await ctx.newPage();
    await p.addInitScript(() => { try { localStorage.setItem('ofsi-theme', 'dark') } catch { } });
    await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(900);
    for (const pg of PAGES) { await p.evaluate(x => { location.hash = '#/' + x }, pg); await p.waitForTimeout(1100);
      const r = await p.evaluate(W => { const iw = innerWidth, sw = document.documentElement.scrollWidth; const wide = [...document.querySelectorAll('#view *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > W + 1 && getComputedStyle(e).position !== 'fixed' }).filter(e => { let a = e.parentElement; while (a && a.id !== 'view') { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') return false; a = a.parentElement } return true }).slice(0, 4).map(e => `${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}.${String(e.className).split(' ').slice(0, 2).join('.')} → ${Math.round(e.getBoundingClientRect().right)}`); return { iw, sw, wide } }, W);
      if (r.iw > W + 1 || r.sw > W + 1 || r.wide.length) bad.push(`${W} ${pg}: innerWidth ${r.iw}, scrollWidth ${r.sw} ${r.wide.join(' | ')}`); }
    await ctx.close(); }
  console.log(bad.length ? bad.join('\n') : `aucun débordement (${PAGES.length} pages × ${WIDTHS.join('/')})`); await b.close(); })();
