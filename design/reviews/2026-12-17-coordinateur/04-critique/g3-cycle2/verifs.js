const { chromium, open, logger, OUT, path } = require('./lib');
const log = logger('verifs.log');
(async () => {
  const b = await chromium.launch(); let p;
  p = await open(b, { qs: 'theme=sombre' });
  await p.evaluate(() => NC.openDetail('ppo')); await p.waitForTimeout(500);
  log('Fiche PPO : pied', await p.evaluate(() => (document.querySelector('#layer .d-foot') || {}).innerText), '| zone :', await p.evaluate(() => [...document.querySelectorAll('#layer .zone .cr-row')].map((x) => x.innerText)));
  log('.pc présents :', await p.evaluate(() => document.querySelectorAll('.pc').length), '[data-act=pc-menu] :', await p.evaluate(() => document.querySelectorAll('[data-act=pc-menu]').length));
  await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  await p.locator('.m-top .search').tap(); await p.waitForTimeout(400);
  for (const q of ['copier le lien', 'installer', 'raccourcis', 'notifications', 'expérience']) { await p.locator('#sr-in').fill(q); await p.waitForTimeout(150); log(`recherche « ${q} » :`, await p.evaluate(() => [...document.querySelectorAll('.sr-list .cr-row b')].map((b) => b.textContent))); }
  await p.context().close();
  // Dernières valeurs : créer avec 123 mises à jour, puis rouvrir
  p = await open(b, { qs: 'theme=sombre', hash: 'taches' });
  await p.locator('#nt').tap(); await p.waitForTimeout(500);
  await p.locator('#layer .nt-f[data-i="0"]').fill('123'); await p.locator('#layer [data-a="nt-create"]').tap(); await p.waitForTimeout(500);
  await p.locator('#nt').tap(); await p.waitForTimeout(500);
  log('Dernières valeurs après création à 123 :', await p.evaluate(() => [...document.querySelectorAll('#layer .nt-f')].map((i) => i.value || '«' + i.placeholder + '»')), 'préréglage actif :', await p.evaluate(() => (document.querySelector('#layer [data-a="preset"][aria-checked="true"], #layer [data-a="preset"][aria-selected="true"]') || {}).innerText));
  log('localStorage :', await p.evaluate(() => Object.keys(localStorage)));
  await p.context().close();
  // Plus : largeur du libellé à 390
  p = await open(b, { qs: 'theme=sombre', hash: 'plus' });
  log('Plus libellés :', await p.evaluate(() => [...document.querySelectorAll('.cr-row')].map((r) => { const s = r.querySelector('span:not(.cr-i):not(.row-v)'); return s ? `${s.textContent} ${s.scrollWidth}>${s.clientWidth}` : ''; })));
  await b.close();
})();
