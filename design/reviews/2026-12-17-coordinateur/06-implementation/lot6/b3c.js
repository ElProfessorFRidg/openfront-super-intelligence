const { open, go } = require('./lib.js');
(async () => { for (const [w, h, m] of [[390, 844, true], [1280, 800, false]]) { const { b, p } = await open({ w, h, mobile: m }); await go(p, '#/studio', 1500);
  await p.locator('[data-sel]').first().click(); await p.waitForTimeout(1000);
  await p.selectOption('#ns', 'valide'); await p.fill('#nw', 'vérifié à la main');
  await p.locator('#nset').click({ timeout: 5000 }).then(() => console.log(w, 'clic normal après saisie OK'), e => console.log(w, 'clic KO', e.message.split('\n').slice(0, 12).join(' / ')));
  await p.waitForTimeout(1200); console.log((await p.locator('.toast').allInnerTexts()).join('|'));
  await b.close(); } })();
