const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await p.goto('http://127.0.0.1:8791'); await p.fill('#tok', 'admin-token-0123456789abcdef'); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
  for (const r of ['comparateur?t=pareto', 'pilotage']) { await p.evaluate(x => { location.hash = '#/' + x }, r); await p.waitForTimeout(1300);
    const t = await p.evaluate(() => document.getElementById('view').innerText); for (const l of t.split('\n')) if (/\b(t|w|exp)_[0-9a-f]{5,}/.test(l)) console.log(r, l.slice(0, 160)) }
  await b.close() })();
