// Planche-contact : node sheet.js <dossier> <motif regex> <sortie.png> [colonnes] [largeur vignette]
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
const [dir, re, out, cols = 3, tw = 620] = process.argv.slice(2);
(async () => {
  const files = process.env.LIST ? JSON.parse(fs.readFileSync(process.env.LIST)) : fs.readdirSync(dir).filter(f => new RegExp(re).test(f)).sort();
  const html = `<body style="margin:0;background:#888;font:13px sans-serif"><div style="display:grid;grid-template-columns:repeat(${cols},${tw}px);gap:10px;padding:10px">` + files.map(f => `<figure style="margin:0;background:#fff"><figcaption style="padding:3px 6px">${f}</figcaption><img src="file://${path.resolve(dir, f)}" style="width:${tw}px;display:block"></figure>`).join('') + '</div>';
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: cols * (+tw + 10) + 10, height: 800 } }); const tmp = out + '.html'; fs.writeFileSync(tmp, html); await p.goto('file://' + path.resolve(tmp)); await p.waitForLoadState('networkidle'); fs.unlinkSync(tmp); await p.screenshot({ path: out, fullPage: true }); await b.close(); console.log(out, files.length);
})();
