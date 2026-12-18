// Débordement et cibles tactiles : node verify.js <url> ; 360/390/430 px, sombre et clair, les dix pages du lot 5 (+ onglets de Studio). Liste les éléments qui dépassent hors d'un conteneur à défilement.
const { chromium } = require('playwright'); const U = process.argv[2] || 'http://127.0.0.1:8805', TOK = 'admin-token-0123456789abcdef';
const PAGES = ['versions', 'pilotage', 'journaux', 'admin', 'diagnostics', 'campagnes', 'calcul', 'suivi', 'studio', 'strategie', 'atelier'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch(); const out = { overflow: [], errors: [], small: [], sample: {} };
  for (const w of [360, 390, 430]) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: 800 }, isMobile: true, hasTouch: true, colorScheme: theme }); const p = await ctx.newPage();
    p.on('pageerror', e => out.errors.push(`${w}/${theme} ${e.message}`)); p.on('console', m => { if (m.type() === 'error') out.errors.push(`${w}/${theme} console ${m.text().slice(0, 140)}`) });
    await p.addInitScript(t => localStorage.setItem('ofsi-theme', t), theme); await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(1000);
    for (const pg of PAGES) {
      const views = pg === 'studio' ? ['registre', 'lignage', 'actions', 'pipelines', 'donnees', 'export'] : pg === 'admin' ? ['tokens', 'storage', 'attention', 'experiments'] : [''];
      for (const v of views) {
        await p.evaluate(x => location.hash = '#/' + x, pg); await sleep(1200);
        if (pg === 'studio') { await p.click(`[data-tab=${v}]`).catch(() => { }); await sleep(900) } if (pg === 'admin') { await p.click(`#at [data-t=${v}]`); await sleep(900) }
        const r = await p.evaluate(() => {
          const iw = innerWidth, bad = [], small = [];
          const scrolls = el => { for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) { const o = getComputedStyle(e).overflowX; if ((o === 'auto' || o === 'scroll' || o === 'hidden') && e.scrollWidth <= e.clientWidth + 1 || o === 'auto' || o === 'scroll') return true } return false };
          document.querySelectorAll('#view *').forEach(el => { const rc = el.getBoundingClientRect(); if (rc.width && rc.right > iw + 1 && !scrolls(el)) bad.push(el.tagName + (el.id ? '#' + el.id : '') + '.' + String(el.className).split(' ')[0] + ' ' + Math.round(rc.right)) });
          document.querySelectorAll('#view button, #view a.btn, #view select, #view input:not([type=checkbox]):not([type=radio]), #view .seg a').forEach(el => { const rc = el.getBoundingClientRect(), cs = getComputedStyle(el); if (rc.width && cs.visibility !== 'hidden' && rc.height < 43.5 && !el.closest('[hidden]') && !el.classList.contains('sr')) small.push(el.tagName + (el.id ? '#' + el.id : '') + '.' + String(el.className).split(' ')[0] + ' ' + Math.round(rc.height) + ' « ' + (el.innerText || el.getAttribute('aria-label') || '').slice(0, 20) + ' »') });
          return { sw: document.documentElement.scrollWidth, iw, bad: [...new Set(bad)].slice(0, 6), small: [...new Set(small)].slice(0, 8) };
        });
        const key = `${w}/${theme}/${pg}${v ? ':' + v : ''}`;
        if (r.sw > r.iw + 1 || r.bad.length) out.overflow.push(`${key}: scrollWidth ${r.sw} > ${r.iw} ${r.bad.join(' | ')}`);
        if (r.small.length) out.small.push(`${key}: ${r.small.join(' | ')}`);
        out.sample[key] = r.sw;
      }
    }
    await ctx.close();
  }
  console.log(JSON.stringify({ overflow: out.overflow, small: out.small.slice(0, 40), errors: out.errors }, null, 1)); await b.close();
})();
