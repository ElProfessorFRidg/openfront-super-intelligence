// VOIE RAPIDE de l'adaptateur (jamais le moteur) : memes resultats que la voie de reference, verifies par perf/diff_engine.py.
// Selection : OFSI_FAST non defini = "1" (DEFAUT) ; vide / "0" = voie de REFERENCE ; "1" = toutes les optimisations validees ; ou liste explicite, ex. "border,inter,land,grid,build".
//   border : un seul parcours de ma frontiere -> ensemble des proprietaires voisins (remplace me.sharesBorderWith(p) par joueur, O(autres x frontiere))
//   inter  : drapeaux d'interaction de state2 calcules par les MEMES methodes du joueur que GameRunner.playerActions, sans les calculs jetes (canAttack, sharesBorderWith, canEmbargoAll)
//   land   : composantes connexes de terre en cache par carte (terrain intact : waterVersion()==0), etiquetage sur masque contigu ; noyau natif optionnel (OFSI_NATIVE)
//   grid   : grid2 avec points d'echantillonnage (et leur nature terre/eau) precalcules par carte ; seule la propriete est relue
//   build  : candidats de construction via player.buildableUnits(tile, units) (exactement ce que playerActions renvoie dans buildableUnits) et sans copie [...me.tiles()]
//   spawn  : spawn_candidates en cache par carte quand AUCUNE tuile n'est possedee (le resultat ne depend alors que du terrain) ; sinon reference
//   view   : calculs de PRESENTATION du moteur (toUpdate par joueur et par tick, placeName, empaquetage des mises a jour) neutralises sur les prototypes (voir viewless.mts)
//   boat   : canBuildTransportShip de boatCandidates avec rejet anticipe des cibles non attaquables et memoire EXACTE de closestShoreByWater entre decisions (boatProbe)
//   lazy   : boatCandidates n'essaie que les cotes qui peuvent figurer dans la reponse, teste l'EXISTENCE du trajet sans le lisser, et ne calcule le depart exact que pour les candidats rendus (exige boat)
//   ghost  : pendant les requetes de candidats, pas de trace fantome des rails (previsualisation d'interface jamais lue) dans buildableUnits (withoutGhostRails)
// Toute optimisation qui depend d'un terrain intact retombe sur l'algorithme de reference des que le terrain a ete modifie (bombes : waterVersion()>0).
import { createRequire } from "module";
import { SpatialQuery } from "@openfront/engine/pathfinding/spatial/SpatialQuery";
import { targetTransportTile } from "@openfront/engine/game/TransportShipUtils";
import { UnitType } from "@openfront/engine-api/game/GameTypes";

const RAW = (process.env.OFSI_FAST ?? "1").trim();   // DEFAUT = "1" (toutes les optimisations validees) depuis 2026-12-02 ; OFSI_FAST=0 ou vide = voie de reference exacte
export const FAST_ALL = ["border", "inter", "land", "grid", "build", "spawn", "view", "boat", "ghost", "lazy"] as const;
const SEL = RAW === "" || RAW === "0" ? [] : RAW === "1" || RAW === "all" ? [...FAST_ALL] : RAW.split(",").map((s) => s.trim()).filter(Boolean);
for (const k of SEL) if (!(FAST_ALL as readonly string[]).includes(k)) throw new Error(`OFSI_FAST : optimisation inconnue « ${k} » (connues : ${FAST_ALL.join(",")})`);
const ON = new Set<string>(SEL);
export const fast = (k: (typeof FAST_ALL)[number]) => ON.has(k);
export const fastList = () => [...ON];
/** Les caches inter-parties (par carte) exigent des fichiers de carte NEUFS a chaque partie (cf. env.mts, OFSI_MAPCACHE_LEGACY). */
export const LEGACY_MAPCACHE = process.env.OFSI_MAPCACHE_LEGACY === "1";

// ---------------- noyau natif optionnel (Rust, N-API) : repli automatique sur TS s'il est absent ou desactive ----------------
let NATIVE: any = null; let nativeErr = "";
if ((process.env.OFSI_NATIVE ?? "") === "1") {
  try { NATIVE = createRequire(import.meta.url)(process.env.OFSI_NATIVE_PATH || new URL("../../../native/ofsi_kernels/ofsi_kernels.node", import.meta.url).pathname); }
  catch (e: any) { NATIVE = null; nativeErr = String(e?.message ?? e).slice(0, 200); }
}
export const nativeInfo = () => ({ requested: process.env.OFSI_NATIVE === "1", loaded: NATIVE !== null, error: nativeErr || null });

// ---------------- (border) proprietaires voisins de ma frontiere ----------------
/** smallID de tous les proprietaires (0 = personne/eau) adjacents (4-voisinage) a une tuile de MA frontiere.
 *  Equivalence exacte : PlayerImpl.sharesBorderWith(o) = « il existe b dans _borderTiles et n dans neighbors4(b) avec ownerID(n) == o.smallID() ». */
export function borderOwners(me: any, m: any): Set<number> {
  const s = new Set<number>(); const nb: number[] = [0, 0, 0, 0];
  for (const b of me.borderTiles()) { const n = m.neighbors4(b, nb); for (let i = 0; i < n; i++) s.add(m.ownerID(nb[i])); }
  return s;
}

// ---------------- (inter) drapeaux d'interaction ----------------
/** Meme contenu que GameRunner.playerActions(me, x(t), y(t), null).interaction pour une tuile t possedee par `other`. */
export function interaction(me: any, other: any) {
  return {
    canSendEmoji: me.canSendEmoji(other), canTarget: me.canTarget(other), canSendAllianceRequest: me.canSendAllianceRequest(other), canBreakAlliance: me.isAlliedWith(other),
    canDonateGold: me.canDonateGold(other), canDonateTroops: me.canDonateTroops(other), canEmbargo: !me.hasEmbargoAgainst(other), allianceInfo: me.allianceInfo(other) ?? undefined,
  };
}

// ---------------- (land) composantes connexes ----------------
export type LandComp = { comp: Int32Array; sizes: number[] };
/** Algorithme de REFERENCE (copie exacte de daemon.mts / cands.mts : pile, 4-voisinage, ordre de balayage ligne par ligne). */
export function landCompRef(m: any): LandComp {
  const W = m.width(), H = m.height(), comp = new Int32Array(W * H).fill(-1), sizes: number[] = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    if (!m.isLand(m.ref(x, y)) || comp[y * W + x] >= 0) continue;
    const id = sizes.length; let n = 0; const st = [y * W + x]; comp[y * W + x] = id;
    while (st.length) {
      const i = st.pop()!; n++; const cx = i % W, cy = (i / W) | 0;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = cx + dx, ny = cy + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
        const j = ny * W + nx; if (comp[j] < 0 && m.isLand(m.ref(nx, ny))) { comp[j] = id; st.push(j); }
      }
    }
    sizes.push(n);
  }
  return { comp, sizes };
}
/** Masque terre contigu (1 octet par tuile, ref = y*W + x). */
export function landMask(m: any): Uint8Array {
  const N = m.width() * m.height(), mask = new Uint8Array(N);
  for (let i = 0; i < N; i++) mask[i] = m.isLand(i) ? 1 : 0;
  return mask;
}
/** Etiquetage TS rapide sur masque : composantes numerotees dans l'ordre de leur premiere tuile en balayage ligne par ligne -> identique a landCompRef. */
export function labelTS(mask: Uint8Array, W: number, H: number): LandComp {
  const N = W * H, comp = new Int32Array(N).fill(-1), sizes: number[] = []; let st = new Int32Array(1024);
  for (let s = 0; s < N; s++) {
    if (!mask[s] || comp[s] >= 0) continue;
    const id = sizes.length; let n = 0, sp = 0; st[sp++] = s; comp[s] = id;
    while (sp) {
      const i = st[--sp]; n++; const cx = i % W;
      if (sp + 4 > st.length) { const t = new Int32Array(st.length * 2); t.set(st); st = t; }
      if (cx + 1 < W && comp[i + 1] < 0 && mask[i + 1]) { comp[i + 1] = id; st[sp++] = i + 1; }
      if (cx > 0 && comp[i - 1] < 0 && mask[i - 1]) { comp[i - 1] = id; st[sp++] = i - 1; }
      if (i + W < N && comp[i + W] < 0 && mask[i + W]) { comp[i + W] = id; st[sp++] = i + W; }
      if (i >= W && comp[i - W] < 0 && mask[i - W]) { comp[i - W] = id; st[sp++] = i - W; }
    }
    sizes.push(n);
  }
  return { comp, sizes };
}
export function labelNative(mask: Uint8Array, W: number, H: number): LandComp | null {
  if (!NATIVE) return null;
  const comp = new Int32Array(W * H); const sizes: Uint32Array = NATIVE.labelLand(mask, W, H, comp);
  return { comp, sizes: Array.from(sizes) };
}
const LAND_BY_MAP = new Map<string, LandComp>();
/** Composantes de la carte : cache par carte si le terrain est intact, sinon algorithme de reference. */
export function landCompFast(m: any, mapKey: string): LandComp {
  if (LEGACY_MAPCACHE || m.waterVersion() !== 0) return landCompRef(m);
  let c = LAND_BY_MAP.get(mapKey);
  if (!c) { const W = m.width(), H = m.height(), mask = landMask(m); c = labelNative(mask, W, H) ?? labelTS(mask, W, H); LAND_BY_MAP.set(mapKey, c); }
  return c;
}

// ---------------- (grid) grille grossiere grid2 ----------------
type GridPlan = { W: number; H: number; blk: number; gw: number; gh: number; n: Int32Array; land: Int32Array; start: Int32Array; refs: Int32Array };
const GRID_BY_MAP = new Map<string, GridPlan>();
function gridPlan(m: any, size: number): GridPlan {
  const W = m.width(), H = m.height(), blk = Math.max(1, Math.ceil(Math.max(W, H) / size)), gw = Math.ceil(W / blk), gh = Math.ceil(H / blk);
  const n = new Int32Array(gw * gh), land = new Int32Array(gw * gh), start = new Int32Array(gw * gh + 1), refs: number[] = [];
  for (let by = 0; by < gh; by++) for (let bx = 0; bx < gw; bx++) {
    const c = by * gw + bx; start[c] = refs.length;
    for (let y = by * blk; y < Math.min(H, (by + 1) * blk); y += 2) for (let x = bx * blk; x < Math.min(W, (bx + 1) * blk); x += 2) {
      const r = m.ref(x, y); n[c]++; if (!m.isLand(r)) continue; land[c]++; refs.push(r);
    }
  }
  start[gw * gh] = refs.length;
  return { W, H, blk, gw, gh, n, land, start, refs: Int32Array.from(refs) };
}
/** Meme sortie que la branche grid2 de reference de daemon.mts (memes operations flottantes, dans le meme ordre). null = utiliser la reference. */
export function grid2Fast(m: any, mapKey: string, size: number, meSmall: number | null, allies: Set<number>, useNative = true) {
  if (LEGACY_MAPCACHE || m.waterVersion() !== 0) return null;
  const key = `${mapKey}|${size}`; let p = GRID_BY_MAP.get(key);
  if (!p) { p = gridPlan(m, size); GRID_BY_MAP.set(key, p); }
  const data = new Float32Array(p.gw * p.gh * 4);
  const st = NATIVE && useNative ? (m as any).state : null;          // prototype natif : lit le tampon d'etat du moteur (LECTURE seule ; ownerID = state & 0xfff, hasOwner = ownerID != 0, cf. GameMapImpl)
  if (st instanceof Uint16Array && st.length === p.W * p.H) {
    const am = new Uint8Array(4096); for (const o of allies) if (o >= 0 && o < 4096) am[o] = 1;
    const cnt = new Int32Array(3 * p.gw * p.gh); NATIVE.gridCount(st, p.refs, p.start, meSmall ?? -1, am, cnt);
    for (let c = 0; c < p.gw * p.gh; c++) {
      const n = p.n[c], land = p.land[c], mine = cnt[3 * c], ally = cnt[3 * c + 1], foe = cnt[3 * c + 2];
      const i = c * 4; data[i] = n ? land / n : 0; data[i + 1] = n ? mine / n : 0; data[i + 2] = n ? ally / n : 0; data[i + 3] = n ? foe / n : 0;
    }
    return { gw: p.gw, gh: p.gh, blk: p.blk, data };
  }
  for (let c = 0; c < p.gw * p.gh; c++) {
    let mine = 0, ally = 0, foe = 0; const n = p.n[c], land = p.land[c];
    for (let k = p.start[c]; k < p.start[c + 1]; k++) {
      const r = p.refs[k];
      if (m.hasOwner(r)) { const o = m.ownerID(r); if (meSmall !== null && o === meSmall) mine++; else if (allies.has(o)) ally++; else foe++; }
    }
    const i = c * 4; data[i] = n ? land / n : 0; data[i + 1] = n ? mine / n : 0; data[i + 2] = n ? ally / n : 0; data[i + 3] = n ? foe / n : 0;
  }
  return { gw: p.gw, gh: p.gh, blk: p.blk, data };
}

// ---------------- (spawn) candidats d'apparition ----------------
const SPAWN_BY_MAP = new Map<string, number[]>();
/** getSpawnTiles ne lit que le terrain (isLand, isImpassable, BFS euclidien) et hasOwner : si personne ne possede de tuile et que le terrain est intact,
 *  le resultat est une fonction de (carte, stride, minTiles) -> cache. Sinon null (= appeler la reference). Copie renvoyee (l'appelant peut la modifier). */
export function spawnCandsFast(g: any, mapKey: string, stride: number, minTiles: number, compute: () => number[]): number[] {
  if (LEGACY_MAPCACHE || g.map().waterVersion() !== 0 || g.players().some((p: any) => p.numTilesOwned() > 0)) return compute();
  const key = `${mapKey}|${stride}|${minTiles}`; let c = SPAWN_BY_MAP.get(key);
  if (!c) { c = compute(); SPAWN_BY_MAP.set(key, c); }
  return c.slice();
}

// ---------------- (boat) canBuildTransportShip a resultat identique, moins de recherches de chemin ----------------
/** Remplace canBuildTransportShip(g, me, t) (TransportShipUtils du moteur) pour UN appel de boatCandidates (etat du jeu fige pendant l'appel). Meme valeur de retour :
 *  (1) quota de transports : meme test, calcule une fois ; (2) cible non attaquable (canAttackPlayer, lecture seule) : rejetee AVANT la recherche du rivage
 *      d'atterrissage (targetTransportTile, lecture seule hors caches internes du moteur) — l'original renvoie false dans ce cas quel que soit ce rivage ;
 *  (3) closestShoreByWater(me, dst) : reponse memorisee ENTRE decisions avec une cle EXACTE. SpatialQuery.findShoreByWater ne depend que de
 *      (liste ORDONNEE des tuiles de ma frontiere qui sont rivage+terre de la composante d'eau de dst, dst, terrain) et le terrain/graphe d'eau est couvert par
 *      (waterVersion, waterGraphVersion) — commentaires et code du moteur : la chaine d'eau ne lit que le terrain. La liste est recalculee a chaque appel et
 *      comparee element par element a celle memorisee ; toute difference vide la memoire de cette composante. En cas d'absence, on appelle la fonction du moteur. */
type LaunchEntry = { shores: Int32Array; launches: Map<number, number | null>; exists: Map<number, boolean>; water: number[] | null };
const LAUNCH = new WeakMap<object, { wv: number; gv: number; byComp: Map<number, LaunchEntry> }>();
export const boatStats = { calls: 0, skippedFriendly: 0, launchHit: 0, launchMiss: 0, quota: 0, existHit: 0, existMiss: 0 };
export function boatProbe(g: any, me: any) {
  const SQ: any = SpatialQuery, TTT: any = targetTransportTile, UT: any = UnitType;
  const quotaFull = me.unitCount(UT.TransportShip) >= g.config().boatMaxNumber();
  const canAtk = new Map<any, boolean>();
  let curShores: Map<number, number[]> | null = null;                 // composante d'eau -> rivages de ma frontiere, dans l'ordre de borderTiles()
  const wv = g.map().waterVersion(), gv = g.waterGraphVersion();
  let lc = LAUNCH.get(me);
  if (!lc || lc.wv !== wv || lc.gv !== gv) { lc = { wv, gv, byComp: new Map() }; LAUNCH.set(me, lc); }
  const checked = new Set<number>();                                  // composantes dont la liste memorisee a ete verifiee pendant CET appel
  /** Entree de la composante d'eau de dst, verifiee une fois par appel ; null = aucun depart possible (memes gardes que findShoreByWater). */
  const entry = (dst: number): LaunchEntry | null => {
    if (!g.isWater(dst) && !g.isShore(dst)) return null;              // memes gardes que findShoreByWater
    const tc = g.getWaterComponent(dst); if (tc === null) return null;
    if (!curShores) {
      curShores = new Map();
      me.borderTiles().forEach((t: number) => {
        if (!g.isShore(t) || !g.isLand(t)) return;
        const c = g.getWaterComponent(t); if (c === null) return;
        let a = curShores!.get(c); if (!a) { a = []; curShores!.set(c, a); } a.push(t);
      });
    }
    const cur = curShores.get(tc) ?? [];
    if (cur.length === 0) return null;
    let e = lc!.byComp.get(tc);
    if (!checked.has(tc)) {
      checked.add(tc);
      let same = !!e && e.shores.length === cur.length;
      if (same) for (let i = 0; i < cur.length; i++) if (e!.shores[i] !== cur[i]) { same = false; break; }
      if (!same) { e = { shores: Int32Array.from(cur), launches: new Map(), exists: new Map(), water: null }; lc!.byComp.set(tc, e); }
    }
    return e!;
  };
  const launch = (dst: number): number | null => {
    const e = entry(dst); if (e === null) return null;
    const k = e.launches.get(dst);
    if (k !== undefined) { boatStats.launchHit++; return k; }
    boatStats.launchMiss++;
    const r = new SQ(g).closestShoreByWater(me, dst);
    e.launches.set(dst, r); return r;
  };
  /** closestShoreByWater(me, dst) !== null, sans calculer le trajet final. Chaine du moteur (PathFinder.ts, buildWaterChain) :
   *  MiniMap(ShoreCoercing(Smoothing(ComponentCheck(HPA)))) puis refineStartTile. Lissage, remise a l'echelle et refineStartTile transforment un trajet non vide en
   *  trajet (ou tuile) non vide : la reponse est null SI ET SEULEMENT SI la conversion en eau echoue, aucune source n'est dans la composante, ou l'HPA rend null/vide.
   *  On appelle donc l'HPA du moteur avec les memes sources (sans doublons de tuile : sans effet sur l'existence ; le cas « plusieurs sources » reste une liste, car
   *  l'HPA traite differemment une source unique). Terrain modifie ou graphe absent : repli sur le calcul complet. */
  const hpa = wv === 0 ? g.miniWaterHPA() : null, graph = wv === 0 ? g.miniWaterGraph() : null;
  const direct = !!hpa && !!graph && graph.nodeCount >= 100;
  const mm = direct ? g.miniMap() : null, gm = g.map();
  const wet = (t: number): number => {                                // ShoreCoercingTransformer : tuile d'eau, sinon meilleure voisine d'eau (premiere en cas d'egalite), sinon -1
    if (mm.isWater(t)) return t;
    let best = -1, top = -1; const a: number[] = [0, 0, 0, 0], b: number[] = [0, 0, 0, 0], n = mm.neighbors4(t, a);
    for (let i = 0; i < n; i++) {
      if (!mm.isWater(a[i])) continue;
      let c = 0; const k = mm.neighbors4(a[i], b); for (let j = 0; j < k; j++) if (mm.isWater(b[j])) c++;
      if (c > top) { top = c; best = a[i]; }
    }
    return best;
  };
  const mini = (t: number): number => mm.ref(Math.floor(gm.x(t) / 2), Math.floor(gm.y(t) / 2));
  const exists = (dst: number): boolean => {
    const e = entry(dst); if (e === null) return false;
    const l = e.launches.get(dst); if (l !== undefined) { boatStats.existHit++; return l !== null; }
    const k = e.exists.get(dst); if (k !== undefined) { boatStats.existHit++; return k; }
    boatStats.existMiss++;
    let r: boolean;
    if (!direct) r = launch(dst) !== null;
    else {
      const to = wet(mini(dst));
      if (to === -1) r = false;
      else {
        if (e.water === null) { e.water = []; for (const s of e.shores) { const w = wet(mini(s)); if (w !== -1) e.water.push(w); } }
        const comp = graph.getComponentId(to), src = e.water.filter((w) => graph.getComponentId(w) === comp);
        if (src.length === 0) r = false;
        else {
          let from: number | number[] = src[0];
          if (src.length > 1) { const u = [...new Set(src)]; from = u.length > 1 ? u : [u[0], u[0]]; }
          const p = hpa.findPath(from, to); r = !!p && p.length > 0;
        }
      }
    }
    e.exists.set(dst, r); return r;
  };
  const landing = (t: number, other: any): number | null => {         // refus communs puis rivage d'atterrissage
    boatStats.calls++;
    if (quotaFull) { boatStats.quota++; return null; }
    if (other === me) return null;
    if (other.isPlayer()) {
      let ok = canAtk.get(other); if (ok === undefined) { ok = me.canAttackPlayer(other); canAtk.set(other, ok); }
      if (!ok) { boatStats.skippedFriendly++; return null; }
    }
    return TTT(g, me, t);
  };
  return {
    canBuild(t: number, other: any): number | false { const dst = landing(t, other); return dst === null ? false : launch(dst) ?? false; },
    /** canBuild(t, other) !== false */
    can(t: number, other: any): boolean { const dst = landing(t, other); return dst !== null && exists(dst); },
  };
}

// ---------------- (ghost) previsualisation des rails (interface seulement) ----------------
/** PlayerImpl.buildableUnits calcule, pour chaque City/Port/Factory constructible, rail.computeGhostRailPaths(...) : le TRACE FANTOME des rails affiche sous le
 *  curseur du joueur (A* de rail, memoire LRU de 32 entrees). L'adaptateur n'en lit jamais le resultat (champ ghostRailPaths ignore partout) ; la simulation
 *  n'appelle jamais buildableUnits (seul GameRunner, pour l'interface). Pendant UNE requete de candidats de l'adaptateur (jamais pendant un tick), on masque
 *  la methode par une propriete propre de l'instance qui renvoie [] ; elle est retiree aussitot apres (le prototype n'est pas touche). Effet : ghostRailPaths
 *  vaut [] au lieu du trace, et la memoire de traces (ghostPathsCache, non serialisee, lue seulement par computeGhostRailPaths) n'est pas alimentee. */
const NO_GHOST = (): number[][] => [];
export function withoutGhostRails<T>(g: any, f: () => T): T {
  const rail = g.railNetwork();
  if (Object.prototype.hasOwnProperty.call(rail, "computeGhostRailPaths")) return f();
  rail.computeGhostRailPaths = NO_GHOST;
  try { return f(); } finally { delete rail.computeGhostRailPaths; }
}

/** Cle de carte d'une partie (meme cle que MAP_CACHE de env.mts). */
export const mapKeyOf = (env: any) => `${env.gameStart.config.gameMap}|${env.gameStart.config.gameMapSize}`;
