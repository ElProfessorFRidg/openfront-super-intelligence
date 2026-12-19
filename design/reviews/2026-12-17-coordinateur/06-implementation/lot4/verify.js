// Balayage : 360/390/430 × 2 thèmes × toutes les vues du lot : débordement, cibles < 44 px, champs < 16 px, erreurs console
const { chromium } = require('playwright'); const U = 'http://127.0.0.1:8804', TOK = 'admin-token-0123456789abcdef'; const sleep = ms => new Promise(r => setTimeout(r, ms));
const VIEWS = ['#/comparateur?t=evals', '#/comparateur?t=paired', '#/comparateur?t=league', '#/comparateur?t=curves', '#/comparateur?t=notes', '#/comparateur?t=pareto', '#/comparateur?t=games', '#/arene', '#/arene#replay', '#/modeles', '#/donnees'];
(async () => {
  const b = await chromium.launch(); const rep = { overflow: [], small: [], fonts: [], errors: [], n: 0 };
  for (const w of [360, 390, 430]) for (const theme of ['dark', 'light']) {
    const ctx = await b.newContext({ viewport: { width: w, height: 800 }, isMobile: true, hasTouch: true, colorScheme: theme }); const p = await ctx.newPage();
    p.on('pageerror', e => rep.errors.push(`${w}/${theme} ${e.message}`)); p.on('console', m => { if (m.type() === 'error' && !/status of 400/.test(m.text())) rep.errors.push(`${w}/${theme} ${m.text().slice(0, 140)}`) });
    await p.addInitScript(t => { try { localStorage.setItem('ofsi-theme', t) } catch { } }, theme);
    await p.goto(U); await p.fill('#tok', TOK); await p.click('#lf button[type=submit]'); await p.waitForSelector('#app:not([hidden])'); await sleep(700);
    for (const v of VIEWS) {
      await p.evaluate(x => location.hash = x.split('#', 2).slice(0, 2).join('#').replace(/#replay$/, ''), v.replace('#replay', '')); if (v.endsWith('#replay')) { await sleep(900); const o = await p.locator('#at option', { hasText: 'Replay A/B' }).getAttribute('value'); await p.selectOption('#at', o); await p.waitForSelector('canvas.rpc'); } await sleep(1500); rep.n++;
      const r = await p.evaluate(() => {
        const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && !e.closest('[hidden]') && !e.closest('.rs-ct') && !e.closest('#tabbar,#subnav,header,.top,.cbar,.rail') };
        const small = [...document.querySelectorAll('#view button, #view a.btn, #view select, #view input:not([type=checkbox]):not([type=range]), #view summary, #view .rs-chip')].filter(vis).filter(e => e.getBoundingClientRect().height < 43.5).map(e => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().height));
        const fonts = [...document.querySelectorAll('#view input, #view select, #view textarea')].filter(vis).filter(e => parseFloat(getComputedStyle(e).fontSize) < 16).map(e => e.id || e.tagName);
        return { sw: document.documentElement.scrollWidth, iw: innerWidth, small, fonts };
      });
      if (r.sw > r.iw) rep.overflow.push(`${w}/${theme} ${v}: ${r.sw}>${r.iw}`); if (r.small.length) rep.small.push(`${w}/${theme} ${v}: ${r.small.join(',')}`); if (r.fonts.length) rep.fonts.push(`${w}/${theme} ${v}: ${r.fonts.join(',')}`);
    }
    await ctx.close();
  }
  console.log(JSON.stringify(rep, null, 1)); await b.close();
})();
