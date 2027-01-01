// Generation de candidats d'action (cibles legales) validee par les fonctions EXACTES du moteur.
// Une action parametree = type + pointeur vers un candidat ; le masque dynamique = ensemble des candidats legaux.
import type { OFEnv } from "./env.mts";
import { playerOf } from "./observe.mts";
import { canBuildTransportShip } from "@openfront/engine/game/TransportShipUtils";

import { fast, landCompFast, mapKeyOf, boatProbe } from "./fast.mts";

const COMP = new WeakMap<object, { comp: Int32Array; sizes: number[] }>();

/** Composantes connexes de terre (4-voisinage), cache par partie. */
export function landComp(env: OFEnv) {
  const g = env.game; let c = COMP.get(g as object);
  if (c) return c;
  if (fast("land")) { c = landCompFast(g.map(), mapKeyOf(env)); COMP.set(g as object, c); return c; }   // meme resultat ; cache par carte si terrain intact
  const m = g.map(), W = m.width(), H = m.height(), comp = new Int32Array(W * H).fill(-1), sizes: number[] = [];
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
  c = { comp, sizes }; COMP.set(g as object, c); return c;
}

export interface BoatCand { tile: number; x: number; y: number; owner: string | null; ownerType: string | null; landmass: number; landmassSize: number; src: number; ownerTiles: number; ownerTroops: number }

/** Candidats d'invasion navale : tuiles de cote hors de ma terre, legales selon le moteur (canBuildTransportShip), diversifiees par masse/proprietaire. */
export function boatCandidates(env: OFEnv, agentIdx: number, maxN = 24, stride = 6): BoatCand[] {
  const me = playerOf(env, agentIdx); if (!me || !me.isAlive()) return [];
  return boatCandidatesFor(env, me, maxN, stride);
}
/** `how` : voie imposee (scripts/lazy_check.mts) ; defaut = selon OFSI_FAST. */
export function boatCandidatesFor(env: OFEnv, me: any, maxN = 24, stride = 6, how: "ref" | "boat" | "lazy" = fast("boat") ? (fast("lazy") ? "lazy" : "boat") : "ref"): BoatCand[] {
  const g = env.game, m = g.map(), W = m.width(), H = m.height(), { comp, sizes } = landComp(env);
  const groups = new Map<string, BoatCand[]>();
  const off = (env.tick >> 3) % stride;   // decalage deterministe dependant du tick : couvre differentes cotes au fil du temps
  const fb = how !== "ref" ? boatProbe(g, me) : null;   // voie rapide : meme valeur que canBuildTransportShip (voir fast.mts, boatProbe)
  if (fb && how === "lazy") return boatCandidatesLazy(g, me, m, comp, sizes, off, stride, maxN, fb);
  for (let y = off; y < H; y += stride) for (let x = off; x < W; x += stride) {
    const t = m.ref(x, y);
    if (!m.isLand(t) || !m.isShore(t)) continue;
    const ow = g.owner(t); if (ow === me) continue;
    const key = `${comp[y * W + x]}|${ow.isPlayer() ? ow.id() : "n"}`;
    const arr = groups.get(key) ?? []; if (arr.length >= 3) continue;           // au plus 3 essais par (masse, proprietaire)
    const src = fb ? fb.canBuild(t, ow) : canBuildTransportShip(g, me, t); if (src === false) continue;
    const p: any = ow.isPlayer() ? ow : null;
    arr.push({ tile: t, x, y, owner: p ? p.id() : null, ownerType: p ? p.type() : null, landmass: comp[y * W + x], landmassSize: sizes[comp[y * W + x]], src: src as number, ownerTiles: p ? p.numTilesOwned() : 0, ownerTroops: p ? Math.round(p.troops()) : 0 });
    groups.set(key, arr);
  }
  const lists = [...groups.values()].sort((a, b) => b[0].landmassSize - a[0].landmassSize);
  const out: BoatCand[] = [];
  for (let r = 0; out.length < maxN && r < 3; r++) for (const l of lists) { if (l[r] && out.length < maxN) out.push(l[r]); }
  return out;
}

/** Meme reponse que la boucle complete de boatCandidates, en n'essayant que le necessaire. La boucle complete garde, par groupe (masse, proprietaire), ses 3 premieres cotes
 *  legales dans l'ordre de balayage ; trie les groupes par taille de masse decroissante (tri stable : a egalite, ordre de la 1re cote legale) ; puis rend la 1re cote de chaque
 *  groupe, la 2e, la 3e, jusqu'a maxN. Ici : classes de taille decroissante, 1re cote legale de chaque groupe ; arret des que maxN groupes sont connus (les classes suivantes
 *  et les rangs 2 et 3 ne peuvent plus figurer) ; rangs 2 et 3 cherches seulement s'il reste de la place. Le depart exact (src) n'est calcule que pour les cotes rendues. */
function boatCandidatesLazy(g: any, me: any, m: any, comp: Int32Array, sizes: number[], off: number, stride: number, maxN: number, fb: ReturnType<typeof boatProbe>): BoatCand[] {
  type Grp = { ow: any; lm: number; tiles: number[]; next: number; hit: number };
  const W = m.width(), H = m.height(), byKey = new Map<string, Grp>();
  for (let y = off; y < H; y += stride) for (let x = off; x < W; x += stride) {
    const t = m.ref(x, y);
    if (!m.isLand(t) || !m.isShore(t)) continue;
    const ow = g.owner(t); if (ow === me) continue;
    const lm = comp[y * W + x], key = `${lm}|${ow.isPlayer() ? ow.id() : "n"}`;
    let q = byKey.get(key); if (!q) { q = { ow, lm, tiles: [], next: 0, hit: -1 }; byKey.set(key, q); }
    q.tiles.push(t);
  }
  const advance = (q: Grp): boolean => {                       // prochaine cote legale du groupe, dans l'ordre de balayage
    while (q.next < q.tiles.length) { const t = q.tiles[q.next++]; if (fb.can(t, q.ow)) { q.hit = t; return true; } }
    q.hit = -1; return false;
  };
  const classes = new Map<number, Grp[]>();
  for (const q of byKey.values()) { const a = classes.get(sizes[q.lm]); if (a) a.push(q); else classes.set(sizes[q.lm], [q]); }
  const lists: Grp[] = [];
  for (const sz of [...classes.keys()].sort((a, b) => b - a)) {
    if (lists.length >= maxN) break;
    lists.push(...classes.get(sz)!.filter(advance).sort((a, b) => a.hit - b.hit));      // ref = y*W + x croit dans l'ordre de balayage
  }
  const picks: { t: number; q: Grp }[] = [];
  for (let r = 0; picks.length < maxN && r < 3; r++) for (const q of lists) { if (picks.length >= maxN) break; if (r === 0 || advance(q)) picks.push({ t: q.hit, q }); }
  return picks.map(({ t, q }) => {
    const src = fb.canBuild(t, q.ow); if (src === false) throw new Error(`boatCandidatesLazy : trajet annonce mais absent (tuile ${t})`);
    const p: any = q.ow.isPlayer() ? q.ow : null;
    return { tile: t, x: m.x(t), y: m.y(t), owner: p ? p.id() : null, ownerType: p ? p.type() : null, landmass: q.lm, landmassSize: sizes[q.lm], src, ownerTiles: p ? p.numTilesOwned() : 0, ownerTroops: p ? Math.round(p.troops()) : 0 };
  });
}
