// PERCEPTION PRE-APPARITION, profil « sv5 » (OPT-IN : seulement quand le client Python appelle `spawn_view` / `spawn_raw`, OFSI_SPAWNVIEW=v5).
// LECTURE SEULE : aucune ecriture dans le moteur, aucun tirage aleatoire, aucune execution ajoutee ; les commandes existantes ne sont PAS modifiees.
// Regle d'information (docs/PROGRAMME_PERCEPTION_MULTICOMPETENCES.md §4) : uniquement ce qu'un joueur humain voit a l'ecran pendant la phase d'apparition
//   (a) carte statique (terre/eau, relief, cotes, lacs/ocean) ;
//   (b) territoires DEJA apparus a ce tick, avec le type de leur proprietaire (BOT / NATION / HUMAN) et leur tuile d'apparition (centre visible du territoire) ;
//   (c) effectifs annonces par la configuration publique de la partie (nombre de bots configure, nombre de nations de la carte) : servent a distinguer
//       « inconnu (pas encore apparu) » de « absent ».
// JAMAIS : positions futures, RNG, cellules d'apparition des nations du manifeste (sauf opt-in explicite `prior: true`, canal separe, voir §4 du programme),
//   tuiles des joueurs non encore apparus, etat interne des executions.
// Toutes les sorties sont des ENTIERS (comptes de tuiles, distances en tuiles) : le code Python normalise, et l'oracle Python (ofsi/rl2/test_spawn_view.py)
// recalcule exactement les memes entiers depuis `spawn_raw` (entrees autorisees seulement).
import { TerrainType } from "@openfront/engine-api/game/GameTypes";
import type { OFEnv } from "./env.mts";

export const SV5_VERSION = "sv5.1";
export const R_WIN = [25, 50, 100, 200, 400];          // demi-cotes des fenetres carrees (tuiles) : terre, territoires visibles par type
export const G_DEPTH = [25, 50, 100, 200];              // profondeurs de chemin terrestre (BFS 4-voisinage) : aire neutre accessible et non disputee
export const COAST_MAX = 128;                           // distance terrestre a la cote plafonnee (128 = pas de cote a moins de 128 tuiles de chemin)
export const GEO_MAX = 400;                             // distance terrestre au territoire visible le plus proche plafonnee (401 = au-dela ou inaccessible)
export const LM_MIN = 40;                               // taille minimale (tuiles) d'une autre masse terrestre comptee comme atteignable par mer (meme seuil que spawn_candidates)
export const RCH = ["onmap", "land", "shore", "highland", "mountain", "ocean", "lake", "nation", "bot", "human", "cand", "prior"] as const;
const PT = ["NATION", "BOT", "HUMAN"];

type Static = { W: number; H: number; land: Uint8Array; pass: Uint8Array; shore: Uint8Array; oshore: Uint8Array; terr: Uint8Array; ocean: Uint8Array;
  lcomp: Int32Array; lsize: number[]; wcomp: Int32Array; wsize: number[]; ilLand: Int32Array; coast: Int32Array; lmReach: Map<number, { n: number; tiles: number; maxWater: number; ocean: number }> };
const STATIC = new Map<string, Static>();

/** Image integrale (W+1)x(H+1) d'un masque 0/1 : somme exacte sur une fenetre en O(1). */
function integral(mask: Uint8Array | ((i: number) => number), W: number, H: number): Int32Array {
  const I = new Int32Array((W + 1) * (H + 1)), f = typeof mask === "function" ? mask : (i: number) => mask[i];
  for (let y = 0; y < H; y++) { let row = 0; for (let x = 0; x < W; x++) { row += f(y * W + x); I[(y + 1) * (W + 1) + x + 1] = I[y * (W + 1) + x + 1] + row; } }
  return I;
}
function boxSum(I: Int32Array, W: number, H: number, x: number, y: number, r: number): number {
  const x0 = Math.max(0, x - r), y0 = Math.max(0, y - r), x1 = Math.min(W, x + r + 1), y1 = Math.min(H, y + r + 1), w = W + 1;
  return I[y1 * w + x1] - I[y0 * w + x1] - I[y1 * w + x0] + I[y0 * w + x0];
}
function boxArea(W: number, H: number, x: number, y: number, r: number): number {
  return (Math.min(W, x + r + 1) - Math.max(0, x - r)) * (Math.min(H, y + r + 1) - Math.max(0, y - r));
}
/** Composantes 4-connexes d'un masque ; etiquettes dans l'ordre de balayage (ligne par ligne) : reproductibles par l'oracle. */
function label(mask: Uint8Array, W: number, H: number): { comp: Int32Array; sizes: number[] } {
  const comp = new Int32Array(W * H).fill(-1), sizes: number[] = [], st = new Int32Array(W * H);
  for (let s = 0; s < W * H; s++) {
    if (!mask[s] || comp[s] >= 0) continue;
    const id = sizes.length; let n = 0, sp = 0; st[sp++] = s; comp[s] = id;
    while (sp) {
      const i = st[--sp]; n++; const x = i % W;
      if (x + 1 < W && mask[i + 1] && comp[i + 1] < 0) { comp[i + 1] = id; st[sp++] = i + 1; }
      if (x > 0 && mask[i - 1] && comp[i - 1] < 0) { comp[i - 1] = id; st[sp++] = i - 1; }
      if (i + W < W * H && mask[i + W] && comp[i + W] < 0) { comp[i + W] = id; st[sp++] = i + W; }
      if (i >= W && mask[i - W] && comp[i - W] < 0) { comp[i - W] = id; st[sp++] = i - W; }
    }
    sizes.push(n);
  }
  return { comp, sizes };
}
/** BFS multi-sources 4-voisinage sur `pass` ; dist plafonnee a cap (cap+1 = non atteint). */
function bfsMulti(srcs: number[], pass: Uint8Array, W: number, H: number, cap: number): Int32Array {
  const d = new Int32Array(W * H).fill(cap + 1), q = new Int32Array(W * H); let h = 0, t = 0;
  for (const s of srcs) if (d[s] > 0) { d[s] = 0; q[t++] = s; }
  while (h < t) {
    const i = q[h++], di = d[i]; if (di >= cap) continue; const x = i % W;
    const nb = [x + 1 < W ? i + 1 : -1, x > 0 ? i - 1 : -1, i + W < W * H ? i + W : -1, i >= W ? i - W : -1];
    for (const j of nb) if (j >= 0 && pass[j] && d[j] > di + 1) { d[j] = di + 1; q[t++] = j; }
  }
  return d;
}

function buildStatic(env: OFEnv, key: string): Static {
  const g: any = env.game, m = g.map(), W = m.width(), H = m.height(), N = W * H;
  const land = new Uint8Array(N), pass = new Uint8Array(N), shore = new Uint8Array(N), oshore = new Uint8Array(N), terr = new Uint8Array(N), ocean = new Uint8Array(N), water = new Uint8Array(N);
  for (let i = 0; i < N; i++) {
    const r = m.ref(i % W, (i / W) | 0), L = m.isLand(r);
    land[i] = L ? 1 : 0; pass[i] = L && !m.isImpassable(r) ? 1 : 0; water[i] = L ? 0 : 1;
    if (L) { shore[i] = m.isShore(r) ? 1 : 0; oshore[i] = m.isOceanShore(r) ? 1 : 0; const tt = m.terrainType(r); terr[i] = tt === TerrainType.Highland ? 1 : tt === TerrainType.Mountain ? 2 : 0; }
    else ocean[i] = m.isOcean(r) ? 1 : 0;
  }
  const L = label(land, W, H), Wc = label(water, W, H);
  const coastSrc: number[] = []; for (let i = 0; i < N; i++) if (shore[i]) coastSrc.push(i);
  const coast = bfsMulti(coastSrc, land, W, H, COAST_MAX);      // chemin sur la TERRE (relief compris) jusqu'a la cote la plus proche
  // connectivite maritime par masse terrestre : composantes d'eau adjacentes (4-voisinage) -> autres masses (>= LM_MIN tuiles) qui touchent ces eaux
  const lmW = new Map<number, Set<number>>(), wLm = new Map<number, Set<number>>();
  for (let i = 0; i < N; i++) {
    if (!land[i]) continue; const x = i % W;
    for (const j of [x + 1 < W ? i + 1 : -1, x > 0 ? i - 1 : -1, i + W < N ? i + W : -1, i >= W ? i - W : -1]) {
      if (j < 0 || land[j]) continue; const lc = L.comp[i], wc = Wc.comp[j];
      (lmW.get(lc) ?? lmW.set(lc, new Set()).get(lc)!).add(wc); (wLm.get(wc) ?? wLm.set(wc, new Set()).get(wc)!).add(lc);
    }
  }
  const lmReach = new Map<number, { n: number; tiles: number; maxWater: number; ocean: number }>();
  for (const [lc, ws] of lmW) {
    const others = new Set<number>(); let maxWater = 0, oc = 0;
    for (const wc of ws) { maxWater = Math.max(maxWater, Wc.sizes[wc]); for (const o of wLm.get(wc)!) if (o !== lc && L.sizes[o] >= LM_MIN) others.add(o); }
    let tiles = 0; for (const o of others) tiles += L.sizes[o];
    lmReach.set(lc, { n: others.size, tiles, maxWater, ocean: oc });
  }
  // ocean : une composante d'eau est « oceanique » si au moins une de ses tuiles l'est (moteur : isOcean)
  const wOcean = new Uint8Array(Wc.sizes.length); for (let i = 0; i < N; i++) if (ocean[i]) wOcean[Wc.comp[i]] = 1;
  for (const [lc, ws] of lmW) { let oc = 0; for (const wc of ws) if (wOcean[wc]) oc = 1; lmReach.get(lc)!.ocean = oc; }
  const s: Static = { W, H, land, pass, shore, oshore, terr, ocean, lcomp: L.comp, lsize: L.sizes, wcomp: Wc.comp, wsize: Wc.sizes, ilLand: integral(land, W, H), coast, lmReach };
  STATIC.set(key, s); return s;
}
function getStatic(env: OFEnv): Static {
  const g: any = env.game, m = g.map(), key = `${(env as any).gameStart?.config?.gameMap}|${(env as any).gameStart?.config?.gameMapSize}|${m.width()}x${m.height()}|w${m.waterVersion()}`;
  return STATIC.get(key) ?? buildStatic(env, key);
}

/** Proprietaires VISIBLES a ce tick : joueurs apparus (tuiles > 0). Retourne smallID -> {type, spawn tile, tuiles}. */
function visible(env: OFEnv) {
  const g: any = env.game, vis = new Map<number, { type: number; spawn: number | null; tiles: number; id: string }>();
  for (const p of g.players() as any[]) {
    const n = p.numTilesOwned(); if (n <= 0) continue;
    const ty = PT.indexOf(String(p.type()).toUpperCase());
    vis.set(p.smallID(), { type: ty < 0 ? 2 : ty, spawn: p.spawnTile?.() ?? null, tiles: n, id: p.id() });
  }
  return vis;
}

/** Entrees AUTORISEES brutes (oracle de test, petites cartes) : terrain, proprietaires visibles, types ; aucune autre information. */
export function spawnRaw(env: OFEnv) {
  const g: any = env.game, m = g.map(), W = m.width(), H = m.height(), N = W * H, s = getStatic(env), vis = visible(env);
  const own = new Int32Array(N); for (let i = 0; i < N; i++) { const r = m.ref(i % W, (i / W) | 0); if (m.hasOwner(r)) { const o = m.ownerID(r); own[i] = vis.has(o) ? o : 0; } }
  const b64 = (a: ArrayBufferView) => Buffer.from(a.buffer, a.byteOffset, a.byteLength).toString("base64");
  return { W, H, tick: env.tick, land: b64(s.land), pass: b64(s.pass), shore: b64(s.shore), oshore: b64(s.oshore), terr: b64(s.terr), ocean: b64(s.ocean), own: b64(own),
    players: [...vis.entries()].map(([sid, v]) => ({ sid, type: v.type, spawn: v.spawn, tiles: v.tiles })) };
}

/** Vue d'apparition sv5 pour une liste de tuiles candidates (ordre conserve ; chaque ligne ne depend QUE de sa tuile et de l'etat visible). */
export function spawnView(env: OFEnv, opts: { tiles: number[]; size?: number; prior?: boolean; depthMax?: number }) {
  const t0 = performance.now(), g: any = env.game, m = g.map(), s = getStatic(env), W = s.W, H = s.H, N = W * H, vis = visible(env);
  const tS = performance.now();
  // ---- proprietaires visibles par type : masques, images integrales, distance terrestre au territoire visible le plus proche ----
  const ownT = [new Uint8Array(N), new Uint8Array(N), new Uint8Array(N)], owned = new Uint8Array(N), srcs: number[] = [];
  for (let i = 0; i < N; i++) {
    if (!s.land[i]) continue; const r = m.ref(i % W, (i / W) | 0); if (!m.hasOwner(r)) continue;
    const v = vis.get(m.ownerID(r)); if (!v) continue;                     // proprietaire non visible (impossible en pratique : tuiles > 0) -> ignore
    ownT[v.type][i] = 1; owned[i] = 1; if (s.pass[i]) srcs.push(i);
  }
  const ilT = ownT.map((a) => integral(a, W, H));
  const dOwn = srcs.length ? bfsMulti(srcs, s.pass, W, H, GEO_MAX) : null;
  const tD = performance.now();
  const sp: { type: number; x: number; y: number }[] = [];
  for (const v of vis.values()) if (v.spawn !== null && v.spawn !== undefined) sp.push({ type: v.type, x: m.x(v.spawn), y: m.y(v.spawn) });
  // ---- par candidat ----
  const DM = Math.min(opts.depthMax ?? G_DEPTH[G_DEPTH.length - 1], G_DEPTH[G_DEPTH.length - 1]);
  const dC = new Int32Array(N).fill(-1), q = new Int32Array(N), touched: number[] = [];
  const rows: number[][] = [];
  for (const t of opts.tiles) {
    const x = t % W, y = (t / W) | 0, i = y * W + x, row: number[] = [];
    // statique (S) : relief, cote, masse, distance a la cote, terre par fenetre, connectivite maritime
    const lc = s.lcomp[i], rc = s.lmReach.get(lc) ?? { n: 0, tiles: 0, maxWater: 0, ocean: 0 };
    row.push(s.land[i], s.terr[i], s.shore[i], s.oshore[i], lc >= 0 ? s.lsize[lc] : 0, s.coast[i]);
    for (const r of R_WIN) row.push(boxSum(s.ilLand, W, H, x, y, r), boxArea(W, H, x, y, r));
    row.push(rc.n, rc.tiles, rc.maxWater, rc.ocean);
    // dynamique (D) : territoires visibles par type et par fenetre ; joueurs visibles (tuile d'apparition) par fenetre ; plus proche par type (euclidien, au carre)
    for (const r of R_WIN) for (let k = 0; k < 3; k++) row.push(boxSum(ilT[k], W, H, x, y, r));
    for (const r of R_WIN) for (let k = 0; k < 3; k++) row.push(sp.reduce((a, p) => a + (p.type === k && Math.abs(p.x - x) <= r && Math.abs(p.y - y) <= r ? 1 : 0), 0));
    for (let k = 0; k < 3; k++) row.push(sp.reduce((a, p) => p.type === k ? Math.min(a, (p.x - x) ** 2 + (p.y - y) ** 2) : a, -1 >>> 1));
    row.push(owned[i], dOwn ? dOwn[i] : GEO_MAX + 1);
    // chemin terrestre depuis le candidat a travers la terre NEUTRE praticable : aire accessible par profondeur, aire « non disputee » (strictement plus proche de moi
    // que de tout territoire visible, par chemin terrestre), et repartition directionnelle (E, N, O, S) de l'aire non disputee a la profondeur maximale
    const acc = new Array(G_DEPTH.length).fill(0), unc = new Array(G_DEPTH.length).fill(0), quad = [0, 0, 0, 0];
    if (s.pass[i] && !owned[i]) {
      let h = 0, tl = 0; dC[i] = 0; q[tl++] = i; touched.push(i);
      while (h < tl) {
        const a = q[h++], da = dC[a], ax = a % W, ay = (a / W) | 0;
        const free = !dOwn || da < dOwn[a];
        for (let k = 0; k < G_DEPTH.length; k++) if (da <= G_DEPTH[k]) { acc[k]++; if (free) unc[k]++; }
        if (free && da <= DM) { const dx = ax - x, dy = ay - y; if (dx !== 0 || dy !== 0) { if (dx > 0 && Math.abs(dy) <= dx) quad[0]++; else if (dy < 0 && Math.abs(dx) <= -dy) quad[1]++; else if (dx < 0 && Math.abs(dy) <= -dx) quad[2]++; else quad[3]++; } }
        if (da >= DM) continue;
        for (const j of [ax + 1 < W ? a + 1 : -1, ax > 0 ? a - 1 : -1, a + W < N ? a + W : -1, a >= W ? a - W : -1])
          if (j >= 0 && dC[j] < 0 && s.pass[j] && !owned[j]) { dC[j] = da + 1; q[tl++] = j; touched.push(j); }
      }
      for (const j of touched) dC[j] = -1; touched.length = 0;
    }
    row.push(...acc, ...unc, ...quad);
    rows.push(row);
  }
  const tC = performance.now();
  // ---- trame 32x32 (meme reseau de cellules que grid2/views4 V1 : blk carre, coin haut-gauche) : comptes EXACTS de tuiles par cellule ----
  const size = opts.size ?? 32, blk = Math.max(1, Math.ceil(Math.max(W, H) / size)), gw = Math.ceil(W / blk), gh = Math.ceil(H / blk), NC = RCH.length;
  const ras = new Int32Array(gw * gh * NC);
  for (let i = 0; i < N; i++) {
    const c = (((((i / W) | 0) / blk) | 0) * gw + (((i % W) / blk) | 0)) * NC;
    ras[c]++;
    if (s.land[i]) { ras[c + 1]++; if (s.shore[i]) ras[c + 2]++; if (s.terr[i] === 1) ras[c + 3]++; else if (s.terr[i] === 2) ras[c + 4]++; for (let k = 0; k < 3; k++) if (ownT[k][i]) ras[c + 7 + k]++; }
    else if (s.ocean[i]) ras[c + 5]++; else ras[c + 6]++;
  }
  for (const t of opts.tiles) { const x = t % W, y = (t / W) | 0; ras[(((y / blk) | 0) * gw + ((x / blk) | 0)) * NC + 10]++; }
  let prior: number[][] | null = null;
  if (opts.prior) {        // OPT-IN, canal SEPARE : cellules d'apparition des nations du manifeste PUBLIC de la carte (donnee statique) ; legitimite = decision du proprietaire (§4)
    prior = [];
    for (const nt of (g.nations?.() ?? []) as any[]) { const c = nt.spawnCell; if (!c) continue; prior.push([c.x, c.y]); const cx = Math.min(gw - 1, (c.x / blk) | 0), cy = Math.min(gh - 1, (c.y / blk) | 0); ras[(cy * gw + cx) * NC + 11]++; }
  }
  const cnt = [0, 0, 0]; for (const v of vis.values()) cnt[v.type]++;
  const cfg: any = g.config(), nNations = cfg.spawnNations?.() ? ((g.nations?.() ?? []) as any[]).length : 0;
  return {
    version: SV5_VERSION, W, H, tick: env.tick, spawnPhase: g.inSpawnPhase(), landTotal: s.lsize.reduce((a, b) => a + b, 0),
    visible: cnt, expected: [nNations, cfg.bots?.() ?? 0, null],           // effectifs ANNONCES (configuration publique) ; humains : inconnu (null)
    R_WIN, G_DEPTH, COAST_MAX, GEO_MAX, LM_MIN, rch: RCH, rows,
    raster: { gw, gh, blk, data: Array.from(ras) }, prior,
    ms: { static: +(tS - t0).toFixed(2), owners_bfs: +(tD - tS).toFixed(2), cands: +(tC - tD).toFixed(2), raster: +(performance.now() - tC).toFixed(2), total: +(performance.now() - t0).toFixed(2) },
  };
}
