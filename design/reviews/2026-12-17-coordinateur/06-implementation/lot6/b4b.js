const { open } = require('./lib.js');
(async () => { const { b, p } = await open({ w: 1360, h: 860, mobile: false });
  await p.evaluate(() => { window.__log = []; document.addEventListener('focusin', e => __log.push('in ' + e.target.tagName + '.' + (e.target.dataset.do || e.target.className).toString().slice(0, 20)), true); document.addEventListener('focusout', e => __log.push('out ' + e.target.tagName + '.' + (e.target.dataset.do || '')), true) });
  await p.click('.todo[data-key^="task:"] [data-do=retry]'); await p.waitForTimeout(1600);
  console.log(await p.evaluate(() => document.activeElement === document.body ? 'BODY' : document.activeElement.outerHTML.slice(0, 80)), await p.evaluate(() => __log.join(' | ')));
  await b.close() })();
