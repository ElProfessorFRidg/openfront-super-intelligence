const { chromium, ADMIN, sleep, fresh, Sess, sqlpy } = require('./lib'); const PORT = 8796; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
(async () => { const b = await chromium.launch();
  async function state(S, label) { const v = await S.vN(), bd = await S.badges(), cards = await S.cardTitles(), st = await S.api('/api/v1/status'); R(label, `verdict ${v} | badges ${JSON.stringify(bd)} | échouées serveur ${st.tasks.failed || 0} | cartes ${JSON.stringify(cards.map(c => c.slice(0, 60)))} | fails ${JSON.stringify(S.fails)} errs ${JSON.stringify(S.errs)}`); return v }
  // g : tâche supprimée, événement reste
  await fresh(PORT); sqlpy(PORT, `c.execute("DELETE FROM tasks WHERE status='failed'")`); let S = new Sess(b, PORT); let p = await S.open(); await sleep(2500); await state(S, 'g1 tâche supprimée avant ouverture'); await p.screenshot({ path: 'shots/d1-g.png' });
  const card = p.locator('.todo[data-key^="ev:"]'); R('g carte événement présente', await card.count());
  if (await card.count()) { R('g texte', await card.first().innerText().then(t => t.replace(/\s+/g, ' '))); const btns = await card.first().locator('button,a').allInnerTexts(); R('g boutons', JSON.stringify(btns.map(x => x.trim()))); }
  // classer
  const ck = p.locator('.todo[data-key^="ev:"] [data-do=ack], .todo[data-key^="ev:"] [data-do=more]'); R('g classer btn', await ck.count());
  if (await p.locator('.todo[data-key^="ev:"] [data-do=ack]').count()) { await p.locator('.todo[data-key^="ev:"] [data-do=ack]').first().click(); await sleep(1500) } else if (await ck.count()) { await ck.first().click(); await sleep(400); const it = p.locator('.menu button, .menu [role=menuitem]'); R('g menu', JSON.stringify(await it.allInnerTexts())); const c = p.locator('.menu >> text=/Classer/'); if (await c.count()) { await c.first().click(); await sleep(1500) } }
  await state(S, 'g2 après classer'); await S.ctx.close();
  // g3 : tâche supprimée pendant que l'accueil est ouvert
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); await state(S, 'g3 initial'); sqlpy(PORT, `c.execute("DELETE FROM tasks WHERE status='failed'")`); await sleep(1000);
  await S.go('#/taches', 800); await S.go('#/accueil', 4000); await state(S, 'g3 supprimée en cours, retour accueil'); await S.ctx.close();
  // h : relance puis nouvel échec
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); const fid = (await S.api('/api/v1/tasks?status=failed&limit=5'))[0].id;
  await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(3000); await state(S, 'h1 relancée');
  sqlpy(PORT, `c.execute("UPDATE tasks SET status='failed', reason='Panne simulée n°2', finished=?, attention=1, attempts=attempts+1 WHERE id=?",(now,${JSON.stringify(fid)}))
c.execute("INSERT INTO events(t,type,severity,task_id,worker_id,data,attention) VALUES(?,?,?,?,?,?,1)",(now,'task_failed','error',${JSON.stringify(fid)},None,json.dumps({"error":"Panne simulée n°2"})))`);
  for (const t of [2500, 6000, 12000]) { await sleep(t === 2500 ? 2500 : t === 6000 ? 3500 : 6000); await state(S, 'h2 nouvel échec +' + t); } await p.screenshot({ path: 'shots/d1-h.png' }); await S.ctx.close();
  // h3 : nouvel échec SANS nouvel événement
  await fresh(PORT); S = new Sess(b, PORT); p = await S.open(); const fid2 = (await S.api('/api/v1/tasks?status=failed&limit=5'))[0].id;
  await p.click('.todo[data-key^="task:"] [data-do=retry]'); await sleep(3000);
  sqlpy(PORT, `c.execute("UPDATE tasks SET status='failed', reason='Panne simulée n°2', finished=?, attention=1 WHERE id=?",(now,${JSON.stringify(fid2)}))`);
  for (const t of [3000, 8000, 15000]) { await sleep(t === 3000 ? 3000 : t === 8000 ? 5000 : 7000); await state(S, 'h3 nouvel échec sans événement +' + t); } await S.ctx.close();
  // i : fantôme de tâche non échouée avec événement (tâche en cours)
  require('fs').writeFileSync('mesures/d1b.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
