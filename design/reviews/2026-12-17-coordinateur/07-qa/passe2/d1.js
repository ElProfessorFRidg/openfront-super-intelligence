const { chromium, ADMIN, sleep, fresh, Sess, execSync } = require('./lib'); const PORT = 8796; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
(async () => { const b = await chromium.launch();
  async function state(S, label) { const v = await S.vN(), bd = await S.badges(), cards = await S.cardTitles(), st = await S.api('/api/v1/status'); R(label, `verdict ${v} | badges ${JSON.stringify(bd)} | échouées serveur ${st.tasks.failed || 0} | cartes ${JSON.stringify(cards.map(c => c.slice(0, 40)))} | fails ${JSON.stringify(S.fails)} errs ${JSON.stringify(S.errs)}`); return v }
  // a : relancer depuis la carte
  await fresh(PORT); let S = new Sess(b, PORT); let p = await S.open(); await state(S, 'a0 initial');
  await p.tap?.call; await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(3500); await state(S, 'a1 après Relancer carte'); await sleep(4000); await state(S, 'a2 +4s'); await p.screenshot({ path: 'shots/d1-a.png' }); await S.ctx.close();
  // b : relancer ailleurs depuis la carte
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); await p.click('.todo[data-key^="task:"] [data-do=more]'); await p.click('.menu >> text=Relancer ailleurs'); await p.waitForSelector('.dlg button[type=submit]'); await sleep(400); await p.click('.dlg button[type=submit]'); await sleep(3500); await state(S, 'b1 relancer ailleurs'); await sleep(4000); await state(S, 'b2 +4s'); await S.ctx.close();
  // c : fiche de tâche
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); const fid = (await S.api('/api/v1/tasks?status=failed&limit=20'))[0].id;
  await S.go('#/taches/' + fid); await p.waitForSelector('.drawer'); await sleep(800); await p.click('.drawer button:has-text("Relancer") >> nth=0'); await sleep(2500); await p.keyboard.press('Escape'); await sleep(400); await S.go('#/accueil', 3500); await state(S, 'c1 fiche -> accueil'); await S.ctx.close();
  // c2 : fiche > Relancer ailleurs (bouton de la fiche ?)
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); const fid2 = (await S.api('/api/v1/tasks?status=failed&limit=20'))[0].id;
  await S.go('#/taches/' + fid2); await p.waitForSelector('.drawer'); await sleep(800); const btns = await p.locator('.drawer button').allInnerTexts(); R('c2 boutons fiche', JSON.stringify(btns.map(x => x.replace(/\s+/g, ' ')).filter(Boolean)));
  const more = p.locator('.drawer button:has-text("Relancer sur"), .drawer button:has-text("ailleurs"), .drawer [aria-label*="Plus"], .drawer button:has-text("…")'); R('c2 candidats', await more.count());
  if (await more.count()) { await more.first().click(); await sleep(600); const i = p.locator('.menu >> text=Relancer ailleurs'); if (await i.count()) await i.click(); await sleep(600); if (await p.locator('.dlg button[type=submit]').count()) { await p.locator('.dlg button[type=submit]').click(); await sleep(2500) } }
  await p.keyboard.press('Escape'); await sleep(300); await S.go('#/accueil', 3500); await state(S, 'c2 fiche ailleurs -> accueil'); await S.ctx.close();
  // d : recherche « relancer »
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); await p.click('#pal'); await sleep(900); await p.fill('#pq', 'relancer'); await sleep(400); const rl = await p.locator('.pal li[data-i]').allInnerTexts(); R('d recherche relancer', JSON.stringify(rl.map(x => x.replace(/\s+/g, ' '))));
  await p.keyboard.press('Enter'); await sleep(3500); await state(S, 'd1 après Entrée sur relancer'); await sleep(3500); await state(S, 'd2 +3.5s'); await S.ctx.close();
  // e : API directe pendant que l'accueil est ouvert
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); const fid3 = (await S.api('/api/v1/tasks?status=failed&limit=20'))[0].id;
  execSync(`curl -s -X POST -H "Authorization: Bearer ${ADMIN}" -H "Content-Type: application/json" -d '{"action":"placement","value":{"best":false,"workers":[]}}' http://127.0.0.1:${PORT}/api/v1/tasks/${fid3}/control`);
  for (const t of [1500, 4000, 8000]) { await sleep(t === 1500 ? 1500 : t - (t === 4000 ? 1500 : 4000)); await state(S, 'e ouvert, API directe +' + t); }
  await p.screenshot({ path: 'shots/d1-e.png' }); await S.ctx.close();
  // f : API directe AVANT d'ouvrir
  await fresh(PORT); execSync(`curl -s -X POST -H "Authorization: Bearer ${ADMIN}" -H "Content-Type: application/json" -d '{"action":"placement","value":{"best":false,"workers":[]}}' http://127.0.0.1:${PORT}/api/v1/tasks/$(curl -s -H "Authorization: Bearer ${ADMIN}" "http://127.0.0.1:${PORT}/api/v1/tasks?status=failed&limit=1" | python3 -c "import json,sys;print(json.load(sys.stdin)[0]['id'])")/control`);
  S = new Sess(b, PORT); p = await S.open(); await state(S, 'f API avant ouverture'); await sleep(4000); await state(S, 'f +4s'); await S.ctx.close();
  require('fs').writeFileSync('mesures/d1.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
