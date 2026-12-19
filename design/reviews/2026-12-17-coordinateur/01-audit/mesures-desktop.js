// Mesures desktop 1280x800 : erreurs JS par page, nav latérale, journaux, focus clavier.
const { chromium } = require('playwright');
const U = 'http://127.0.0.1:8791', TOK = 'admin-token-0123456789abcdef';
const PAGES = ['accueil','entrainements','taches','experiences','comparateur','arene','modeles','donnees','machines','journaux','versions','pilotage','campagnes','calcul','suivi','studio','strategie','diagnostics','admin'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1280, height: 800 } }); const p = await ctx.newPage();
  let cur = 'login'; p.on('pageerror', e => console.log('ERR@' + cur, (e.stack || e.message).split('\n').slice(0, 3).join(' | ')));
  await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1500);
  console.log('nav', JSON.stringify(await p.evaluate(() => { const s = document.querySelector('.side'), n = document.getElementById('nav'); const a = [...n.querySelectorAll('a')]; const last = a[a.length - 1].getBoundingClientRect(); return { items: a.length, sideH: s.getBoundingClientRect().height, sideScroll: s.scrollHeight, navScroll: n.scrollHeight, navClient: n.clientHeight, lastBottom: last.bottom, itemH: a[0].getBoundingClientRect().height, icons: a.map(x => x.querySelector('svg')?.innerHTML.slice(0, 30)) } })));
  for (const pg of PAGES) { cur = pg; await p.evaluate(x => location.hash = '#/' + x, pg); await sleep(1300) }
  cur = 'journaux'; await p.evaluate(() => location.hash = '#/journaux'); await sleep(1500);
  await p.screenshot({ path: __dirname + '/shots/d-journaux-fold.png' });
  console.log('journaux rows', JSON.stringify(await p.evaluate(() => { const rows = [...document.querySelectorAll('#view tbody tr')]; return { n: rows.length, empty: rows.filter(r => !r.innerText.trim()).length, first: rows.slice(0, 3).map(r => r.innerText.slice(0, 80)) } })));
  // focus clavier : tab 6 fois depuis le haut
  await p.evaluate(() => location.hash = '#/taches'); await sleep(1200); await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab');
  console.log('focus', JSON.stringify(await p.evaluate(() => { const e = document.activeElement; const s = getComputedStyle(e); return { tag: e.tagName, txt: (e.innerText || '').slice(0, 30), outline: s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor, shadow: s.boxShadow } })));
  await p.screenshot({ path: __dirname + '/shots/d-focus-taches.png' });
  await b.close();
})();
