// PROFIL D'OBSERVATION v4 (OPT-IN : seulement quand le client Python l'appelle, OFSI_OBS=v4) + SUIVI DES TRANSPORTS (OPT-IN).
// LECTURE SEULE : aucune ecriture dans le moteur, aucun tirage aleatoire, aucune execution ajoutee. Les commandes existantes (state2, grid2, cands, ...) ne sont PAS modifiees :
// sans appel a `views4` / `boat_track`, l'adaptateur se comporte exactement comme avant (verifie par perf/diff_engine.py --snaphash, voir docs/OBS_LIMITS.md).
// Regle : uniquement ce qu'un joueur humain voit a l'ecran (carte, territoires, structures et navires de TOUS les joueurs, positions) ;
// PAS de troupes a bord des transports adverses, PAS de sante des navires, PAS de cibles/routes des unites adverses.
import { UnitType } from "@openfront/engine-api/game/GameTypes";
import type { OFEnv } from "./env.mts";
import { playerOf } from "./observe.mts";
import { landComp } from "./cands.mts";

/** Canaux par cellule (V1 complementaire, V2 regionale, V3 locale) ; valeurs dans [0, 1]. Ordre = contrat avec ofsi/rl2/space.py (V4_CH). */
export const V4_CH = ["onmap", "land", "shore", "mine", "ally", "hostile", "neutral", "my_landmass", "my_water",
  "my_struct", "hostile_struct", "my_port", "hostile_port", "my_ships", "hostile_warship", "hostile_transport", "map_x", "map_y", "scale"] as const;
const NCH = V4_CH.length;
const STRUCTS = new Set<string>([UnitType.City, UnitType.DefensePost, UnitType.Factory, UnitType.SAMLauncher, UnitType.MissileSilo]);
const NAVAL_T = [UnitType.Warship, UnitType.TransportShip, UnitType.TradeShip, UnitType.Port] as const;
const RASTER_T = [UnitType.City, UnitType.DefensePost, UnitType.Factory, UnitType.SAMLauncher, UnitType.MissileSilo, UnitType.Port, UnitType.Warship, UnitType.TransportShip] as const;

// ---- composante d'eau par tuile : memoire par partie, invalidee par (waterVersion, waterGraphVersion) (memes cles que fast.mts boatProbe) ----
const WMEMO = new WeakMap<object, { wv: number; gv: number; arr: Int32Array }>();
function waterComp(g: any): (t: number) => number {
  const m = g.map(), wv = m.waterVersion(), gv = g.waterGraphVersion();
  let e = WMEMO.get(g);
  if (!e || e.wv !== wv || e.gv !== gv) { e = { wv, gv, arr: new Int32Array(m.width() * m.height()).fill(-2) }; WMEMO.set(g, e); }
  const arr = e.arr;
  return (t: number) => { let c = arr[t]; if (c === -2) { const r = g.getWaterComponent(t); c = r === null ? -1 : r; arr[t] = c; } return c; };
}

type Ctx = { g: any; m: any; W: number; H: number; meSmall: number; allies: Set<number>; comp: Int32Array; myLand: Set<number>; myWater: Set<number>; wc: (t: number) => number };
type View = { x0: number; y0: number; cell: number; gw: number; gh: number; ns: number; data: Float32Array; cnt: Int32Array };

function mkView(x0: number, y0: number, cell: number, gw: number, gh: number): View {
  const ns = Math.min(4, Math.max(1, Math.ceil(cell)));
  return { x0, y0, cell, gw, gh, ns, data: new Float32Array(gw * gh * NCH), cnt: new Int32Array(gw * gh * 7) };
}

/** Echantillonnage regulier ns x ns points par cellule (centres de sous-cellules) ; fractions rapportees au nombre TOTAL de points (onmap = part sur la carte). */
function sample(c: Ctx, v: View) {
  const { m, W, H, meSmall, allies, comp, myLand, myWater, wc } = c, ns = v.ns, N = ns * ns, mx = Math.max(W, H);
  for (let cy = 0; cy < v.gh; cy++) for (let cx = 0; cx < v.gw; cx++) {
    let nIn = 0, land = 0, shore = 0, mine = 0, ally = 0, hos = 0, neu = 0, myl = 0, myw = 0;
    for (let sy = 0; sy < ns; sy++) {
      const y = Math.floor(v.y0 + (cy + (sy + 0.5) / ns) * v.cell); if (y < 0 || y >= H) continue;
      for (let sx = 0; sx < ns; sx++) {
        const x = Math.floor(v.x0 + (cx + (sx + 0.5) / ns) * v.cell); if (x < 0 || x >= W) continue;
        nIn++; const r = m.ref(x, y);
        if (m.isLand(r)) {
          land++; if (m.isShore(r)) shore++; if (myLand.has(comp[y * W + x])) myl++;
          if (m.hasOwner(r)) { const o = m.ownerID(r); if (o === meSmall) mine++; else if (allies.has(o)) ally++; else hos++; } else neu++;
        } else { const w = wc(r); if (w >= 0 && myWater.has(w)) myw++; }
      }
    }
    const b = (cy * v.gw + cx) * NCH, d = v.data;
    d[b] = nIn / N; d[b + 1] = land / N; d[b + 2] = shore / N; d[b + 3] = mine / N; d[b + 4] = ally / N; d[b + 5] = hos / N; d[b + 6] = neu / N; d[b + 7] = myl / N; d[b + 8] = myw / N;
    d[b + 16] = Math.min(1, Math.max(0, (v.x0 + (cx + 0.5) * v.cell) / W)); d[b + 17] = Math.min(1, Math.max(0, (v.y0 + (cy + 0.5) * v.cell) / H)); d[b + 18] = Math.min(1, v.cell / mx);
  }
}

/** Comptes d'unites par cellule -> canaux 9..15, echelle log : min(1, log1p(n)/log(9)). */
function finishUnits(v: View) {
  const L = Math.log(9);
  for (let i = 0; i < v.gw * v.gh; i++) for (let k = 0; k < 7; k++) { const n = v.cnt[i * 7 + k]; if (n) v.data[i * NCH + 9 + k] = Math.min(1, Math.log1p(n) / L); }
}

function q8(a: Float32Array): string {
  const u = new Uint8Array(a.length); for (let i = 0; i < a.length; i++) u[i] = Math.max(0, Math.min(255, Math.round(a[i] * 255)));
  return Buffer.from(u).toString("base64");
}

/** Vues v4. opts.loc = [x, y] centre de la vue locale (choisi cote Python a partir d'informations observables : front visible / cote cible) ; opts.locSide (tuiles, defaut 64) ; opts.maxNaval (defaut 64). */
export function views4(env: OFEnv, agentIdx: number, opts: { loc?: [number, number] | null; locSide?: number; maxNaval?: number; size?: number } = {}) {
  const g: any = env.game, m = g.map(), W = m.width(), H = m.height(), me: any = playerOf(env, agentIdx);
  const range = g.config().warshipTargettingRange();
  if (!me || !me.isAlive()) return { W, H, range, nch: NCH, ch: V4_CH, alive: false };
  const meSmall = me.smallID(), allies = new Set<number>(me.allies().map((a: any) => a.smallID()));
  const { comp } = landComp(env); const wc = waterComp(g);
  const myLand = new Set<number>(), myWater = new Set<number>();
  let bx0 = W, by0 = H, bx1 = -1, by1 = -1;
  for (const t of me.borderTiles()) {                       // la boite englobante de mon territoire = celle de ma frontiere
    const x = m.x(t), y = m.y(t); if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (y < by0) by0 = y; if (y > by1) by1 = y;
    myLand.add(comp[y * W + x]);
    if (m.isShore(t)) { const w = wc(t); if (w >= 0) myWater.add(w); }
  }
  const has = bx1 >= 0; const cxm = has ? (bx0 + bx1) / 2 : W / 2, cym = has ? (by0 + by1) / 2 : H / 2;
  const c: Ctx = { g, m, W, H, meSmall, allies, comp, myLand, myWater, wc };
  // V1 : MEME reseau de cellules que grid2 (blk carre, proportions de la carte conservees, coin haut-gauche)
  const size = opts.size ?? 32, blk = Math.max(1, Math.ceil(Math.max(W, H) / size));
  const v1 = mkView(0, 0, blk, Math.ceil(W / blk), Math.ceil(H / blk));
  // V2 : regionale, carre centre sur la boite de mon territoire + 50 % de marge, cote >= 64 tuiles, <= max(W, H)
  const side2 = Math.min(Math.max(W, H), Math.max(64, 1.5 * Math.max(bx1 - bx0 + 1, by1 - by0 + 1, 1)));
  const v2 = mkView(cxm - side2 / 2, cym - side2 / 2, side2 / 32, 32, 32);
  // V3 : locale (2 tuiles par cellule par defaut), centree sur le point d'interet fourni (sinon centre de mon territoire)
  const side3 = Math.min(Math.max(W, H), opts.locSide ?? 64), lc = opts.loc ?? [cxm, cym];
  const v3 = mkView(lc[0] - side3 / 2, lc[1] - side3 / 2, side3 / 32, 32, 32);
  const views = [v1, v2, v3];
  for (const v of views) sample(c, v);
  // unites visibles (toutes : l'interface humaine les affiche) -> trame + liste navale
  const naval: any[] = [], warships: number[][] = [];
  for (const u of g.units(RASTER_T as any) as any[]) {
    if (!u.isActive()) continue;
    const o = u.owner(), os = o.smallID(), mine = os === meSmall, ally = !mine && allies.has(os), ty = u.type();
    let k = -1;
    if (STRUCTS.has(ty)) k = mine ? 0 : (ally ? -1 : 1);
    else if (ty === UnitType.Port) k = mine ? 2 : (ally ? -1 : 3);
    else if (ty === UnitType.Warship) k = mine ? 4 : (ally ? -1 : 5);
    else if (ty === UnitType.TransportShip) k = mine ? 4 : (ally ? -1 : 6);
    const t = u.tile(), x = m.x(t), y = m.y(t);
    if (k >= 0) for (const v of views) {
      const cx = Math.floor((x - v.x0) / v.cell), cy = Math.floor((y - v.y0) / v.cell);
      if (cx >= 0 && cy >= 0 && cx < v.gw && cy < v.gh) v.cnt[(cy * v.gw + cx) * 7 + k]++;
    }
    if (ty === UnitType.Warship) warships.push([x, y, mine ? 0 : ally ? 1 : 2]);
  }
  for (const v of views) finishUnits(v);
  // liste navale (V4) : navires de guerre, transports, navires marchands, ports de TOUS les joueurs ; tri : priorite de categorie puis distance au centre de mon territoire
  const NT: Record<string, number> = { [UnitType.Warship]: 0, [UnitType.TransportShip]: 1, [UnitType.TradeShip]: 2, [UnitType.Port]: 3 };
  for (const u of g.units(NAVAL_T as any) as any[]) {
    if (!u.isActive()) continue;
    const o = u.owner(), os = o.smallID(), rel = os === meSmall ? 0 : allies.has(os) ? 1 : 2, ti = NT[u.type()], t = u.tile(), x = m.x(t), y = m.y(t);
    const pri = rel === 2 ? [0, 1, 6, 4][ti] : rel === 0 ? [2, 3, 7, 5][ti] : [8, 9, 10, 11][ti];
    naval.push({ k: pri * 1e9 + Math.hypot(x - cxm, y - cym), r: [ti, rel, o.id(), x, y, u.level()] });
  }
  naval.sort((a, b) => a.k - b.k);
  return {
    W, H, range, nch: NCH, ch: V4_CH, alive: true, me: { cx: cxm, cy: cym, bbox: has ? [bx0, by0, bx1, by1] : null },
    v1: { gw: v1.gw, gh: v1.gh, blk, data: q8(v1.data) }, v2: { x0: v2.x0, y0: v2.y0, cell: v2.cell, data: q8(v2.data) }, v3: { x0: v3.x0, y0: v3.y0, cell: v3.cell, data: q8(v3.data) },
    naval: naval.slice(0, opts.maxNaval ?? 64).map((e) => e.r), navalTotal: naval.length, warships,
  };
}

// ---------------- suivi du cycle de vie des transports (LECTURE SEULE) ----------------
// Pour chaque transport propre VU (appel a chaque decision) : depart (tick, position, cible, troupes, navires de guerre adverses / propres a portee du depart et de la cible),
// puis issue a la disparition : « coule » (unit.wasDestroyedByEnemy()), « annule » (retraite vue : transportShipState().isRetreating), « arrive » (a <= 3 tuiles de sa cible
// ou cible passee a moi, sans retraite ni destruction), « capture » (unite encore active mais plus a moi), « autre » (sinon : chemin introuvable, elimination...).
// Limite : un transport lance ET termine entre deux appels (< 1 decision) n'est jamais vu ; les compteurs du moteur (stats boats.trans : envoyes, arrives, captures, detruits, perdus)
// sont renvoyes pour mesurer cet ecart. « arrive » du moteur compte aussi les retours apres retraite ; le notre non.
type BoatRec = { id: number; u: any; t0: number; x0: number; y0: number; dst: number | null; dx: number; dy: number; troops0: number; tgt: string | null; hosNear0: number; myNear0: number; hosNearDst0: number; myNearDst0: number; retreat: boolean; lx: number; ly: number; seen: number };
const TRACK = new WeakMap<object, Map<number, Map<number, BoatRec>>>();
const near = (ws: number[][], x: number, y: number, r2: number, rel: (k: number) => boolean) => ws.reduce((a, w) => a + (rel(w[2]) && (w[0] - x) ** 2 + (w[1] - y) ** 2 <= r2 ? 1 : 0), 0);

export function boatTrack(env: OFEnv, agentIdx: number) {
  const g: any = env.game, m = g.map(), me: any = playerOf(env, agentIdx), tick = env.tick;
  let per = TRACK.get(g); if (!per) { per = new Map(); TRACK.set(g, per); }
  let recs = per.get(agentIdx); if (!recs) { recs = new Map(); per.set(agentIdx, recs); }
  const range = g.config().warshipTargettingRange(), r2 = range * range;
  const started: any[] = [], done: any[] = [];
  const meSmall = me ? me.smallID() : -1, allies = new Set<number>(me ? me.allies().map((a: any) => a.smallID()) : []);
  let ws: number[][] | null = null;
  const W = () => ws ??= (g.units(UnitType.Warship) as any[]).filter((u) => u.isActive()).map((u) => { const s = u.owner().smallID(); return [m.x(u.tile()), m.y(u.tile()), s === meSmall ? 0 : allies.has(s) ? 1 : 2]; });
  const live = new Set<number>();
  if (me) for (const u of me.units(UnitType.TransportShip) as any[]) {
    if (!u.isActive()) continue;
    const id = u.id(); live.add(id); const t = u.tile(), x = m.x(t), y = m.y(t); let r = recs.get(id);
    if (!r) {
      const dst = u.targetTile() ?? null, dx = dst === null ? -1 : m.x(dst), dy = dst === null ? -1 : m.y(dst), ow = dst === null ? null : g.owner(dst);
      const w = W();
      r = { id, u, t0: tick, x0: x, y0: y, dst, dx, dy, troops0: Math.round(u.troops()), tgt: ow && ow.isPlayer() ? ow.id() : null,
        hosNear0: near(w, x, y, r2, (k) => k === 2), myNear0: near(w, x, y, r2, (k) => k === 0), hosNearDst0: dst === null ? 0 : near(w, dx, dy, r2, (k) => k === 2), myNearDst0: dst === null ? 0 : near(w, dx, dy, r2, (k) => k === 0),
        retreat: false, lx: x, ly: y, seen: 1 };
      recs.set(id, r);
      started.push({ id, tick, x, y, dx, dy, troops: r.troops0, target: r.tgt, dist: dst === null ? null : Math.round(Math.hypot(dx - x, dy - y)), hostile_ws_depart: r.hosNear0, my_ws_depart: r.myNear0, hostile_ws_cible: r.hosNearDst0, my_ws_cible: r.myNearDst0 });
    } else { r.lx = x; r.ly = y; r.seen++; }
    if (u.transportShipState().isRetreating) r.retreat = true;
  }
  for (const [id, r] of recs) {
    if (live.has(id)) continue;
    const u = r.u; let out: string;
    if (u.isActive()) out = "capture";
    else if (u.wasDestroyedByEnemy()) out = "coule";
    else if (r.retreat || u.transportShipState().isRetreating) out = "annule";
    else {
      const t = u.tile(), x = m.x(t), y = m.y(t), mineDst = r.dst !== null && me && g.owner(r.dst) === me;
      out = (r.dst !== null && Math.hypot(x - r.dx, y - r.dy) <= 3) || mineDst ? "arrive" : "autre";
    }
    const t = u.tile();
    done.push({ id, issue: out, t0: r.t0, t1: tick, x0: r.x0, y0: r.y0, dx: r.dx, dy: r.dy, xf: m.x(t), yf: m.y(t), troops0: r.troops0, target: r.tgt, destroyer: out === "coule" ? (u.destroyer()?.id() ?? null) : null,
      hostile_ws_depart: r.hosNear0, my_ws_depart: r.myNear0, hostile_ws_cible: r.hosNearDst0, my_ws_cible: r.myNearDst0, vu: r.seen });
    recs.delete(id);
  }
  const ps: any = me ? g.stats().getPlayerStats(me) : null; const tr = ps?.boats?.trans;
  return { tick, range, started, done, active: live.size, engine_trans: tr ? Array.from(tr as ArrayLike<any>, (v) => Number(v)) : null };
}
