// node ev.js <w> <h> <hash> "<js évalué dans la page>"
const { chromium } = require('playwright'); const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => { const [w, h, hash, js] = [+process.argv[2], +process.argv[3], process.argv[4], process.argv[5]];
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 });
  await ctx.addInitScript(t => { sessionStorage.setItem('ofsi_tok', t); localStorage.setItem('ofsi-theme', '"dark"') }, 'admin-token-0123456789abcdef');
  const p = await ctx.newPage(); await p.goto('http://127.0.0.1:8803/' + hash); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
  console.log(JSON.stringify(await p.evaluate(js), null, 1)); await b.close(); })();
