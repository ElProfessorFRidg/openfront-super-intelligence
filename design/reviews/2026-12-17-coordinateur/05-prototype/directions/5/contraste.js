// Contraste mesuré sur le rendu : pour chaque nœud texte visible, sa couleur calculée contre la couleur
// de fond la plus fréquente sous sa boîte dans la capture (donc verre, ambiance et grain compris).
// Seuil 4,5:1 (3:1 pour le grand texte : 24 px, ou 18,66 px en gras). Usage : node contraste.js
const { chromium } = require('playwright'); const path = require('path');
const base = 'file://' + path.join(__dirname, 'index.html');
const W = 390, H = 844;
const VIEWS = ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions', 'pilotage', 'journaux', 'stockage', 'acces', 'diagnostics', 'atelier', 'preferences', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'connexion'];
const cases = [];
for (const t of ['clair', 'sombre']) {
  for (const v of VIEWS) cases.push([v, 'theme=' + t + '#' + v, 0, null]);
  cases.push(['défilé', 'theme=' + t, 600, null]);
  for (const [n, f] of [['entraînement', 'NC.openDetail("ppo")'], ['tâche', 'NC.openDetail("eval")'], ['tâche réussie', 'NC.openDetail("prof")'], ['tâche en file', 'NC.openDetail("lot1")'],
    ['machine', 'NC.openDetail("m:msi","perf")'], ['formulaire', 'NC.openLayer({k:"newtask"})'], ['approbation', 'NC.openLayer({k:"approve"})'], ['ailleurs', 'NC.openLayer({k:"ailleurs"})'],
    ['replay', 'NC.openLayer({k:"replay",id:1})'], ['recherche', 'NC.openLayer({k:"search"})'], ['créer', 'NC.openLayer({k:"creer"})'], ['compte', 'NC.openLayer({k:"compte"})'], ['moteur', 'NC.openDetail("m:cloud")'], ['menu machine', 'NC.openLayer({k:"more",id:"m:msi"})'], ['installation', 'NC.startInstall("cloud");NC.openLayer({k:"install",id:"cloud"})'], ['expérience', 'NC.openDetail("x:it5")'], ['console', 'NC.openLayer({k:"console",id:"msi"})'], ['raccourcis', 'NC.openLayer({k:"keys"})']]) cases.push([n, 'theme=' + t, 0, f]);
  for (const e of ['calme', 'erreur', 'horsligne', 'lecture', 'ancien']) cases.push(['état ' + e, 'theme=' + t + '&etat=' + e, 0, null]);
  for (const v of ['accueil', 'taches', 'machines', 'resultats', 'plus', 'versions']) cases.push(['pc ' + v, 'theme=' + t + '#' + v, 0, 'PC']);
}
const lum = (c) => { const f = (v) => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
(async () => {
  const b = await chromium.launch(); let n = 0, min = 99, minAt = ''; const bad = [];
  for (const [name, qs, y, act] of cases) {
    const pc = act === 'PC';
    const p = await b.newPage({ viewport: pc ? { width: 1280, height: 800 } : { width: W, height: H } });
    await p.goto(base + '?' + qs.replace('#', '#')); await p.addStyleTag({ content: ':root{--font:"Liberation Sans",Arial,sans-serif}' });
    if (act && !pc) { await p.evaluate(act); await p.waitForTimeout(450); }
    if (y) await p.evaluate((v) => scrollTo(0, v), y);
    await p.waitForTimeout(700);
    const items = await p.evaluate(() => {
      const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) {
        const t = w.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement;
        if (el.closest('[aria-disabled="true"], :disabled')) continue; // inactif : hors critère WCAG
        const r = document.createRange(); r.selectNodeContents(t); const bb = r.getBoundingClientRect();
        if (bb.width < 3 || bb.bottom <= 0 || bb.top >= innerHeight || bb.right > innerWidth) continue;
        const hit = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2);
        if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) continue;
        const cs = getComputedStyle(el); if (+cs.opacity === 0) continue;
        let op = 1; for (let e = el; e; e = e.parentElement) op *= +getComputedStyle(e).opacity;
        const c = cs.color.match(/[\d.]+/g).map(Number);
        out.push({ t: t.textContent.trim().slice(0, 26), x: bb.left, y: bb.top, w: bb.width, h: bb.height, c, op, fs: parseFloat(cs.fontSize), fw: +cs.fontWeight });
      }
      return out;
    });
    const png = await p.screenshot(); const vw = pc ? 1280 : W, vh = pc ? 800 : H;
    const res = await p.evaluate(async ({ src, items, vw, vh }) => {
      const im = new Image(); im.src = src; await im.decode(); const cv = document.createElement('canvas'); cv.width = vw; cv.height = vh;
      const g = cv.getContext('2d'); g.drawImage(im, 0, 0); const d = g.getImageData(0, 0, vw, vh).data;
      return items.map((it) => { const cnt = new Map(); let best = null, bn = 0;
        for (let yy = Math.max(0, Math.floor(it.y)); yy < Math.min(vh, it.y + it.h); yy++) for (let xx = Math.max(0, Math.floor(it.x)); xx < Math.min(vw, it.x + it.w); xx++) {
          const i = (yy * vw + xx) * 4; if (Math.abs(d[i] - it.c[0]) + Math.abs(d[i + 1] - it.c[1]) + Math.abs(d[i + 2] - it.c[2]) < 40) continue;
          const k = (d[i] >> 3) + ',' + (d[i + 1] >> 3) + ',' + (d[i + 2] >> 3); const v = (cnt.get(k) || 0) + 1; cnt.set(k, v); if (v > bn) { bn = v; best = [d[i], d[i + 1], d[i + 2]]; } }
        return { ...it, bg: best }; });
    }, { src: 'data:image/png;base64,' + png.toString('base64'), items, vw, vh });
    for (const r of res) {
      if (!r.bg) continue; const a = (r.c.length > 3 ? r.c[3] : 1) * r.op;
      const fg = r.c.slice(0, 3).map((v, i) => v * a + r.bg[i] * (1 - a)); const cr = ratio(fg, r.bg); n++;
      if (cr < min) { min = cr; minAt = `${name}/${qs} « ${r.t} »`; }
      const large = r.fs >= 24 || (r.fs >= 18.66 && r.fw >= 700);
      if (cr < (large ? 3 : 4.5)) bad.push(`${name}/${qs} « ${r.t} » ${cr.toFixed(2)}:1`);
    }
    await p.close();
  }
  console.log(`${n} textes mesurés sur ${cases.length} écrans, minimum ${min.toFixed(2)}:1 (${minAt})`);
  console.log(bad.length ? 'SOUS LE SEUIL :\n' + bad.join('\n') : 'aucun texte sous le seuil');
  await b.close();
})();
