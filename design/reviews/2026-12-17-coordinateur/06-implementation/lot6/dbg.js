const { open, go } = require('./lib.js');
(async () => { const { b, p } = await open({ w: 1360, h: 860, mobile: false }); await go(p, '#/versions');
  await p.click('#vb [data-slide] .slide-k'); await p.waitForSelector('.dlg [data-yes]'); await p.click('.dlg [data-no]'); await p.waitForTimeout(300);
  await p.click('[data-revoke] >> nth=0'); await p.waitForSelector('.dlg [data-yes]'); await p.waitForTimeout(300);
  console.log(await p.locator('.dlg').count(), await p.locator('.dlg [data-no]').count());
  await p.click('.dlg [data-no]', { timeout: 4000 }).then(() => console.log('ok clic'), e => console.log('KO', e.message.slice(0, 200)));
  await b.close() })();
