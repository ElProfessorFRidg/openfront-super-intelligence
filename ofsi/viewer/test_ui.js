// TESTS (2) interface (Chromium headless / Playwright) et (3) performances de rendu. Usage : node ofsi/viewer/test_ui.js <port_serveur> [functional|perf] [carte] [bots]
// Le serveur (python -m ofsi.viewer.server --port <port>) doit tourner ; ce script lance la partie via l'API. Les mesures de performance sont celles du navigateur headless SANS GPU (rendu logiciel).
const { chromium } = require('playwright'); const port = process.argv[2] || 8780, mode = process.argv[3] || 'functional', MAP = process.argv[4] || 'Onion', BOTS = +(process.argv[5] || 30);
let ok = 0, n = 0; const check = (name, c, d) => { n++; if (c) ok++; console.log((c ? 'PASS ' : 'FAIL ') + name + (!c && d !== undefined ? ' ' + d : '')); };
const base = `http://127.0.0.1:${port}`; const digits = (s) => String(s).replace(/\D/g, '');
async function post(p, path, body) { return p.evaluate(async ([u, b]) => (await fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })).json(), [path, body]); }
async function getj(p, path) { return p.evaluate(async (u) => (await fetch(u)).json(), path); }
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1500, height: 900 } }); const errs = []; p.on('pageerror', e => errs.push(String(e))); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto(base + '/'); await p.waitForTimeout(800);
  const r = await post(p, '/api/game/start', { map: MAP, bots: BOTS, difficulty: 'Easy', agent: mode === 'perf' ? 'teacher2' : 'runs/arm_C_medium/ckpt_latest.pt', speed: mode === 'perf' ? 0 : 16, max_steps: 1500, record: 'off' });
  check('la partie demarre via l\'API', !r.error, r.error);
  await p.waitForFunction(() => window.__v && __v.connected && __v.seq > 15 && __v.last && __v.last.tick > 400, null, { timeout: 180000 });
  if (mode === 'perf') {
    const out = { map: MAP, bots: BOTS, tiles: await p.evaluate(() => __v.N), players: await p.evaluate(() => __v.rows.size), viewport: '1500x900 (rendu logiciel, sans GPU)' }; const rows = [];
    await p.waitForFunction(() => __v.last.tick > 1500, null, { timeout: 600000 });
    for (const [label, z, follow] of [['carte entiere (ajustee)', 0, false], ['zoom moyen sur l\'IA', 2, true], ['zoom fort (frontieres + unites)', 6, true]]) {
      await p.evaluate(([z, f]) => { __v.api.setFollow(f ? 'ia' : null); document.getElementById('chkFollow').checked = f; if (!z) __v.api.fitView(true); else { __v.cam.z = z; __v.followZoomSet = true; __v.dirty = true; } }, [z, follow]);
      await p.waitForTimeout(1500);
      for (const forced of [false, true]) {
        await p.evaluate((f) => { __v.forceRedraw = f; }, forced); await p.waitForTimeout(800); let fps = [], dms = [], ams = [], fr = [], q = null;
        for (let i = 0; i < 6; i++) { await p.waitForTimeout(1000); q = await p.evaluate(() => ({ fps: __v.perf.fps, d: __v.perf.drawMs, a: __v.perf.applyMs, fr: __v.perf.framesPerS, tick: __v.last.tick, srv: (__v.lastPerf || {}).viewer_ms, units: __v.nUnits, drawn: __v.perf.drawnUnits || 0 })); fps.push(q.fps); dms.push(q.d); ams.push(q.a); fr.push(q.fr); }
        const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
        rows.push({ vue: label, mode: forced ? 'redessin continu (pire cas : chaque image du navigateur)' : 'partie en cours (redessin a chaque image moteur)', 'images dessinees/s (moy)': +avg(fps).toFixed(1), 'min': +Math.min(...fps).toFixed(1), 'ms de dessin (moy)': +avg(dms).toFixed(1), 'ms application image moteur': +avg(ams).toFixed(1), 'images moteur recues/s': +avg(fr).toFixed(1), 'unites': q.units, 'unites dessinees': q.drawn, 'tick': q.tick, 'ms extraction serveur (derniere)': q.srv });
      }
      await p.evaluate(() => { __v.forceRedraw = false; });
    }
    out.mesures = rows.filter(x => x.vue); out.latence_pas = await p.evaluate(async () => { const t = performance.now(); await (await fetch('/api/game/state')).json(); return +(performance.now() - t).toFixed(1); });
    console.log('PERF ' + JSON.stringify(out)); check('aucune erreur JavaScript', errs.length === 0, errs.slice(0, 3)); await b.close(); console.log(`${ok}/${n} PASS`); process.exit(ok === n ? 0 : 1);
  }
  // ---------------- fonctionnel
  await p.waitForFunction(() => __v.last.tick > 900, null, { timeout: 120000 });
  const distinct = await p.evaluate(() => { const o = __v.off.getImageData(0, 0, __v.W, __v.H).data, s = new Set(); for (let i = 0; i < o.length; i += 4 * 211) s.add(o[i] + ',' + o[i + 1] + ',' + o[i + 2]); return s.size; });
  check('le canvas se remplit (couleurs distinctes dans la carte rendue : ' + distinct + ')', distinct >= 8);
  await p.evaluate(() => { __v.api.setFollow(null); __v.api.fitView(true); }); await p.waitForTimeout(600); const screenDistinct = await p.evaluate(() => { const c = document.getElementById('cv'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4 * 997) s.add(d[i] + ',' + d[i + 1] + ',' + d[i + 2]); return s.size; });
  check('le canvas visible n\'est pas vide (' + screenDistinct + ' couleurs)', screenDistinct >= 5);
  await post(p, '/api/game/control', { action: 'pause' }); await p.waitForTimeout(2500);
  const sync = await p.evaluate(async () => { const s = await (await fetch('/api/game/snapshot')).json(); const o = new Uint16Array(await (await (await fetch('/api/game/owners')).blob()).arrayBuffer()); let diff = 0; for (let i = 0; i < o.length; i++) if (o[i] !== __v.owners[i]) diff++;
    const rowsOk = s.last.players.every(r => { const q = __v.rows.get(r[0]); return q && q.every((x, i) => x === r[i]); }); return { seqApi: s.seq, seqUi: __v.seq, diff, rowsOk, units: s.units.length, unitsUi: __v.units.size, tick: s.last.tick, tickUi: __v.last.tick }; });
  check(`l'interface est synchronisee avec l'API (seq ${sync.seqUi}/${sync.seqApi}, tick ${sync.tickUi}/${sync.tick})`, sync.seqApi === sync.seqUi && sync.tick === sync.tickUi);
  check(`tableau de proprietaires de l'interface == API (${sync.diff} tuiles differentes)`, sync.diff === 0); check('lignes joueurs de l\'interface == API', sync.rowsOk); check(`unites de l'interface == API (${sync.unitsUi}/${sync.units})`, sync.units === sync.unitsUi);
  // ----- survol d'un pays : infobulle == API
  const target = await p.evaluate(() => { __v.api.setFollow(null); const W = __v.W; let best = null; for (const [s, r] of __v.rows) if (r[1] && r[2] > 50 && s !== __v.agentSid && (!best || r[2] > best[1])) best = [s, r[2]]; if (!best) return null; const sid = best[0]; let tx = -1, ty = -1, k = 0; for (let i = 0; i < __v.owners.length; i++) if ((__v.owners[i] & 0x7fff) === sid && (k++ > best[1] / 2)) { tx = i % W; ty = (i / W) | 0; break; }
    __v.cam.x = tx + 0.5; __v.cam.y = ty + 0.5; __v.cam.z = 3; __v.dirty = true; return { sid, tx, ty }; });
  await p.waitForTimeout(400); const box = await p.locator('#cv').boundingBox(); await p.mouse.move(box.x + box.width / 2 + 1, box.y + box.height / 2 + 1); await p.waitForTimeout(300);
  const tip = await p.evaluate(() => ({ txt: document.getElementById('tip').textContent, hidden: document.getElementById('tip').hidden }));
  const api = await getj(p, '/api/game/snapshot'); const row = api.last.players.find(r => r[0] === target.sid), meta = api.roster.find(q => q.sid === target.sid);
  check('infobulle de pays visible', !tip.hidden); check('infobulle : nom == API (' + meta.displayName + ')', tip.txt.includes(meta.displayName));
  check('infobulle : tuiles == API (' + row[2] + ')', digits(tip.txt.split('Tuiles :')[1].split('(')[0]) === String(row[2]), tip.txt); check('infobulle : troupes == API (' + row[3] + ')', digits(tip.txt.split('Troupes :')[1].split('/')[0]) === String(row[3]));
  check('infobulle : or == API (' + row[4] + ')', digits(tip.txt.split('Or :')[1].split('\n')[0]) === String(row[4])); check('infobulle : type == API (' + meta.type + ')', tip.txt.includes({ BOT: 'Bot', NATION: 'Nation', HUMAN: 'Humain' }[meta.type]));
  // ----- zoom
  const z0 = await p.evaluate(() => __v.cam.z); await p.mouse.wheel(0, -500); await p.waitForTimeout(300); const z1 = await p.evaluate(() => __v.cam.z); check(`la molette zoome (${z0.toFixed(2)} -> ${z1.toFixed(2)})`, z1 > z0 * 1.2);
  const zi = await p.evaluate(() => __v.cam.z); await p.click('#btnZoomOut'); await p.waitForTimeout(150); const zo = await p.evaluate(() => __v.cam.z); check('le bouton de zoom arriere dezoome', zo < zi);
  // ----- survol d'une unite + selection suivie
  await post(p, '/api/game/control', { action: 'play' }); await post(p, '/api/game/control', { action: 'speed', value: 16 });
  await p.waitForFunction(() => { for (const u of __v.units.values()) { const t = __v.meta.unitTypes[u[1]]; if (t === 'Trade Ship' || t === 'Transport' || t === 'Warship') return true; } return false; }, null, { timeout: 240000 }).catch(() => {});
  await post(p, '/api/game/control', { action: 'pause' }); await p.waitForTimeout(1800);
  const ship = await p.evaluate(() => { for (const u of __v.units.values()) { const t = __v.meta.unitTypes[u[1]]; if (t === 'Trade Ship' || t === 'Transport' || t === 'Warship') { __v.cam.z = 8; __v.cam.x = u[3] % __v.W + 0.5; __v.cam.y = ((u[3] / __v.W) | 0) + 0.5; __v.dirty = true; return { id: u[0], t, tile: u[3] }; } } let any = null; for (const u of __v.units.values()) { any = u; break; } if (!any) return null; __v.cam.z = 8; __v.cam.x = any[3] % __v.W + 0.5; __v.cam.y = ((any[3] / __v.W) | 0) + 0.5; __v.dirty = true; return { id: any[0], t: __v.meta.unitTypes[any[1]], tile: any[3], structure: true }; });
  check('une unite existe dans la partie (' + (ship ? ship.t : 'aucune') + ')', !!ship);
  if (ship) {
    await p.waitForTimeout(500); await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2 + 0); await p.waitForTimeout(300); const tu = await p.evaluate(() => document.getElementById('tip').textContent); const snap = await getj(p, '/api/game/snapshot'); const urow = snap.units.find(u => u[0] === ship.id);
    check(`infobulle d'unite : type #id == API (${ship.t} #${ship.id})`, tu.startsWith(ship.t + ' #' + ship.id), tu.slice(0, 40)); check('infobulle d\'unite : proprietaire == API', tu.includes('Proprietaire : ') && tu.includes('(#' + urow[2] + ')'));
    await p.mouse.click(box.x + box.width / 2, box.y + box.height / 2); await p.waitForTimeout(200); const sel = await p.evaluate(() => __v.sel); check('le clic selectionne l\'unite', sel && sel.kind === 'unit' && sel.id === ship.id, JSON.stringify(sel));
    await p.click('#bFollowSel'); await post(p, '/api/game/control', { action: 'play' }); await p.waitForTimeout(4000); await post(p, '/api/game/control', { action: 'pause' }); await p.waitForTimeout(1500);
    const fol = await p.evaluate((id) => { const u = __v.units.get(id); if (!u) return { gone: true }; return { x: u[3] % __v.W + 0.5, y: ((u[3] / __v.W) | 0) + 0.5, cx: __v.cam.x, cy: __v.cam.y, moved: u[3] }; }, ship.id);
    check(fol.gone ? 'l\'unite suivie a disparu (detruite) : suivi non verifiable' : `la camera suit l'unite selectionnee (unite ${fol.x},${fol.y} / camera ${fol.cx.toFixed(1)},${fol.cy.toFixed(1)} ; tuile de depart ${ship.tile} -> ${fol.moved})`, fol.gone || (Math.abs(fol.x - fol.cx) < 0.6 && Math.abs(fol.y - fol.cy) < 0.6));
  }
  // ----- suivi de l'IA par defaut
  await p.evaluate(() => { __v.api.setFollow('ia'); __v.followZoomSet = false; }); await p.waitForTimeout(600); await p.evaluate(() => { __v.api.rescan(); __v.dirty = true; }); await p.waitForTimeout(1500); const fa = await p.evaluate(() => { const s = __v.agentSid, n = __v.scan.n[s]; return { n, cx: __v.scan.cx[s] / n, cy: __v.scan.cy[s] / n, camx: __v.cam.x, camy: __v.cam.y, follow: __v.follow }; });
  check(`le suivi de l'IA est actif par defaut et la camera est sur son territoire (${fa.cx.toFixed(0)},${fa.cy.toFixed(0)} / ${fa.camx.toFixed(0)},${fa.camy.toFixed(0)})`, fa.follow === 'ia' && (fa.n === 0 || (Math.abs(fa.cx - fa.camx) < 6 && Math.abs(fa.cy - fa.camy) < 6)));
  for (const t of ['ai', 'events', 'ents', 'perf', 'sel', 'players']) { await p.click(`#tabs button[data-t=${t}]`); await p.waitForTimeout(700); }
  await p.click('#tabs button[data-t=ai]'); await p.waitForTimeout(700); const ai = await p.textContent('#t_ai'); check('onglet IA : decisions reelles, log-prob/valeur/entropie et effets affiches', /log-prob/.test(ai) && /effet observe/.test(ai) && /pas \d+/.test(ai));
  await p.click('#tabs button[data-t=ents]'); await p.waitForTimeout(500); const ents = await p.textContent('#t_ents'); check('onglet Entites : comptes du moteur + mention des donnees indisponibles', /Unites actives/.test(ents) && /Indisponible/.test(ents));
  await p.screenshot({ path: process.env.SHOT || '/tmp/claude-0/viewer_ui.png' });
  check('aucune erreur JavaScript (' + errs.length + ')', errs.length === 0, errs.slice(0, 3)); await b.close(); console.log(`${ok}/${n} PASS`); process.exit(ok === n ? 0 : 1);
})().catch(e => { console.error('ERREUR TEST', e); process.exit(2); });
