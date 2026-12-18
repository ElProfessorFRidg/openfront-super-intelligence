const { chromium } = require('playwright'); const { execSync } = require('child_process');
const ROOT = '/home/user/openfront-super-intelligence', ADMIN = 'admin-token-0123456789abcdef', READ = 'read-token-0123456789abcdef';
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function fresh(port, script = 'design/reviews/2026-12-17-coordinateur/00-baseline/seed_server.py') {
  try { execSync(`pkill -f "seed_server.py ${port}"`) } catch { } try { execSync(`pkill -f "seed_engine.py ${port}"`) } catch { } await sleep(500);
  execSync(`cd ${ROOT} && (nohup python3 ${script} ${port} > /dev/null 2>&1 &)`);
  for (let i = 0; i < 60; i++) { try { execSync(`curl -sf http://127.0.0.1:${port}/healthz`); return } catch { await sleep(300) } } throw new Error('serveur ' + port) }
class Sess {
  constructor(b, port) { this.b = b; this.port = port; this.U = 'http://127.0.0.1:' + port; this.errs = []; this.fails = [] }
  async open({ w = 390, h = 844, theme = 'dark', token = ADMIN, land = true, route = null } = {}) {
    const ctx = this.ctx = await this.b.newContext({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 }); const p = this.p = await ctx.newPage();
    p.on('pageerror', e => this.errs.push('PAGEERR ' + e.message)); p.on('console', m => { if (['error', 'warning'].includes(m.type())) this.errs.push(m.type() + ' ' + m.text().slice(0, 200)) });
    p.on('requestfailed', r => this.fails.push('REQFAIL ' + r.url())); p.on('response', r => { if (r.status() >= 400) this.fails.push(r.status() + ' ' + r.url()) });
    if (theme) await p.addInitScript(t => { if (!sessionStorage.getItem('__t')) { sessionStorage.setItem('__t', 1); try { localStorage.setItem('ofsi-theme', t) } catch { } } }, theme);
    await p.goto(this.U); await p.fill('#tok', token); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])');
    if (route) await p.evaluate(r => { location.hash = r }, route);
    if (land) { await p.waitForSelector('.verdict', { timeout: 9000 }).catch(() => { }); await sleep(1500) } return p }
  api(path, body) { return this.p.evaluate(([path, body]) => fetch(path, { method: body ? 'POST' : 'GET', headers: { Authorization: 'Bearer ' + sessionStorage.getItem('ofsi_tok'), 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined }).then(r => r.json()), [path, body]) }
  async vN() { const p = this.p; return (await p.locator('.verdict .n').count()) ? +(await p.innerText('.verdict .n')) : 0 }
  badges() { return this.p.evaluate(() => [...document.querySelectorAll('#tabbar [data-n=accueil], #nav [data-n=accueil]')].map(e => e.innerText.replace(/\s+/g, ' ').trim())) }
  go(h, ms = 1300) { return this.p.evaluate(x => { location.hash = x }, h).then(() => sleep(ms)) }
  cardTitles() { return this.p.locator('.todo').evaluateAll(es => es.map(e => e.innerText.replace(/\s+/g, ' ').slice(0, 90))) }
  txt(sel) { return this.p.locator(sel).first().innerText().then(t => t.replace(/\s+/g, ' ')) }
}
module.exports = { chromium, execSync, ROOT, ADMIN, READ, sleep, fresh, Sess };
const dbpath = port => { const pid = execSync(`pgrep -f "seed_server.py ${port}" | head -1`).toString().trim(); const l = execSync(`ls -l /proc/${pid}/fd 2>/dev/null | grep coordinator.sqlite3 | head -1`).toString(); return l.match(/-> (\S+coordinator\.sqlite3)/)[1] };
const sqlpy = (port, code) => { const f = dbpath(port); const src = `import sqlite3,time,json\nc=sqlite3.connect(${JSON.stringify(f)},timeout=10)\nc.execute("PRAGMA busy_timeout=10000")\nnow=time.time()\n${code}\nc.commit()\n`; return execSync('python3 -I -', { input: src }).toString() };
module.exports.dbpath = dbpath; module.exports.sqlpy = sqlpy;
