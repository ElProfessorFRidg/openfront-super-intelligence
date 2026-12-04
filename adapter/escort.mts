// ESCORTE NAVALE EXPRIMABLE (OPT-IN : OFSI_OBS=v4 + OFSI_ESCORT=1 cote Python ; sans appel a `warship_dst`, l'adaptateur se comporte exactement comme avant).
// LECTURE SEULE : aucune ecriture dans le moteur, aucun tirage aleatoire, aucune execution ajoutee. AUCUNE regle de comportement : on ENUMERE des destinations legales,
// la politique choisit (type MOVE_WARSHIPS_N -> pointeur vers une destination -> parametre = part de la flotte).
// Legalite = celle du moteur (MoveWarshipExecution.init) : la position doit etre une tuile valide et, pour chaque navire, mg.hasWaterComponent(navire.tile(), getWaterComponent(position)) ;
// sinon le navire est ignore silencieusement. Chaque destination porte donc la liste EXACTE de mes navires de guerre actifs que le moteur accepterait de deplacer, triee par distance
// euclidienne a la destination (egalite : identifiant croissant) ; la destination est legale ssi cette liste est non vide.
import { UnitType } from "@openfront/engine-api/game/GameTypes";
import type { OFEnv } from "./env.mts";
import { playerOf } from "./observe.mts";

/** kind : 0 = cote cible d'un candidat `boat`, 1 = milieu de la route depart->cible d'un candidat `boat`, 2 = pres de mes cotes, 3 = position d'un de MES transports actifs, 4 = cote cible d'un de MES transports actifs. */
export interface DstCand { tile: number; x: number; y: number; kind: number; ref: number; ships: number[]; nShips: number; d0: number }

export function warshipDst(env: OFEnv, agentIdx: number, boats: [number, number | null][], opts: { max?: number; nHome?: number; rTarget?: number; rRoute?: number; maxTransports?: number } = {}): DstCand[] {
  const g: any = env.game, m = g.map(), me: any = playerOf(env, agentIdx);
  if (!me || !me.isAlive()) return [];
  const ships = (me.units(UnitType.Warship) as any[]).filter((u) => u.isActive()).map((u) => ({ id: u.id() as number, tile: u.tile() as number, x: m.x(u.tile()), y: m.y(u.tile()) }));
  if (!ships.length) return [];
  const maxN = opts.max ?? 16, rT = opts.rTarget ?? 8, rR = opts.rRoute ?? 16, nHome = opts.nHome ?? 4, W = m.width(), H = m.height();
  const memo = new Map<number, number[]>();
  /** Navires que le moteur deplacerait vers `t` (meme test que MoveWarshipExecution.init), tries par distance puis id. */
  const shipsFor = (t: number): number[] => {
    let r = memo.get(t); if (r) return r;
    r = [];
    if (g.isValidRef(t) && m.isWater(t)) {
      const comp = g.getWaterComponent(t);
      if (comp !== null && comp !== undefined) {
        const x = m.x(t), y = m.y(t);
        r = ships.filter((s) => g.hasWaterComponent(s.tile, comp)).map((s) => ({ id: s.id, d: (s.x - x) ** 2 + (s.y - y) ** 2 })).sort((a, b) => a.d - b.d || a.id - b.id).map((s) => s.id);
      }
    }
    memo.set(t, r); return r;
  };
  /** Tuile d'eau la plus proche de (x, y) (anneaux de Chebyshev, rayon <= R) dont la composante contient au moins un de mes navires ; egalite : distance euclidienne puis indice de tuile. */
  const nearestWater = (x: number, y: number, R: number): number | null => {
    x = Math.round(x); y = Math.round(y);
    for (let r = 0; r <= R; r++) {
      let best: number | null = null, bd = Infinity;
      for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) {
        if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;
        const nx = x + dx, ny = y + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
        const t = m.ref(nx, ny); if (!m.isWater(t) || !shipsFor(t).length) continue;
        const d = dx * dx + dy * dy; if (d < bd || (d === bd && best !== null && t < best)) { bd = d; best = t; }
      }
      if (best !== null) return best;
    }
    return null;
  };
  const out: DstCand[] = [], seen = new Set<number>();
  const push = (t: number | null, kind: number, ref: number) => {
    if (t === null || seen.has(t) || out.length >= maxN) return;
    const s = shipsFor(t); if (!s.length) return;
    seen.add(t); const x = m.x(t), y = m.y(t), s0 = ships.find((q) => q.id === s[0])!;
    out.push({ tile: t, x, y, kind, ref, ships: s, nShips: s.length, d0: Math.hypot(s0.x - x, s0.y - y) });
  };
  // 1) mes transports actifs (positions et cotes cibles : information que je connais, ce sont mes ordres)
  const tr = (me.units(UnitType.TransportShip) as any[]).filter((u) => u.isActive()).slice(0, opts.maxTransports ?? 3);
  tr.forEach((u, i) => {
    push(nearestWater(m.x(u.tile()), m.y(u.tile()), rT), 3, i);
    const d = u.targetTile(); if (d !== undefined && d !== null) push(nearestWater(m.x(d), m.y(d), rT), 4, i);
  });
  // 2) candidats `boat` fournis (ceux que voit la politique) : cote cible puis milieu du segment depart (tuile `src` choisie par le moteur) -> cible
  boats.forEach(([t, src], i) => {
    if (!g.isValidRef(t)) return;
    const tx = m.x(t), ty = m.y(t); push(nearestWater(tx, ty, rT), 0, i);
    if (src !== null && src !== undefined && g.isValidRef(src)) push(nearestWater((m.x(src) + tx) / 2, (m.y(src) + ty) / 2, rR), 1, i);
  });
  // 3) pres de mes cotes (echantillonnage regulier de ma frontiere cotiere, ordre d'iteration du moteur : deterministe)
  const shore = [...me.borderTiles()].filter((t: number) => m.isShore(t));
  if (shore.length) {
    const step = Math.max(1, Math.floor(shore.length / nHome)); let k = 0;
    for (let i = 0; i < shore.length && k < nHome && out.length < maxN; i += step) {
      for (const n of m.neighbors(shore[i])) { if (m.isWater(n) && shipsFor(n).length) { const before = out.length; push(n, 2, k); if (out.length > before) k++; break; } }
    }
  }
  return out;
}

/** Etat de MES navires de guerre (TEST / AUDIT seulement, pas une entree de la politique) : id, tuile, tuile de patrouille, cible, composante d'eau. */
export function warshipsInfo(env: OFEnv, agentIdx: number) {
  const g: any = env.game, m = g.map(), me: any = playerOf(env, agentIdx);
  if (!me) return [];
  return (me.units(UnitType.Warship) as any[]).filter((u) => u.isActive()).map((u) => ({ id: u.id(), tile: u.tile(), x: m.x(u.tile()), y: m.y(u.tile()), patrol: u.warshipState().patrolTile ?? null, target: u.targetTile() ?? null, comp: g.getWaterComponent(u.tile()) }));
}
