"use strict";
// Visualiseur OpenFront SI : TOUT vient de l'API locale /api/game/* (donnees lues dans le moteur officiel par adapter/viewer.mts).
// Aucune valeur n'est inventee : ce que le moteur ne fournit pas est affiche "indisponible". Les couleurs des pays sont cosmetiques (derivees de l'identifiant).
const $ = (id) => document.getElementById(id);
const V = { connected: false, seq: 0, meta: null, W: 0, H: 0, terrain: null, owners: null, pix: null, img: null, off: null, offc: null, roster: new Map(), rows: new Map(), units: new Map(), rel: { alliances: [], embargoes: [], attacks: [], targets: [] },
  last: null, counts: {}, nUnits: 0, decisions: [], effects: new Map(), events: [], actHist: {}, agentSid: null, sel: null, hover: null, follow: "ia", cam: { x: 0, y: 0, z: 1 }, dirty: true, pixDirty: null,
  scan: { n: null, cx: null, cy: null, at: 0 }, ownerUnits: new Map(), hist: [], income: new Map(), state: null, perf: { fps: 0, drawMs: 0, applyMs: 0, framesPerS: 0, frames: 0, draws: 0, t0: performance.now(), lastFrameAt: 0, latencyMs: 0 }, ownerTbl: [], cols: new Map() };
window.__v = V;
const cv = $("cv"), ov = $("ov"), cx = cv.getContext("2d", { alpha: false }), ox = ov.getContext("2d");
let DPR = 1;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fmt = (n) => (n === null || n === undefined ? "indisponible" : Number(n).toLocaleString("fr-FR"));
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// ---------------------------------------------------------------- couleurs
function hsl2rgb(h, s, l) { h /= 360; const a = s * Math.min(l, 1 - l), f = (n) => { const k = (n + h * 12) % 12; return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }; return [Math.round(f(0) * 255), Math.round(f(8) * 255), Math.round(f(4) * 255)]; }
function colorOf(sid) { let c = V.cols.get(sid); if (!c) { c = sid === V.agentSid ? [255, 235, 40] : hsl2rgb((sid * 137.508) % 360, 0.62 + ((sid * 7) % 3) * 0.1, 0.5 + ((sid * 13) % 4) * 0.04); V.cols.set(sid, c); } return c; }
const pack = (r, g, b) => (255 << 24) | (b << 16) | (g << 8) | r;
function ownerTable(sid) { let t = V.ownerTbl[sid]; if (!t) { const [r, g, b] = colorOf(sid); t = new Uint32Array(32); for (let m = 0; m < 32; m++) { const f = 0.8 + 0.2 * (m / 31); t[m] = pack(Math.min(255, r * f | 0), Math.min(255, g * f | 0), Math.min(255, b * f | 0)); } V.ownerTbl[sid] = t; } return t; }
const TERR = new Uint32Array(256);
for (let b = 0; b < 256; b++) { const land = b & 128, mag = b & 31, shore = b & 64, ocean = b & 32;
  if (land) { if (shore) TERR[b] = pack(196, 188, 140); else if (mag < 10) TERR[b] = pack(88 + mag * 2, 140 + mag, 78); else if (mag < 20) TERR[b] = pack(128 + (mag - 10) * 2, 148, 84); else TERR[b] = pack(150 + (mag - 20), 142 + (mag - 20), 120 + (mag - 20) * 2); }
  else TERR[b] = ocean ? pack(14, 40 + Math.min(mag, 20), 84 + Math.min(mag * 2, 40)) : pack(30, 80, 130 + Math.min(mag, 20)); }
function pixelFor(i, w) {
  const tb = V.terrain[i], o = w & 0x7fff, fo = w & 0x8000;
  let c = o ? ownerTable(o)[tb & 31] : TERR[tb];
  if (fo) { const r = (c & 255), g = (c >> 8) & 255, b = (c >> 16) & 255; c = pack((r + 200) >> 1, (g + 190) >> 1, (b + 40) >> 1); }
  return c;
}

// ---------------------------------------------------------------- chargement / connexion
async function api(path, opt) { const r = await fetch(path, opt); if (!r.ok) throw new Error(path + " : HTTP " + r.status); return r; }
function b64bytes(s) { const bin = atob(s), n = bin.length, u = new Uint8Array(n); for (let i = 0; i < n; i++) u[i] = bin.charCodeAt(i); return u; }
async function inflate(u8) { const ds = new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream("deflate"))); return new Uint8Array(await ds.arrayBuffer()); }

async function connect() {
  const st0 = await (await api("/api/game/state")).json(); if (!st0.seq || st0.status === "idle" || st0.status === "starting") throw new Error("aucune partie en cours");
  const snap = await (await api("/api/game/snapshot")).json();
  const tr = await api("/api/game/terrain"); const terrain = new Uint8Array(await tr.arrayBuffer());
  const ow = await api("/api/game/owners"); const ownBuf = await ow.arrayBuffer(); const seq0 = +ow.headers.get("X-Seq");
  V.meta = snap.meta; V.W = snap.meta.W; V.H = snap.meta.H; V.N = V.W * V.H; V.terrain = terrain; V.owners = new Uint16Array(ownBuf);
  if (V.owners.length !== V.N || terrain.length !== V.N) throw new Error("taille de carte incoherente");
  V.roster = new Map(snap.roster.map((p) => [p.sid, p])); V.agentSid = snap.agent_sid; V.cols.clear(); V.ownerTbl = [];
  V.units = new Map(snap.units.map((u) => [u[0], u])); V.decisions = snap.decisions.filter((d) => d.actions); V.effects = new Map(snap.decisions.filter((d) => d.effect_of_step !== undefined).map((d) => [d.effect_of_step, d]));
  V.events = snap.events.slice(); V.actHist = {}; for (const d of V.decisions) countActs(d);
  // Les proprietaires sont lus APRES l'instantane : on rejoue les images depuis l'instantane (seq_s). Rejouer des mises a jour de tuiles plus anciennes que la copie est sans danger (la derniere ecriture gagne, dans l'ordre).
  if (seq0 < snap.seq) throw new Error("copie des proprietaires plus ancienne que l'instantane"); V.seq = snap.seq; V.hist = []; V.income = new Map();
  setLast(snap.last); V.state = snap.state;
  const c = document.createElement("canvas"); c.width = V.W; c.height = V.H; V.offc = c; V.off = c.getContext("2d"); V.img = V.off.createImageData(V.W, V.H); V.pix = new Uint32Array(V.img.data.buffer);
  for (let i = 0; i < V.N; i++) V.pix[i] = pixelFor(i, V.owners[i]);
  V.off.putImageData(V.img, 0, 0); V.pixDirty = null; V.scan.at = 0; rescan(); fitView(true); V.dirty = true; V.connected = true; V.lastTick = snap.last.tick;
  buildTables(); $("status").textContent = "connecte : " + V.W + "x" + V.H + " (" + fmt(V.N) + " tuiles)";
}
function countActs(d) { for (const a of d.actions || []) V.actHist[a.type] = (V.actHist[a.type] || 0) + 1; }
function setLast(l) { V.last = l; V.rows = new Map(l.players.map((r) => [r[0], r])); V.rel = { alliances: l.alliances, embargoes: l.embargoes, attacks: l.attacks, targets: l.targets }; V.counts = l.unitCounts; V.nUnits = l.nUnits; sampleIncome(); }
function sampleIncome() {
  const t = V.last.tick, h = V.hist; if (!h.length || t - h[h.length - 1].t >= 50) { h.push({ t, ge: new Map([...V.rows].map(([s, r]) => [s, r[9]])) }); if (h.length > 8) h.shift(); }
  const old = h[0]; V.income = new Map(); if (old && t - old.t >= 50) for (const [s, r] of V.rows) { const g0 = old.ge.get(s); if (g0 !== undefined) V.income.set(s, (r[9] - g0) / ((t - old.t) / 10)); }
}
function rescan() {                                         // recomptage direct dans le tableau de proprietaires affiche (verifiable par les tests) + barycentres
  const n = new Int32Array(1 << 15), sx = new Float64Array(1 << 15), sy = new Float64Array(1 << 15), W = V.W, H = V.H, o = V.owners;
  for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i++) { const s = o[i] & 0x7fff; if (s) { n[s]++; sx[s] += x; sy[s] += y; } }
  V.scan = { n, cx: sx, cy: sy, at: performance.now() };
}
function aggUnits() { const m = new Map(); for (const u of V.units.values()) { let c = m.get(u[2]); if (!c) m.set(u[2], (c = {})); const t = V.meta.unitTypes[u[1]]; c[t] = (c[t] || 0) + 1; } V.ownerUnits = m; }

async function applyFrame(f) {
  const t0 = performance.now();
  if (f.nTiles) {
    const raw = await inflate(b64bytes(f.tilesZ)), n = f.nTiles, idx = new Uint32Array(raw.buffer, 0, n), val = new Uint16Array(raw.buffer, 4 * n, n); let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1; const W = V.W;
    for (let k = 0; k < n; k++) { const i = idx[k], w = val[k]; V.owners[i] = w; V.pix[i] = pixelFor(i, w); const x = i % W, y = (i / W) | 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    const d = V.pixDirty; V.pixDirty = d ? [Math.min(d[0], x0), Math.min(d[1], y0), Math.max(d[2], x1), Math.max(d[3], y1)] : [x0, y0, x1, y1];
  }
  for (const p of f.newPlayers) V.roster.set(p.sid, p);
  for (const u of f.unitsUp) V.units.set(u[0], u); for (const id of f.unitsDel) V.units.delete(id);
  setLast({ tick: f.tick, spawnPhase: f.spawnPhase, players: f.players, alliances: f.alliances, embargoes: f.embargoes, attacks: f.attacks, targets: f.targets, unitCounts: f.unitCounts, nUnits: f.nUnits, win: f.win, error: f.error });
  for (const e of f.events) { V.events.push(e); } if (V.events.length > 600) V.events.splice(0, V.events.length - 600);
  if (f.decision) { V.decisions.push(f.decision); countActs(f.decision); if (V.decisions.length > 400) V.decisions.shift(); }
  if (f.effect) V.effects.set(f.effect.step, f.effect);
  V.seq = f.seq; V.perf.frames++; V.perf.lastFrameAt = performance.now(); V.perf.applyMs = V.perf.applyMs * 0.8 + (performance.now() - t0) * 0.2; V.dirty = true; V.lastPerf = f.perf;
}
async function pollLoop() {
  for (;;) {
    try {
      if (!V.connected) { try { await connect(); } catch (e) { V.connected = false; $("status").textContent = "en attente d'une partie..."; await sleep(1000); continue; } }
      const r = await fetch("/api/game/frames?since=" + V.seq); if (!r.ok) { V.connected = false; await sleep(800); continue; }
      const j = await r.json(); if (j.resync || j.seq < V.seq) { V.connected = false; continue; }
      const t = performance.now(); for (const f of j.frames) await applyFrame(f); if (j.frames.length) V.perf.latencyMs = V.perf.latencyMs * 0.7 + (performance.now() - t) * 0.3;
      V.pollOk = true;
    } catch (e) { console.error("poll", e); V.connected = false; await sleep(1000); }
    await sleep(60);
  }
}
async function stateLoop() { for (;;) { try { const s = await (await fetch("/api/game/state")).json(); V.state = s; updateTopbar(); } catch (e) {} await sleep(700); } }

// ---------------------------------------------------------------- camera / rendu
function resize() { DPR = Math.min(window.devicePixelRatio || 1, 2); const r = cv.parentElement.getBoundingClientRect(); for (const c of [cv, ov]) { c.width = Math.max(2, r.width * DPR | 0); c.height = Math.max(2, r.height * DPR | 0); } V.dirty = true; }
function fitView(center) { const w = cv.width / DPR, h = cv.height / DPR; const fit = Math.min(w / V.W, h / V.H); V.fitZ = fit; V.cam.z = fit; V.cam.x = V.W / 2; V.cam.y = V.H / 2; V.dirty = true; }
const toScreen = (x, y) => [(x - V.cam.x) * V.cam.z + cv.width / DPR / 2, (y - V.cam.y) * V.cam.z + cv.height / DPR / 2];
const toWorld = (sx, sy) => [(sx - cv.width / DPR / 2) / V.cam.z + V.cam.x, (sy - cv.height / DPR / 2) / V.cam.z + V.cam.y];
function zoomAt(f, sx, sy) { const [wx, wy] = toWorld(sx, sy); V.cam.z = Math.max(V.fitZ * 0.5 || 0.05, Math.min(40, V.cam.z * f)); const [nx, ny] = toWorld(sx, sy); V.cam.x += wx - nx; V.cam.y += wy - ny; V.dirty = true; }
function agentCentroid() { const s = V.agentSid; if (s === null || !V.scan.n || !V.scan.n[s]) return null; return [V.scan.cx[s] / V.scan.n[s], V.scan.cy[s] / V.scan.n[s], V.scan.n[s]]; }
function followUpdate() {
  if (!V.connected) return;
  if (V.follow === "sel" && V.sel) { let p = null; if (V.sel.kind === "unit") { const u = V.units.get(V.sel.id); if (u) p = [u[3] % V.W + 0.5, ((u[3] / V.W) | 0) + 0.5]; } else if (V.sel.kind === "player" && V.scan.n[V.sel.sid]) p = [V.scan.cx[V.sel.sid] / V.scan.n[V.sel.sid], V.scan.cy[V.sel.sid] / V.scan.n[V.sel.sid]]; if (p) { if (V.cam.x !== p[0] || V.cam.y !== p[1]) { V.cam.x = p[0]; V.cam.y = p[1]; V.dirty = true; } } }
  else if (V.follow === "ia") { const c = agentCentroid(); if (c) { if (!V.followZoomSet) { V.followZoomSet = true; const span = Math.max(80, Math.sqrt(c[2]) * 6); V.cam.z = Math.max(V.fitZ, Math.min(12, Math.min(cv.width, cv.height) / DPR / span)); } const dx = c[0] - V.cam.x, dy = c[1] - V.cam.y; if (Math.abs(dx) + Math.abs(dy) > 0.05) { V.cam.x += dx * 0.2; V.cam.y += dy * 0.2; V.dirty = true; } } }
}
const UCOL = { "City": "#f5d76e", "Port": "#6ec6f5", "Defense Post": "#d98c5f", "Factory": "#b0b8c4", "SAM Launcher": "#8be28b", "Missile Silo": "#ff6b6b", "Warship": "#ffffff", "Transport": "#ffb347", "Trade Ship": "#8fd3c7", "Train": "#c9a0ff",
  "Atom Bomb": "#ff2d2d", "Hydrogen Bomb": "#ff00aa", "MIRV": "#ff7a00", "MIRV Warhead": "#ff7a00", "SAMMissile": "#3dff7a", "Shell": "#ffe066" };
const CLASS = { "City": "s", "Port": "s", "Defense Post": "s", "Factory": "s", "SAM Launcher": "s", "Missile Silo": "s", "Warship": "b", "Transport": "b", "Trade Ship": "b", "Train": "t", "Atom Bomb": "m", "Hydrogen Bomb": "m", "MIRV": "m", "MIRV Warhead": "m", "SAMMissile": "m", "Shell": "m" };
function drawMain() {
  const w = cv.width, h = cv.height, z = V.cam.z * DPR;
  if (V.pixDirty) { const d = V.pixDirty; V.off.putImageData(V.img, 0, 0, d[0], d[1], d[2] - d[0] + 1, d[3] - d[1] + 1); V.pixDirty = null; }
  cx.setTransform(1, 0, 0, 1, 0, 0); cx.fillStyle = "#06090c"; cx.fillRect(0, 0, w, h); cx.imageSmoothingEnabled = z < 1.5;
  cx.drawImage(V.offc, w / 2 - V.cam.x * z, h / 2 - V.cam.y * z, V.W * z, V.H * z);
}
function drawOverlay() {
  const w = ov.width, h = ov.height; ox.setTransform(DPR, 0, 0, DPR, 0, 0); ox.clearRect(0, 0, w, h); const z = V.cam.z, W = V.W, vw = w / DPR, vh = h / DPR;
  const [wx0, wy0] = toWorld(0, 0), [wx1, wy1] = toWorld(vw, vh); const x0 = Math.max(0, Math.floor(wx0)), y0 = Math.max(0, Math.floor(wy0)), x1 = Math.min(V.W - 1, Math.ceil(wx1)), y1 = Math.min(V.H - 1, Math.ceil(wy1));
  if (z >= 4) {                                                // frontieres (rendu uniquement, aucune regle du jeu)
    ox.fillStyle = "rgba(0,0,0,0.6)"; const o = V.owners;
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) { const i = y * W + x, a = o[i] & 0x7fff; if (!a) continue; const [sx, sy] = toScreen(x, y);
      if (x < V.W - 1 && (o[i + 1] & 0x7fff) !== a) ox.fillRect(sx + z - 1, sy, 1.5, z); if (y < V.H - 1 && (o[i + W] & 0x7fff) !== a) ox.fillRect(sx, sy + z - 1, z, 1.5); }
  }
  const showS = $("chkStruct").checked, showB = $("chkBoats").checked, showM = $("chkMissiles").checked, showT = $("chkTrains").checked, types = V.meta.unitTypes; let drawn = 0;
  for (const u of V.units.values()) {
    const tn = types[u[1]], cl = CLASS[tn] || "s"; if ((cl === "s" && !showS) || (cl === "b" && !showB) || (cl === "m" && !showM) || (cl === "t" && !showT)) continue;
    const x = u[3] % W, y = (u[3] / W) | 0; if (x < x0 - 2 || x > x1 + 2 || y < y0 - 2 || y > y1 + 2) continue; const [sx, sy] = toScreen(x + 0.5, y + 0.5);
    if (cl === "s" && z < 0.35 && tn !== "Missile Silo" && tn !== "City") continue;                      // niveau de detail du RENDU uniquement
    const base = cl === "m" ? 5 : cl === "b" ? 4 : cl === "t" ? 2 : 3, s = Math.max(base, Math.min(base * 3, z * (cl === "s" ? 1.8 : 1.2))); drawn++;
    ox.fillStyle = UCOL[tn] || "#fff"; ox.strokeStyle = "rgb(" + colorOf(u[2]).join(",") + ")"; ox.lineWidth = 1.4;
    if (cl === "m") { ox.beginPath(); ox.moveTo(sx, sy - s); ox.lineTo(sx + s * 0.7, sy + s * 0.7); ox.lineTo(sx - s * 0.7, sy + s * 0.7); ox.closePath(); ox.fill(); ox.stroke(); }
    else if (cl === "b") { ox.beginPath(); ox.ellipse(sx, sy, s, s * 0.6, 0, 0, 6.2832); ox.fill(); ox.stroke(); }
    else if (tn === "Port") { ox.beginPath(); ox.arc(sx, sy, s * 0.7, 0, 6.2832); ox.fill(); ox.stroke(); }
    else if (tn === "SAM Launcher") { ox.beginPath(); ox.moveTo(sx, sy - s); ox.lineTo(sx + s, sy); ox.lineTo(sx, sy + s); ox.lineTo(sx - s, sy); ox.closePath(); ox.fill(); ox.stroke(); }
    else { ox.fillRect(sx - s / 2, sy - s / 2, s, s); ox.strokeRect(sx - s / 2, sy - s / 2, s, s); }
    if (z > 6 && u[4] > 1) { ox.fillStyle = "#000"; ox.font = "9px sans-serif"; ox.fillText(u[4], sx + s / 2, sy - s / 2); }
  }
  V.perf.drawnUnits = drawn;
  if ($("chkNames").checked && V.scan.n) {                                                                  // etiquettes des pays assez grands a l'ecran
    ox.textAlign = "center"; ox.font = "bold 11px sans-serif"; const cand = [];
    for (const [sid, r] of V.rows) { const n = V.scan.n[sid]; if (!n || !r[1]) continue; const ext = Math.sqrt(n) * z; if (ext < 38) continue; cand.push([sid, ext]); }
    cand.sort((a, b) => b[1] - a[1]); for (const [sid] of cand.slice(0, 40)) { const p = V.roster.get(sid); const [sx, sy] = toScreen(V.scan.cx[sid] / V.scan.n[sid], V.scan.cy[sid] / V.scan.n[sid]); if (sx < 0 || sy < 0 || sx > vw || sy > vh) continue;
      const nm = p ? (p.displayName || p.name) : "#" + sid; ox.lineWidth = 3; ox.strokeStyle = "rgba(0,0,0,.7)"; ox.strokeText(nm, sx, sy); ox.fillStyle = "#fff"; ox.fillText(nm, sx, sy); }
  }
  if (V.sel) {                                                                                                  // anneau de selection
    let p = null; if (V.sel.kind === "unit") { const u = V.units.get(V.sel.id); if (u) p = toScreen(u[3] % W + 0.5, ((u[3] / W) | 0) + 0.5); } else if (V.scan.n[V.sel.sid]) p = toScreen(V.scan.cx[V.sel.sid] / V.scan.n[V.sel.sid], V.scan.cy[V.sel.sid] / V.scan.n[V.sel.sid]);
    if (p) { ox.strokeStyle = "#4cc2ff"; ox.lineWidth = 2; ox.beginPath(); ox.arc(p[0], p[1], 14, 0, 6.2832); ox.stroke(); }
  }
}
function frameLoop(now) {
  const t0 = performance.now();
  if (V.connected && V.off) {
    if (now - V.scan.at > 1500 && V.dirty) { rescan(); aggUnits(); }
    followUpdate(); if (V.forceRedraw) V.dirty = true;                    // (mesure de performance : redessin continu)
    if (V.dirty) { drawMain(); drawOverlay(); V.dirty = false; V.perf.draws++; V.perf.drawMs = V.perf.drawMs * 0.85 + (performance.now() - t0) * 0.15; }
  }
  const p = V.perf; if (now - p.t0 >= 1000) { p.fps = p.draws * 1000 / (now - p.t0); p.framesPerS = p.frames * 1000 / (now - p.t0); p.draws = 0; p.frames = 0; p.t0 = now; }
  requestAnimationFrame(frameLoop);
}

// ---------------------------------------------------------------- survol / selection
const TYPE_FR = { BOT: "Bot", NATION: "Nation", HUMAN: "Humain/IA" };
function pName(sid) { const p = V.roster.get(sid); return p ? (p.displayName || p.name) + " (#" + sid + ")" : "#" + sid; }
function playerLines(sid) {
  const p = V.roster.get(sid), r = V.rows.get(sid); if (!p || !r) return ["joueur #" + sid + " : indisponible"];
  const land = V.meta.numLandTiles, uc = V.ownerUnits.get(sid) || {}, inc = V.income.get(sid);
  const al = V.rel.alliances.filter((a) => a[0] === sid || a[1] === sid).map((a) => pName(a[0] === sid ? a[1] : a[0])), emb = V.rel.embargoes.filter((e) => e[0] === sid).map((e) => pName(e[1]));
  const out = V.rel.attacks.filter((a) => a[0] === sid), inn = V.rel.attacks.filter((a) => a[1] === sid);
  return [(sid === V.agentSid ? "[IA] " : "") + pName(sid), "Type : " + (TYPE_FR[p.type] || p.type) + " | " + (r[1] ? "vivant" : "ELIMINE"), "Tuiles : " + fmt(r[2]) + " (" + (100 * r[2] / land).toFixed(2) + " % de la terre)", "Troupes : " + fmt(r[3]) + " / max " + (r[5] < 0 ? "indisponible" : fmt(r[5])),
    "Or : " + fmt(r[4]), "Revenu observe : " + (inc === undefined ? "indisponible (mesure en cours)" : inc.toFixed(1) + " or/s") + " | cumul gagne : " + fmt(r[9]), "Commerce cumule : bateaux " + fmt(r[6]) + ", trains " + fmt(r[7]) + ", piraterie " + fmt(r[8]),
    "Unites : " + (Object.keys(uc).length ? Object.entries(uc).map(([k, v]) => v + " " + k).join(", ") : "aucune"), "Allies : " + (al.length ? al.join(", ") : "aucun"), "Embargos emis : " + (emb.length ? emb.length + " (" + emb.slice(0, 3).join(", ") + (emb.length > 3 ? "..." : "") + ")" : "aucun"),
    "Attaques sortantes : " + out.length + (out.length ? " (" + fmt(out.reduce((s, a) => s + a[2], 0)) + " troupes)" : "") + " | entrantes : " + inn.length + (r[10] ? " | TRAITRE" : "") + (r[13] ? " | immunise" : "")];
}
function unitLines(u) {
  const tn = V.meta.unitTypes[u[1]], x = u[3] % V.W, y = (u[3] / V.W) | 0, tt = u[7] >= 0 ? (u[7] % V.W) + "," + ((u[7] / V.W) | 0) : null;
  return [tn + " #" + u[0], "Proprietaire : " + pName(u[2]), "Position : " + x + "," + y + " | niveau " + u[4], "Troupes : " + (u[5] > 0 ? fmt(u[5]) : "indisponible/aucune"), "Points de vie : " + (u[6] >= 0 ? fmt(u[6]) : "indisponible (type sans vie)"),
    "Cible : " + (tt || "aucune/indisponible"), "Etat : " + (((u[8] & 1) ? "en construction " : "") + ((u[8] & 2) ? "marque pour suppression " : "") + ((u[8] & 4) ? "charge " : "") + ((u[8] & 16) ? "en rechargement" : "") || "actif")];
}
function unitAt(sx, sy, rad) {
  const [wx, wy] = toWorld(sx, sy), W = V.W, z = V.cam.z; let best = null, bd = rad * rad; const showS = $("chkStruct").checked, showB = $("chkBoats").checked, showM = $("chkMissiles").checked, showT = $("chkTrains").checked, types = V.meta.unitTypes;
  for (const u of V.units.values()) { const tn = types[u[1]], cl = CLASS[tn] || "s"; if ((cl === "s" && !showS) || (cl === "b" && !showB) || (cl === "m" && !showM) || (cl === "t" && !showT)) continue;
    const ux = u[3] % W + 0.5, uy = ((u[3] / W) | 0) + 0.5, dx = (ux - wx) * z, dy = (uy - wy) * z, d = dx * dx + dy * dy; const pri = cl === "m" ? 0.5 : 1; if (d * pri < bd) { bd = d * pri; best = u; } }
  return best;
}
function describeAt(sx, sy) {
  const u = unitAt(sx, sy, 10); if (u) return { kind: "unit", id: u[0], lines: unitLines(u) };
  const [wx, wy] = toWorld(sx, sy), x = Math.floor(wx), y = Math.floor(wy); if (x < 0 || y < 0 || x >= V.W || y >= V.H) return null; const i = y * V.W + x, o = V.owners[i] & 0x7fff, tb = V.terrain[i];
  if (o) return { kind: "player", sid: o, lines: playerLines(o).concat(["Tuile : " + x + "," + y]) };
  return { kind: "terrain", lines: [(tb & 128) ? "Terre neutre (non revendiquee)" : ((tb & 32) ? "Ocean" : "Eau interieure"), "Tuile : " + x + "," + y + (V.owners[i] & 0x8000 ? " | retombees radioactives" : "")] };
}
function onMove(e) {
  const r = cv.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top;
  if (V.drag) { const dx = sx - V.drag.x, dy = sy - V.drag.y; if (Math.abs(dx) + Math.abs(dy) > 3) V.drag.moved = true; if (V.drag.moved) { V.cam.x = V.drag.cx - dx / V.cam.z; V.cam.y = V.drag.cy - dy / V.cam.z; V.dirty = true; setFollow(null); } $("tip").hidden = true; return; }
  if (!V.connected) return; const d = describeAt(sx, sy), tip = $("tip"); V.hover = d;
  if (!d) { tip.hidden = true; return; } tip.textContent = d.lines.join("\n"); tip.hidden = false; const tw = tip.offsetWidth, th = tip.offsetHeight; tip.style.left = Math.min(sx + 14, r.width - tw - 4) + "px"; tip.style.top = Math.min(sy + 14, r.height - th - 4) + "px";
}
function setFollow(m) { V.follow = m; $("chkFollow").checked = m === "ia"; }
function select(s) { V.sel = s; V.dirty = true; showTab("sel"); renderSel(); }
cv.parentElement.addEventListener("mousemove", onMove); cv.parentElement.addEventListener("mouseleave", () => { $("tip").hidden = true; });
cv.parentElement.addEventListener("mousedown", (e) => { const r = cv.getBoundingClientRect(); V.drag = { x: e.clientX - r.left, y: e.clientY - r.top, cx: V.cam.x, cy: V.cam.y, moved: false }; });
window.addEventListener("mouseup", (e) => { const d = V.drag; V.drag = null; if (d && !d.moved && V.connected) { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; if (x >= 0 && y >= 0 && x < r.width && y < r.height) { const o = describeAt(x, y); if (o && o.kind !== "terrain") select(o.kind === "unit" ? { kind: "unit", id: o.id } : { kind: "player", sid: o.sid }); } } });
cv.parentElement.addEventListener("wheel", (e) => { e.preventDefault(); const r = cv.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1.25 : 0.8, e.clientX - r.left, e.clientY - r.top); }, { passive: false });

// ---------------------------------------------------------------- panneaux
function showTab(t) { for (const b of document.querySelectorAll("#tabs button")) b.classList.toggle("on", b.dataset.t === t); for (const s of document.querySelectorAll("aside section")) s.hidden = s.id !== "t_" + t; V.tab = t; renderPanels(true); }
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.t)));
function sw(sid) { return '<span class="sw" style="background:rgb(' + colorOf(sid).join(",") + ')"></span>'; }
function renderPlayers() {
  const f = $("plFilter").value.trim().toLowerCase(); let rows = [...V.rows.values()].filter((r) => r[11] || r[1]); const alive = rows.filter((r) => r[1]).length; rows.sort((a, b) => b[2] - a[2]);
  if (f) rows = rows.filter((r) => ((V.roster.get(r[0]) || {}).displayName || "").toLowerCase().includes(f)); const top = rows.slice(0, 150); const land = V.meta.numLandTiles;
  let h = '<div class="na">' + alive + " vivants / " + V.rows.size + " joueurs (moteur) - " + top.length + " affiches</div><table><tr><th>Pays</th><th>Type</th><th>Tuiles</th><th>%</th><th>Troupes</th><th>Or</th></tr>";
  for (const r of top) { const p = V.roster.get(r[0]) || {}; h += '<tr class="row ' + (r[0] === V.agentSid ? "me " : "") + (r[1] ? "" : "dead") + '" data-s="' + r[0] + '"><td>' + sw(r[0]) + esc(p.displayName || p.name || "#" + r[0]) + "</td><td>" + (TYPE_FR[p.type] || p.type || "?") + "</td><td>" + fmt(r[2]) + "</td><td>" + (100 * r[2] / land).toFixed(1) + "</td><td>" + fmt(r[3]) + "</td><td>" + fmt(r[4]) + "</td></tr>"; }
  $("plBox").innerHTML = h + "</table>"; for (const tr of $("plBox").querySelectorAll("tr.row")) tr.onclick = () => { const s = +tr.dataset.s; select({ kind: "player", sid: s }); setFollow("sel"); V.followZoomSet = true; V.cam.z = Math.max(V.cam.z, 3); };
}
function actText(a) {
  let s = a.type.replace(/_/g, " "); if (a.target_name) s += " -> " + a.target_name; if (a.frac !== null && a.frac !== undefined) s += " (" + Math.round(a.frac * 100) + " %" + (a.intent && a.intent.troops !== undefined ? " = " + fmt(a.intent.troops) + " troupes" : a.intent && a.intent.gold !== undefined ? " = " + fmt(a.intent.gold) + " or" : "") + ")";
  if (a.xy) s += " @" + a.xy.join(","); if (a.intent && a.intent.unit) s += " [" + a.intent.unit + "]"; if (!a.sent) s += " [NON ENVOYE : decodage impossible]"; return s;
}
function renderAI() {
  const sid = V.agentSid, r = V.rows.get(sid), ag = V.state && V.state.agent; let h = '<div class="card"><h3>Agent</h3><div class="kv"><b>Type</b><span>' + (ag ? (ag.kind === "checkpoint" ? "reseau neuronal (checkpoint)" : "agent scripte : " + ag.name) : "indisponible") + "</span>";
  if (ag && ag.kind === "checkpoint") h += "<b>Checkpoint</b><span>" + esc(ag.path.split(/[\\/]/).slice(-2).join("/")) + "</span><b>SHA-256</b><span>" + ag.sha256.slice(0, 16) + "...</span><b>Mise a jour</b><span>" + fmt(ag.update) + "</span><b>Architecture</b><span>" + esc(JSON.stringify(ag.arch)) + "</span><b>Decodage</b><span>" + (ag.sample ? "echantillonne" : "glouton") + "</span>";
  if (r) h += "<b>Etat</b><span>" + (r[1] ? "vivant" : "elimine") + " | tuiles " + fmt(r[2]) + " | troupes " + fmt(r[3]) + " | or " + fmt(r[4]) + "</span>"; const e = V.state && V.state.episode; if (e && e.over) h += "<b>Episode</b><span>" + esc(e.end) + " | " + e.steps + " decisions | retour " + e.return + "</span>";
  const rec = V.state && V.state.recording; h += "<b>Enregistrement</b><span>" + (rec ? esc(rec.role + " : " + rec.dir + " (" + rec.trajectory_type + ")") : "desactive") + "</span></div></div>";
  h += '<div class="card"><h3>Histogramme des actions decidees (depuis la connexion)</h3>' + (Object.keys(V.actHist).length ? Object.entries(V.actHist).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + " : " + v).join(" | ") : "aucune") + "</div>";
  h += '<div class="card"><h3>Dernieres decisions (la plus recente en haut)</h3>';
  for (const d of V.decisions.slice(-40).reverse()) { const ef = V.effects.get(d.step); h += '<div class="ev"><b>pas ' + d.step + "</b> <small>tick " + d.tick + (d.agent_ms !== undefined ? " | decision " + d.agent_ms + " ms" : "") + "</small><br>" + (d.actions.length ? d.actions.map((a) => esc(actText(a))).join("<br>") : "<span class=na>aucune action (STOP)</span>");
    h += "<br><small>" + (d.policy ? "log-prob " + d.policy.logp.toFixed(2) + " | valeur " + d.policy.value.toFixed(2) + " | entropie " + d.policy.entropy.toFixed(2) : "politique neuronale : indisponible (agent scripte)") + "</small>";
    h += "<br><small>" + (ef ? "effet observe : tuiles " + sgn(ef.dTiles) + ", troupes " + sgn(ef.dTroops) + ", or " + sgn(ef.dGold) + " | recompense " + ef.reward : "effet : en attente") + "</small></div>"; }
  $("t_ai").innerHTML = h + "</div>";
}
const sgn = (v) => (v === null || v === undefined ? "indisponible" : (v > 0 ? "+" : "") + fmt(v));
const EVT = { conquest: (e) => pName(e.conqueror) + " a ELIMINE/CONQUIS " + pName(e.conquered) + " (or capture " + fmt(e.gold) + ")", win: (e) => "VICTOIRE : " + JSON.stringify(e.winner), alliance_broken: (e) => pName(e.traitor) + " a TRAHI " + pName(e.betrayed), alliance_expired: (e) => "alliance expiree " + pName(e.a) + " / " + pName(e.b),
  alliance_request: (e) => pName(e.from) + " demande une alliance a " + pName(e.to), alliance_accepted: (e) => "alliance " + pName(e.from) + " + " + pName(e.to), alliance_rejected: (e) => pName(e.to) + " refuse " + pName(e.from), embargo_on: (e) => pName(e.from) + " embargo sur " + pName(e.to), embargo_off: (e) => pName(e.from) + " leve l'embargo sur " + pName(e.to),
  target: (e) => pName(e.from) + " designe " + pName(e.to), donate_gold: (e) => pName(e.from) + " donne " + fmt(e.amount) + " or a " + pName(e.to), donate_troops: (e) => pName(e.from) + " donne " + fmt(e.amount) + " troupes a " + pName(e.to), spawn_phase_end: () => "fin de la phase d'apparition", unit_incoming: (e) => "alerte : " + e.message + " (joueur " + pName(e.player) + ")", display: (e) => "message moteur : " + e.message + (e.params ? " " + JSON.stringify(e.params) : "") };
function renderEvents() { let h = '<div class="na">evenements EMIS par le moteur (mises a jour officielles par tick), les plus recents en haut</div>'; for (const e of V.events.slice(-200).reverse()) h += '<div class="ev"><small>tick ' + e.t + "</small> " + esc((EVT[e.k] ? EVT[e.k](e) : e.k + " " + JSON.stringify(e))) + "</div>"; $("t_events").innerHTML = h; }
function renderEnts() {
  const types = {}; for (const p of V.roster.values()) { const r = V.rows.get(p.sid); const k = p.type; types[k] = types[k] || { n: 0, alive: 0 }; types[k].n++; if (r && r[1]) types[k].alive++; }
  let h = '<div class="card"><h3>Unites actives (comptees par le moteur)</h3><table>' + Object.entries(V.counts).sort((a, b) => b[1] - a[1]).map(([k, v]) => "<tr><td>" + k + "</td><td>" + fmt(v) + "</td></tr>").join("") + "<tr><td><b>Total</b></td><td><b>" + fmt(V.nUnits) + "</b></td></tr></table></div>";
  h += '<div class="card"><h3>Joueurs</h3><table>' + Object.entries(types).map(([k, v]) => "<tr><td>" + (TYPE_FR[k] || k) + "</td><td>" + v.alive + " vivants / " + v.n + "</td></tr>").join("") + "</table></div>";
  h += '<div class="card"><h3>Relations</h3>alliances : ' + V.rel.alliances.length + " | embargos : " + V.rel.embargoes.length + " | attaques en cours : " + V.rel.attacks.length + " | designations : " + V.rel.targets.length + "</div>";
  h += '<div class="card"><h3>Indisponible dans le moteur / non expose</h3>Population ou travailleurs par pays, production detaillee et revenu instantane : non exposes (seuls troupes, or et or cumule le sont ; le revenu affiche est la variation observee de l\'or cumule). Points de vie : seulement pour les unites qui en ont.</div>';
  $("t_ents").innerHTML = h;
}
function renderSel() {
  const s = V.sel; if (!s) { $("t_sel").innerHTML = '<div class="na">Cliquez sur un pays ou une unite.</div>'; return; }
  let lines; if (s.kind === "unit") { const u = V.units.get(s.id); lines = u ? unitLines(u) : ["unite #" + s.id + " : detruite ou disparue"]; } else lines = playerLines(s.sid);
  $("t_sel").innerHTML = '<div class="card"><h3>Selection (suivie en direct)</h3><pre style="margin:0;white-space:pre-wrap">' + esc(lines.join("\n")) + '</pre><button id="bFollowSel">Suivre cette entite</button> <button id="bClear">Deselectionner</button></div>';
  $("bFollowSel").onclick = () => setFollow("sel"); $("bClear").onclick = () => { V.sel = null; if (V.follow === "sel") setFollow(null); renderSel(); V.dirty = true; };
}
function renderPerf() {
  const p = V.perf, lp = V.lastPerf || {}; $("t_perf").innerHTML = '<div class="card"><h3>Mesures du navigateur (reelles)</h3><div class="kv"><b>Images dessinees/s</b><span>' + p.fps.toFixed(1) + "</span><b>Temps de dessin (moy.)</b><span>" + p.drawMs.toFixed(1) + " ms</span><b>Images moteur recues/s</b><span>" + p.framesPerS.toFixed(1) + "</span><b>Application d'une image</b><span>" + p.applyMs.toFixed(1) + " ms</span><b>Carte</b><span>" + V.W + " x " + V.H + " = " + fmt(V.N) + " tuiles</span><b>Unites dessinees</b><span>" + (p.drawnUnits || 0) + " / " + V.nUnits + "</span><b>Zoom</b><span>" + V.cam.z.toFixed(2) + "</span><b>Extraction cote serveur</b><span>" + (lp.viewer_ms !== undefined ? lp.viewer_ms + " ms (demon " + lp.daemon_ms + " ms)" : "indisponible") + "</span></div></div>";
}
function renderPanels(force) { const t = V.tab || "players"; if (!V.connected) return; if (t === "players") renderPlayers(); else if (t === "ai") renderAI(); else if (t === "events") renderEvents(); else if (t === "ents") renderEnts(); else if (t === "sel") renderSel(); else if (t === "perf") renderPerf(); }
function updateHud() {
  if (!V.connected || !V.last) return; const l = V.last, w = l.win, land = V.meta.numLandTiles, thr = w.thresholdTenths / 10, need = Math.ceil(land * w.thresholdTenths / 1000); let top = null; for (const r of V.rows.values()) if (r[1] && (!top || r[2] > top[2])) top = r;
  const s = V.state || {}; $("hud").textContent = "tick " + l.tick + " (" + (l.tick / 10).toFixed(0) + " s de jeu) | pas " + (s.step ?? "?") + " | " + (l.spawnPhase ? "PHASE D'APPARITION" : "en jeu") + "\nvainqueur-seuil : " + thr.toFixed(1) + " % des tuiles terrestres (= " + fmt(need) + " tuiles)" + (top ? "\nen tete : " + pName(top[0]) + " " + fmt(top[2]) + " (" + (100 * top[2] / need).toFixed(0) + " % du seuil)" : "") + "\nentites : " + fmt(V.nUnits) + " unites | " + [...V.rows.values()].filter((r) => r[1]).length + " joueurs vivants";
  const wn = $("win"); if (w.winner) { wn.style.display = "block"; wn.textContent = "VICTOIRE confirmee par le moteur : " + (w.winner.kind === "player" ? pName(w.winner.sid) : w.winner.name); } else wn.style.display = "none";
}
function updateTopbar() {
  const s = V.state; if (!s) return; $("status").textContent = (s.status || "?") + (s.error ? " : ERREUR (voir console)" : "") + (V.connected ? " | seq " + V.seq : ""); if (s.error) { console.error(s.error); $("status").title = s.error; }
  $("btnPlay").textContent = s.paused ? "Lecture" : "Pause"; const sp = $("selSpeed"); if (sp.value !== String(s.speed) && document.activeElement !== sp && sp.querySelector('[value="' + s.speed + '"]')) sp.value = String(s.speed);
}
// ---------------------------------------------------------------- formulaire / controles
function buildTables() { }
function fillSpeeds(sel) { sel.innerHTML = [0.5, 1, 2, 4, 8, 16, 32, 64, 0].map((v) => '<option value="' + v + '">' + (v ? "x" + v : "maximum") + "</option>").join(""); }
async function post(path, body) { const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) }); return r.json(); }
async function initForm() {
  fillSpeeds($("selSpeed")); fillSpeeds($("fSpeed")); $("fSpeed").value = "8";
  const cfg = await (await fetch("/api/viewer/config")).json(); V.cfg = cfg;
  $("fMap").innerHTML = cfg.maps.map((m) => '<option value="' + m.id + '">' + m.id + (m.tiles ? " (" + (m.tiles / 1e6).toFixed(2) + " M tuiles)" : "") + "</option>").join(""); $("fMap").value = "Onion";
  $("fDiff").innerHTML = cfg.difficulties.map((d) => "<option>" + d + "</option>").join("");
  $("fAgent").innerHTML = cfg.ckpts.map((c) => '<option value="' + c.path + '">' + c.path + (c.sha256_present ? "" : " (SHA-256 absent)") + "</option>").join("") + Object.entries(cfg.scripts).map(([k, v]) => '<option value="' + k + '">' + v + "</option>").join(""); $("fAgent").value = cfg.default_agent;
  $("fAgent").onchange = showAgentInfo; showAgentInfo();
  $("btnStart").onclick = async () => {
    $("setupMsg").textContent = "demarrage (le premier lancement charge le modele)..."; const rec = $("fRec").value;
    if (rec === "train" && !confirm("Enregistrement ENTRAINEMENT : la trajectoire sera ecrite dans data/live/ (utilisable pour l'apprentissage). Continuer ?")) { $("setupMsg").textContent = ""; return; }
    const b = { map: $("fMap").value, bots: +$("fBots").value, difficulty: $("fDiff").value, nations: $("fNations").value, agent: $("fAgent").value, sample: $("fSample").value === "1", seed: $("fSeed").value || undefined, max_steps: +$("fMax").value, speed: +$("fSpeed").value, record: rec, compact: $("fCompact").checked || undefined, profile: $("fFfa").checked ? "public_ffa" : undefined };
    const r = await post("/api/game/start", b); $("setupMsg").textContent = r.error ? "ERREUR : " + r.error : "partie lancee"; if (!r.error) { V.connected = false; V.followZoomSet = false; setFollow("ia"); $("setup").open = false; setTimeout(resize, 50); }
  };
}
async function showAgentInfo() { const a = $("fAgent").value; if (!a.endsWith(".pt")) { $("agentInfo").textContent = "agent scripte : profil d'observation v2 (24 joueurs)"; return; } try { const p = await (await fetch("/api/viewer/profile?ckpt=" + encodeURIComponent(a))).json(); $("agentInfo").textContent = p.error ? "ERREUR : " + p.error : "architecture lue dans le checkpoint : n_players=" + p.n_players + ", agg=" + p.agg + " -> OFSI_OBS=" + p.env.OFSI_OBS + " (profil fixe dans le processus de jeu)"; } catch (e) { $("agentInfo").textContent = "profil indisponible"; } }
$("btnPlay").onclick = () => post("/api/game/control", { action: V.state && V.state.paused ? "play" : "pause" });
$("selSpeed").onchange = (e) => post("/api/game/control", { action: "speed", value: +e.target.value });
$("btnStop").onclick = () => post("/api/game/control", { action: "stop" });
$("chkFollow").onchange = (e) => { setFollow(e.target.checked ? "ia" : null); };
for (const id of ["chkStruct", "chkBoats", "chkMissiles", "chkTrains", "chkNames"]) $(id).onchange = () => (V.dirty = true);
$("btnZoomIn").onclick = () => zoomAt(1.4, cv.width / DPR / 2, cv.height / DPR / 2); $("btnZoomOut").onclick = () => zoomAt(0.7, cv.width / DPR / 2, cv.height / DPR / 2); $("btnFit").onclick = () => { setFollow(null); fitView(true); };
$("plFilter").oninput = () => renderPlayers();
window.addEventListener("resize", resize);
// utilitaires pour les tests automatises (lecture seule)
V.api = { toScreen, toWorld, describeAt, select, setFollow, playerLines, unitLines, rescan, aggUnits, zoomAt, resize, fitView };
resize(); initForm(); pollLoop(); stateLoop(); requestAnimationFrame(frameLoop); setInterval(() => { if (V.connected) { updateHud(); renderPanels(); } }, 500);
