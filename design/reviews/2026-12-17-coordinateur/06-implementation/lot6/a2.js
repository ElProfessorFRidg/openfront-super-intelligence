const { open, api, go, ok, done } = require('./lib.js');
(async () => {
  const { b, p, errs } = await open({ w: 390 });
  // palette
  await p.click('#pal'); await p.fill('#pq', 'Ajouter un ordi'); await p.keyboard.press('Enter'); await p.waitForTimeout(600);
  ok('A2 recherche : étape 1 sur 2', (await p.locator('.dlg').innerText()).includes('Étape 1 sur 2')); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  // + (fab)
  await p.click('#fab'); await p.waitForTimeout(500); await p.screenshot({ path: 'a2-creer.png' });
  console.log(await p.locator('.dlg').innerText().then(t => t.replace(/\n/g, ' | ')));
  await p.click('.dlg [data-c=machine]'); await p.waitForTimeout(700);
  ok('A2 « + » : étape 1 sur 2', (await p.locator('.dlg').innerText()).includes('Étape 1 sur 2'));
  await p.click('.dlg button[type=submit]'); await p.waitForTimeout(900);
  ok('A2 étape 2 avec code', (await p.locator('.dlg').innerText()).includes('Étape 2 sur 2') && (await p.locator('.dlg #ec').inputValue()).startsWith('OFSI1-'));
  await p.screenshot({ path: 'a2-etape2.png' }); await p.click('.dlg [data-x]'); await p.waitForTimeout(300);
  // Accès et jetons
  await go(p, '#/admin'); await p.waitForTimeout(500);
  const tabs = await p.locator('#at button').allInnerTexts(); ok('A5 segments : Jetons et Stockage seulement', tabs.join(',') === 'Jetons,Stockage', tabs.join(','));
  await p.click('#av [data-do=newtok]'); await p.waitForTimeout(500); ok('A2 Accès : nouveau jeton → étape 1 sur 2', (await p.locator('.dlg').innerText()).includes('Étape 1 sur 2')); await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  await p.click('#av [data-do=showtok] >> nth=0'); await p.waitForTimeout(600);
  const t = await p.locator('.dlg').innerText(); ok('A2 Afficher : feuille de code', t.includes('Code de connexion') && !t.includes('Étape'), t.replace(/\n/g, ' | ').slice(0, 150)); await p.screenshot({ path: 'a2-afficher.png' });
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  await go(p, '#/admin?s=attention'); ok('redirect admin?s=attention → accueil', (await p.evaluate(() => location.hash)) === '#/accueil');
  await go(p, '#/admin?s=experiments'); ok('redirect admin?s=experiments → experiences', (await p.evaluate(() => location.hash)) === '#/experiences');
  await go(p, '#/admin'); await p.screenshot({ path: 'a-admin.png', fullPage: true });
  console.log('erreurs:', JSON.stringify(errs)); done(); await b.close();
})();
