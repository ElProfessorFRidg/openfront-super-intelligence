// Captures du concept B. Usage : node build.js && node capture.js
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const DIR = __dirname;
const SHOTS = path.join(DIR, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  const report = [];
  const run = async (prefix, vp, dsf, list, mobile) => {
    const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: dsf, isMobile: mobile, hasTouch: mobile });
    const page = await ctx.newPage();
    const errs = [];
    page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    page.on('pageerror', e => errs.push(String(e)));
    for (const n of list) {
      const f = `${prefix}-${n}`;
      await page.goto('file://' + path.join(DIR, f + '.html'));
      const m = await page.evaluate((mobile) => {
        const r = { sw: document.documentElement.scrollWidth, iw: innerWidth, h: document.documentElement.scrollHeight, small: [] };
        if (mobile) {
          for (const el of document.querySelectorAll('a,button,label.opt')) {
            const b = el.getBoundingClientRect();
            if (b.width === 0) continue;
            // les liens dans le texte (fil de contexte) sont doublés par une ligne tappable ailleurs : on les note quand même
            if (b.height < 44 || b.width < 44) r.small.push(`${el.className || el.tagName}:${(el.textContent || '').trim().slice(0, 24)} ${Math.round(b.width)}x${Math.round(b.height)}`);
          }
          const todo = document.querySelector('.node.todo');
          r.firstTodoBottom = todo ? Math.round(todo.getBoundingClientRect().bottom) : null;
          const v = document.querySelector('.verdict');
          r.verdictBottom = v ? Math.round(v.getBoundingClientRect().bottom) : null;
        }
        return r;
      }, mobile);
      if (mobile) await page.screenshot({ path: path.join(SHOTS, f + '-ecran.png') }); // ce que montre l'écran sans défiler
      // pleine page : la barre d'onglets fixe est replacée en fin de page pour ne rien recouvrir
      await page.addStyleTag({ content: '.tabbar{position:static!important}.m{padding-bottom:0!important}' });
      await page.screenshot({ path: path.join(SHOTS, f + '.png'), fullPage: true });
      report.push({ f, ...m, errs: [...errs] });
      errs.length = 0;
    }
    await ctx.close();
  };
  await run('m', { width: 390, height: 844 }, 2, ['E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7'], true);
  await run('d', { width: 1280, height: 800 }, 1, ['E1', 'E2', 'E3', 'E4', 'E5', 'E6'], false);
  await browser.close();
  fs.writeFileSync(path.join(SHOTS, 'mesures.json'), JSON.stringify(report, null, 1));
  for (const r of report) console.log(r.f, `sw ${r.sw}/${r.iw}`, `h ${r.h}`, r.firstTodoBottom != null ? `todo<=${r.firstTodoBottom}` : '', r.small && r.small.length ? `petites: ${r.small.join(' | ')}` : '', r.errs.length ? 'ERR ' + r.errs : '');
})();
