const { open, go } = require('./lib.js');
(async () => { const { b, p } = await open({ w: 390, h: 844 }); let taps = 0;
  await p.click('#tabbar [data-s=resultats]'); taps++; await p.waitForTimeout(1500); await p.screenshot({ path: 'c2-resultats.png' });
  console.log(await p.evaluate(() => location.hash), (await p.locator('#view').innerText()).replace(/\n+/g, ' | ').slice(0, 400));
  const cards = await p.evaluate(() => [...document.querySelectorAll('#view button, #view a, #view tr')].slice(0, 20).map(e => e.tagName + '.' + String(e.className).slice(0, 30) + ':' + e.textContent.trim().slice(0, 30)));
  console.log(cards.join('\n')); await b.close() })();
