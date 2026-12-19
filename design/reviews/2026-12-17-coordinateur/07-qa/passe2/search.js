const { chromium, ADMIN, READ, sleep, fresh, Sess } = require('./lib'); const PORT = 8797; const out = [];
const R = (n, v) => { out.push(n + ' : ' + v); console.log(n, ':', v) };
(async () => { const b = await chromium.launch();
  for (const W of [390, 1280]) {
    await fresh(PORT); const S = new Sess(b, PORT); const p = await S.open({ w: W, h: W < 700 ? 844 : 800, land: true }); const mob = W < 700;
    const open = async () => { if (mob) await p.locator('#pal').tap(); else await p.keyboard.press('Control+k'); await p.waitForSelector('.pal #pq'); await sleep(900) };
    const q = async s => { await p.fill('#pq', s); await sleep(350); return (await p.locator('.pal li').allInnerTexts()).map(x => x.replace(/\s+/g, ' ').trim()) };
    await open(); R(W + ' vide', JSON.stringify((await q('')).slice(0, 12)));
    for (const s of ['lot 3', 'it5', 'journal', 'journaux', 'machine', 'machines', 'tache', 'tâche', 'pause', 'reprise', 'reprendre', 'relancer', 'relance', 'echou', 'zzzz', 'PC salon', 'mettre']) R(W + ' « ' + s + ' »', JSON.stringify(await q(s)));
    await p.screenshot({ path: `shots/s2-${W}-recherche.png` });
    await q('it5'); const n = await p.locator('.pal li[data-i]').count(); await p.keyboard.press('ArrowDown'); await p.keyboard.press('ArrowDown'); R(W + ' flèches sel', await p.locator('.pal [aria-selected=true]').innerText().then(t => t.replace(/\s+/g, ' ')) + ' sur ' + n); await p.keyboard.press('ArrowUp'); R(W + ' ArrowUp', await p.locator('.pal [aria-selected=true]').innerText().then(t => t.replace(/\s+/g, ' ')));
    await p.keyboard.press('Escape'); await sleep(400); R(W + ' Échap ferme', (await p.locator('.pal').count()) === 0); R(W + ' focus rendu', await p.evaluate(() => document.activeElement.id || document.activeElement.tagName));
    await q; // verbs effects
    await open(); await q('Mettre en pause cloud'); await p.keyboard.press('Enter'); await sleep(1500); let st = await S.api('/api/v1/status'); R(W + ' effet pause cloud-ovh-1', JSON.stringify(st.workers.map(w => w.name + ':' + (w.paused ? 'pause' : 'actif') + ':' + (w.online ? 'on' : 'off')))); R(W + ' toast', JSON.stringify(await p.locator('.toast').allInnerTexts()));
    await open(); const rp = await q('Reprendre'); R(W + ' « Reprendre »', JSON.stringify(rp)); await p.keyboard.press('Enter'); await sleep(1500); st = await S.api('/api/v1/status'); R(W + ' effet reprise', JSON.stringify(st.workers.map(w => w.name + ':' + (w.paused ? 'pause' : 'actif'))));
    await open(); await q('Relancer'); await p.keyboard.press('Enter'); await sleep(2500); st = await S.api('/api/v1/status'); R(W + ' effet relancer: échouées', st.tasks.failed || 0 + ' verdict ' + await S.vN() + ' badges ' + JSON.stringify(await S.badges()));
    await open(); R(W + ' après relance, « relancer »', JSON.stringify(await q('relancer'))); await p.keyboard.press('Escape'); await sleep(300);
    await open(); await q('it5 lot 3'); await p.keyboard.press('Enter'); await sleep(1500); R(W + ' Entrée tâche -> drawer', await p.locator('.drawer h2').innerText().catch(() => 'aucun')); await p.keyboard.press('Escape');
    R(W + ' erreurs/échecs', JSON.stringify([S.errs, S.fails])); await S.ctx.close();
    // lecture seule
    await fresh(PORT); const S2 = new Sess(b, PORT); const p2 = await S2.open({ w: W, h: W < 700 ? 844 : 800, token: READ, land: false }); await sleep(2500);
    if (mob) await p2.locator('#pal').tap(); else await p2.keyboard.press('Control+k'); await p2.waitForSelector('.pal #pq'); await sleep(900);
    const all = []; for (const s of ['pause', 'relancer', 'reprendre', 'creer', 'ajouter', 'lot 3', 'journal']) { await p2.fill('#pq', s); await sleep(300); all.push(s + ' => ' + (await p2.locator('.pal li').allInnerTexts()).map(x => x.replace(/\s+/g, ' ')).join(' | ')) } R(W + ' lecture seule', all.join('\n    ')); await S2.ctx.close();
  }
  require('fs').writeFileSync('mesures/search.log', out.join('\n') + '\n'); await b.close(); })().catch(e => { console.log('FATAL', e.message); process.exit(1) });
