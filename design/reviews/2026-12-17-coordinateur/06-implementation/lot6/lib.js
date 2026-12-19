// Aides communes des scripts du lot 6
const { chromium } = require('playwright');
const URL0 = process.env.OFSI_URL || 'http://127.0.0.1:8791', ADMIN = 'admin-token-0123456789abcdef', READ = 'read-token-0123456789abcdef';
async function open({ w = 390, h = 844, theme = 'dark', token = ADMIN, mobile = w < 700 } = {}) {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: mobile, hasTouch: mobile, deviceScaleFactor: 1 });
  const p = await ctx.newPage(); const errs = [];
  p.on('pageerror', e => errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !m.text().includes('401')) errs.push('CONSOLE ' + m.text().slice(0, 200)) });
  await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', JSON.stringify(t)) } catch { } }, theme);
  await p.goto(URL0); await p.fill('#tok', token); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await p.waitForTimeout(1200);
  return { b, ctx, p, errs };
}
const api = (p, path, body) => p.evaluate(([path, body]) => fetch(path, { method: body ? 'POST' : 'GET', headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok'), 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined }).then(r => r.json()), [path, body]);
const go = async (p, hash, ms = 1200) => { await p.evaluate(h => { location.hash = h }, hash); await p.waitForTimeout(ms) };
let n = 0, bad = 0; const ok = (name, cond, extra = '') => { n++; if (!cond) bad++; console.log((cond ? 'OK  ' : 'KO  ') + name + (extra ? ' · ' + extra : '')); return cond };
const done = () => console.log(`\n${n - bad}/${n} OK`);
module.exports = { open, api, go, ok, done, URL0, ADMIN, READ };
