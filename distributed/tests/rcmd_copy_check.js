/* Boutons de copie de la console a distance, dans un vrai Chromium : presse-papiers autorise (contenu exact lu) puis refuse (repli par selection). */
const { chromium } = require('playwright');
const [URL, TOK, WID, SHOT] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(), out = { errors: [] };
  async function open(perm) {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block', ...(perm ? { permissions: ['clipboard-read', 'clipboard-write'] } : {}) });
    await ctx.addInitScript(t => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', 'dark') }, TOK);
    const p = await ctx.newPage(); p.on('pageerror', e => out.errors.push(e.message));
    await p.goto(URL + '/#/machines'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(800);
    await p.evaluate(w => import('/web/js/pages/machines.js').then(m => m.consoleDialog(w)), WID);
    await p.waitForSelector('button[data-copy="both"]'); return { ctx, p };
  }
  let { ctx, p } = await open(true);
  const read = () => p.evaluate(() => navigator.clipboard.readText());
  await p.click('button[data-copy="cmd"] >> nth=0'); out.cmd = await read(); out.cmd_label = await p.textContent('button[data-copy="cmd"] >> nth=0');
  await p.click('button[data-copy="out"] >> nth=1'); out.out = await read();
  await p.click('button[data-copy="both"] >> nth=0'); out.both = await read();
  await p.click('button[data-copy="all"]'); out.all = await read(); out.all_label = await p.textContent('button[data-copy="all"]');
  out.out_disabled = await p.isDisabled('button[data-copy="out"] >> nth=0');
  await p.click('button[data-copy="both"] >> nth=0'); await p.screenshot({ path: SHOT }); await ctx.close();
  ({ ctx, p } = await open(false));                                    // presse-papiers refuse : repli
  await p.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('refuse')) });
  await p.click('button[data-copy="cmd"] >> nth=0'); await p.waitForTimeout(200); out.fallback_label = await p.textContent('button[data-copy="cmd"] >> nth=0');
  await ctx.close(); await b.close(); console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({ fatal: String(e) })); process.exit(1) });
