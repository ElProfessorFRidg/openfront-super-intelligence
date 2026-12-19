// Contraste mesuré sur le rendu réel : pour chaque élément texte visible, couleur du texte calculée
// contre la couleur de fond dominante des pixels de sa boîte dans la capture. node contraste.js
const { chromium } = require('playwright'); const path = require('path');
const base = 'file://' + path.join(__dirname, 'index.html');
const cases = [['accueil', 'clair', 390, 844, 0], ['accueil', 'sombre', 390, 844, 0], ['accueil', 'clair', 390, 844, 560], ['accueil', 'sombre', 390, 844, 560], ['accueil', 'clair', 390, 844, 1200], ['tache', 'clair', 390, 844, 0], ['tache', 'sombre', 390, 844, 0], ['machines', 'clair', 390, 844, 0], ['machines', 'clair', 390, 844, 900], ['creer', 'clair', 390, 844, 0], ['creer', 'sombre', 390, 844, 0], ['pc', 'clair', 1280, 800, 0], ['pc', 'sombre', 1280, 800, 0], ['accueil&etat=calme', 'clair', 390, 844, 0]];
const L = c => { const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
const CR = (a, b) => { const x = L(a), y = L(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
(async () => {
  const b = await chromium.launch(); const bad = []; let n = 0, min = 99;
  for (const [e, t, w, h, y] of cases) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    await p.goto(`${base}?ecran=${e}&theme=${t}`); if (y) await p.evaluate(v => scrollTo(0, v), y); await p.waitForTimeout(400);
    const items = await p.evaluate(() => {
      const out = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const tn = walker.currentNode; if (!tn.textContent.trim()) continue; const el = tn.parentElement;
        const r = document.createRange(); r.selectNodeContents(tn); const bb = r.getBoundingClientRect();
        if (bb.width < 4 || bb.bottom < 0 || bb.top > innerHeight || bb.right > innerWidth) continue;
        const top = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2);
        if (!top || !(top === el || el.contains(top) || top.contains(el))) continue; // masqué par un calque
        const cs = getComputedStyle(el); let m = cs.color.match(/[\d.]+/g).map(Number); if (cs.color.startsWith('color(')) m = [m[0] * 255, m[1] * 255, m[2] * 255, m.length > 3 ? m[3] : 1];
        out.push({ t: tn.textContent.trim().slice(0, 28), x: bb.left, y: bb.top, w: bb.width, h: bb.height, c: m, fs: parseFloat(cs.fontSize), fw: +cs.fontWeight });
      }
      return out;
    });
    const png = await p.screenshot(); const img = await b.newPage();
    await img.setContent('<canvas id=c></canvas>');
    const res = await img.evaluate(async ({ src, items, w, h }) => {
      const im = new Image(); im.src = src; await im.decode(); const c = document.getElementById('c'); c.width = w; c.height = h;
      const g = c.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, w, h).data;
      return items.map(it => { const cnt = {}; let best = null, bn = 0;
        for (let yy = Math.max(0, Math.floor(it.y)); yy < Math.min(h, it.y + it.h); yy++) for (let xx = Math.max(0, Math.floor(it.x)); xx < Math.min(w, it.x + it.w); xx++) {
          const i = (yy * w + xx) * 4; if (Math.abs(d[i] - it.c[0]) + Math.abs(d[i + 1] - it.c[1]) + Math.abs(d[i + 2] - it.c[2]) < 24) continue; const k = (d[i] >> 2) + ',' + (d[i + 1] >> 2) + ',' + (d[i + 2] >> 2); cnt[k] = (cnt[k] || 0) + 1; if (cnt[k] > bn) { bn = cnt[k]; best = [d[i], d[i + 1], d[i + 2]]; } }
        return { ...it, bg: best }; });
    }, { src: 'data:image/png;base64,' + png.toString('base64'), items, w, h });
    await img.close(); await p.close();
    for (const r of res) { if (!r.bg) continue; const fg = r.c.length > 3 && r.c[3] < 1 ? r.c.slice(0, 3).map((v, i) => v * r.c[3] + r.bg[i] * (1 - r.c[3])) : r.c.slice(0, 3); const cr = CR(fg, r.bg); n++; min = Math.min(min, cr); const large = r.fs >= 24 || (r.fs >= 18.66 && r.fw >= 700); if (cr < (large ? 3 : 4.5)) bad.push(`${e}/${t}/${y} « ${r.t} » ${cr.toFixed(2)}`); }
  }
  console.log(`${n} textes mesurés, minimum ${min.toFixed(2)}:1`); console.log(bad.length ? bad.join('\n') : 'aucun texte sous le seuil'); await b.close();
})();
