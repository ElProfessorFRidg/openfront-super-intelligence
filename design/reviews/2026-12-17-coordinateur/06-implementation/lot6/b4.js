const { open, go, ok } = require('./lib.js');
const act = p => p.evaluate(() => { const a = document.activeElement; return a === document.body ? 'BODY' : a.tagName + '#' + a.id + '.' + String(a.className).slice(0, 30) + ' ' + (a.textContent || '').trim().slice(0, 30) });
(async () => { const { b, p } = await open({ w: 390, h: 844 });
  // relancer depuis l'accueil (clavier : Tab jusqu'au bouton, Entrée)
  await p.locator('.todo [data-do=retry]').focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(1500); const a1 = await act(p); console.log('après Relancer :', a1); ok('B4 focus après relancer ≠ body', a1 !== 'BODY');
  await p.locator('.todo [data-do=more]').first().focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(300); console.log('menu :', await act(p));
  await p.locator('.menu >> text=Classer').click(); await p.waitForTimeout(1200); const a2 = await act(p); console.log('après Classer :', a2); ok('B4 focus après classer ≠ body', a2 !== 'BODY');
  await p.locator('.todo [data-do=more]').first().focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(300); await p.locator('.menu >> text=Classer').click(); await p.waitForTimeout(800); console.log('éléments restants', await p.locator('.todo').count()); await p.waitForTimeout(1200); console.log('après 2e Classer :', await act(p));
  await b.close(); })();
