// Captures + contraste mesuré sur le rendu réel de l'application. node contraste.js <thème> <largeur> [mobile]
// Pour chaque texte visible : couleur calculée contre la couleur de fond la plus fréquente sous sa boîte dans la capture. Seuil 4,5:1 (3:1 : 24 px, ou 18,66 px en gras).
const { chromium } = require('playwright'); const fs = require('fs');
const THEME = process.argv[2] || 'light', W = +(process.argv[3] || 390), H = W < 700 ? 844 : W < 1000 ? 1024 : 800, MOB = W < 700;
const routes = (process.argv[4] || 'accueil,taches,entrainements,experiences,comparateur?t=evals,comparateur?t=paired,comparateur?t=league,comparateur?t=curves,comparateur?t=notes,comparateur?t=pareto,comparateur?t=games,arene,modeles,donnees,machines,journaux,versions,pilotage,diagnostics,admin,admin?s=storage,plus,atelier,preferences,campagnes,calcul,suivi,studio,strategie').split(',');
const lum = c => { const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
(async () => { const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: W, height: H }, isMobile: MOB, hasTouch: MOB }); const p = await ctx.newPage();
  await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', JSON.stringify(t)) } catch { } }, THEME);
  await p.goto(process.env.OFSI_URL || 'http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1500);
  let n = 0, min = 99, minAt = ''; const bad = [];
  for (const r of routes) { await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1500); await p.evaluate(y => scrollTo(0, y), +(process.env.SCROLL || 0)); await p.waitForTimeout(300);
    const name = r.replace(/[?=&]/g, '-'); const png = await p.screenshot({ path: `shots/${THEME}-${W}-${name}.png` });
    const items = await p.evaluate(() => { const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const t = w.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement; if (!el || el.closest('script,style,svg,[aria-disabled="true"],:disabled')) continue;
        const rg = document.createRange(); rg.selectNodeContents(t); const bb = rg.getBoundingClientRect(); if (bb.width < 3 || bb.bottom <= 0 || bb.top >= innerHeight || bb.right > innerWidth) continue;
        const hit = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2); if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) continue;
        const cs = getComputedStyle(el); if (+cs.opacity === 0 || cs.visibility === 'hidden') continue; let op = 1; for (let e = el; e; e = e.parentElement) op *= +getComputedStyle(e).opacity;
        const c = cs.color.match(/[\d.]+/g).map(Number); out.push({ t: t.textContent.trim().slice(0, 28), x: bb.left, y: bb.top, w: bb.width, h: bb.height, c, op, fs: parseFloat(cs.fontSize), fw: +cs.fontWeight }) }
      return out });
    const vw = W, vh = H;
    const res = await p.evaluate(async ({ src, items, vw, vh }) => { const im = new Image(); im.src = src; await im.decode(); const cv = document.createElement('canvas'); cv.width = im.width; cv.height = im.height; const sc = im.width / vw;
      const g = cv.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, im.width, im.height).data;
      return items.map(it => { const cnt = new Map(); let best = null, bn = 0;
        for (let yy = Math.max(0, Math.floor(it.y * sc)); yy < Math.min(im.height, (it.y + it.h) * sc); yy++) for (let xx = Math.max(0, Math.floor(it.x * sc)); xx < Math.min(im.width, (it.x + it.w) * sc); xx++) { const i = (yy * im.width + xx) * 4;
          if (Math.abs(d[i] - it.c[0]) + Math.abs(d[i + 1] - it.c[1]) + Math.abs(d[i + 2] - it.c[2]) < 40) continue; const k = (d[i] >> 3) + ',' + (d[i + 1] >> 3) + ',' + (d[i + 2] >> 3); const v = (cnt.get(k) || 0) + 1; cnt.set(k, v); if (v > bn) { bn = v; best = [d[i], d[i + 1], d[i + 2]] } }
        return { ...it, bg: best } }) }, { src: 'data:image/png;base64,' + png.toString('base64'), items, vw, vh });
    for (const it of res) { if (!it.bg) continue; const a = (it.c.length > 3 ? it.c[3] : 1) * it.op; const fg = it.c.slice(0, 3).map((v, i) => v * a + it.bg[i] * (1 - a)); const cr = ratio(fg, it.bg); n++;
      if (cr < min) { min = cr; minAt = `${r} « ${it.t} »` } const large = it.fs >= 24 || (it.fs >= 18.66 && it.fw >= 700); if (cr < (large ? 3 : 4.5)) bad.push(`${r} « ${it.t} » ${cr.toFixed(2)}:1 (${it.fs}px)`) } }
  console.log(`${THEME} ${W} px : ${n} textes mesurés sur ${routes.length} écrans, minimum ${min.toFixed(2)}:1 (${minAt})`); console.log(bad.length ? 'SOUS LE SEUIL (' + bad.length + ') :\n' + bad.join('\n') : 'aucun texte sous le seuil'); await b.close() })();
