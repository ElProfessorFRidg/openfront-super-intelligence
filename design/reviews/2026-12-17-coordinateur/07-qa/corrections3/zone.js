// Zone de toucher RÉELLE (pas le rectangle du texte) : on sonde elementFromPoint au-dessus et au-dessous du centre.
const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); const p = await ctx.newPage();
  await p.addInitScript(() => localStorage.setItem('ofsi-theme', 'dark')); await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1500);
  for (const [r, sel] of [['accueil', '.c-title'], ['journaux', '.mo-open'], ['journaux', '.mo-ln'], ['campagnes', 'input[type=checkbox]'], ['strategie', 'input[type=checkbox]'], ['donnees', '#view td a'], ['comparateur?t=evals', '#view .rs-evh a']]) {
    await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1400);
    const res = await p.evaluate(sel => [...document.querySelectorAll(sel)].slice(0, 12).map(e => { e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(), cx = Math.min(r.left + Math.min(r.width / 2, 20), innerWidth - 2), cy = r.top + r.height / 2; const hit = (x, y) => { const t = document.elementFromPoint(x, y); return !!t && (t === e || e.contains(t) || t.contains(e) && (t.tagName === 'LABEL') || t.closest('label')?.contains(e)) }; let up = 0, dn = 0; while (up < 40 && hit(cx, cy - up - 1)) up++; while (dn < 40 && hit(cx, cy + dn + 1)) dn++; return up + dn + 1 }), sel);
    console.log(`${r} ${sel} : ${res.length} sondés, hauteur réelle min ${Math.min(...res)} px, max ${Math.max(...res)} px`); }
  await b.close(); })();
