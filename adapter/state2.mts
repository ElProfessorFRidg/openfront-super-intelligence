// Etat riche (observations legitimes) + candidats parametres pour TOUTES les actions de gameplay. Legalite = fonctions exactes du moteur.
import { UnitType } from "@openfront/engine-api/game/GameTypes";
import type { OFEnv } from "./env.mts";
import { playerOf } from "./observe.mts";
import { fast, borderOwners, interaction } from "./fast.mts";

/** Requete de construction a une tuile : voie de reference = GameRunner.playerActions(...).buildableUnits ; voie rapide (OFSI_FAST build) = player.buildableUnits(tile, units),
 *  c'est-a-dire EXACTEMENT l'appel que playerActions fait pour ce champ, sans calculer canAttack / emoji / embargo / interaction (jetes ici). */
function buildablesAt(env: OFEnv, me: any, t: number, units: any[]): any[] {
  if (fast("build")) return me.buildableUnits(t, units);
  const m = env.game.map(); return env.runner.playerActions(me.id(), m.x(t), m.y(t), units).buildableUnits;
}

const num = (b: bigint | number) => Number(b);
/** OPT-IN (OFSI_MASKFIX=1, defaut OFF : sorties de state2 STRICTEMENT inchangees sans lui) : champs de legalite exacte pour les masques ATTACK_NEUTRAL (STR-002/085) et DELETE_UNIT (journal 2026-12-03). */
export const MASKFIX = process.env.OFSI_MASKFIX === "1";
/** Vrai ssi une attaque de terre neutre (targetID null) trouverait au moins une tuile a conquerir : MEME test que AttackExecution.refreshToConquer/addNeighbors
 *  (voisin 4-connexe d'une tuile de MA frontiere, ni eau ni infranchissable, proprietaire = terra nullius). Sinon le moteur fait retreat() immediatement : ordre nul. */
export function neutralFront(g: any, me: any, m: any): boolean {
  const tn = g.terraNullius().smallID(); const nb: number[] = [0, 0, 0, 0];
  for (const b of me.borderTiles()) { const n = m.neighbors4(b, nb); for (let i = 0; i < n; i++) { const t = nb[i]; if (!m.isWater(t) && !m.isImpassable(t) && m.ownerID(t) === tn) return true; } }
  return false;
}
const STRUCT = [UnitType.City, UnitType.Port, UnitType.DefensePost, UnitType.Factory, UnitType.SAMLauncher, UnitType.MissileSilo] as const;
const UPGRADABLE = [UnitType.City, UnitType.Port, UnitType.Factory, UnitType.SAMLauncher, UnitType.MissileSilo] as const;
export const NUKES = [UnitType.AtomBomb, UnitType.HydrogenBomb, UnitType.MIRV] as const;

/** Etat complet de l'agent : ce qu'un joueur humain peut voir/savoir dans l'interface. */
export function state2(env: OFEnv, agentIdx: number, opts: { maxPlayers?: number } = {}) {
  const g = env.game, me = playerOf(env, agentIdx), m = g.map(), W = m.width(), H = m.height();
  if (!me) return { tick: env.tick, spawnPhase: g.inSpawnPhase(), error: "agent introuvable" } as any;
  const cfg = g.config();
  const units = me.units().filter((u) => u.isActive()).map((u) => ({ id: u.id(), type: u.type(), x: m.x(u.tile()), y: m.y(u.tile()), level: u.level(), upgradable: (UPGRADABLE as readonly string[]).includes(u.type()) ? me.canUpgradeUnit(u) : false }));
  if (MASKFIX) {                                                                   // OPT-IN (OFSI_MASKFIX=1) : conditions EXACTES de DeleteUnitExecution.init (unite active, sur MON territoire, sur terre) ; cooldown = win.canDeleteUnit, phase d'apparition = spawnPhase
    const mine = me.smallID(); const act = me.units().filter((u) => u.isActive());
    for (let i = 0; i < units.length; i++) { const t = act[i].tile(); (units[i] as any).delOk = m.isLand(t) && m.ownerID(t) === mine; }
  }
  const unitCount: Record<string, number> = {}; for (const u of units) unitCount[u.type] = (unitCount[u.type] ?? 0) + 1;
  const out = me.outgoingAttacks().map((a) => ({ id: a.id(), target: a.target().isPlayer() ? (a.target() as any).id() : null, troops: Math.round(a.troops()), retreating: a.retreating() }));
  const inc = me.incomingAttacks().map((a) => ({ from: a.attacker().id(), troops: Math.round(a.troops()), retreating: a.retreating() }));
  const maxT = cfg.maxTroops(me);
  const self = {
    id: me.id(), alive: me.isAlive(), spawned: me.hasSpawned(), immune: me.isImmune(), traitor: me.isTraitor(), decaying: me.isDecaying(),
    gold: num(me.gold()), troops: Math.round(me.troops()), maxTroops: Math.round(maxT), tiles: me.numTilesOwned(), borderTiles: me.borderTiles().size,
    tradeGold: num(me.tradeGold()), trainGold: num(me.trainGold()), piracyGold: num(me.piracyGold()), goldEarned: num(me.goldEarned()),
    allies: me.allies().map((a) => a.id()), targets: me.targets().map((t) => t.id()), tradingPartners: me.tradingPartners().length, canEmbargoAll: me.canEmbargoAll(),
    boatsMax: cfg.boatMaxNumber(), boats: me.unitCount(UnitType.TransportShip), units: unitCount,
    incomingAllianceRequests: me.incomingAllianceRequests().map((r: any) => r.requestor().id()),
  };
  if (MASKFIX) (self as any).neutralFront = neutralFront(g, me, m);
  const others = g.players().filter((p) => p !== me && p.isAlive());
  // PERTINENCE STRATEGIQUE (remplace « frontiere puis taille ») : frontiere commune, attaque en cours entre nous, allies, demandes d'alliance entrantes, nations, puis taille.
  const hot = new Set<string>([...inc.map((a: any) => a.from), ...out.map((a: any) => a.target).filter((x: any) => x)]);
  const allied = new Set<string>(me.allies().map((a: any) => a.id())); const reqs = new Set<string>(me.incomingAllianceRequests().map((r: any) => r.requestor().id()));
  const bo = fast("border") ? borderOwners(me, m) : null;                       // voie rapide : UN parcours de ma frontiere au lieu d'un par joueur
  const shares = (p: any): boolean => bo ? bo.has(p.smallID()) : me.sharesBorderWith(p);
  const prio = (p: any) => (shares(p) ? 1e12 : 0) + (hot.has(p.id()) ? 5e11 : 0) + (allied.has(p.id()) ? 2e11 : 0) + (reqs.has(p.id()) ? 1e11 : 0) + (String(p.type()).toUpperCase() === "NATION" ? 5e10 : 0) + p.numTilesOwned();
  const pr = new Map<any, number>(); for (const p of others) pr.set(p, prio(p)); others.sort((a, b) => pr.get(b)! - pr.get(a)!);
  const K = opts.maxPlayers ?? 24; const hidden = others.slice(K);
  // RESUME AGREGE des joueurs vivants NON listes (aucune information strategique n'est perdue : nombre, tuiles, troupes cumulees, plus fort).
  const othersSummary = { count: hidden.length, tiles: hidden.reduce((a, p) => a + p.numTilesOwned(), 0), troops: Math.round(hidden.reduce((a, p) => a + p.troops(), 0)), maxTroops: Math.round(hidden.reduce((a, p) => Math.max(a, p.troops()), 0)), maxTiles: hidden.reduce((a, p) => Math.max(a, p.numTilesOwned()), 0), nations: hidden.filter((p) => String(p.type()).toUpperCase() === "NATION").length };
  const players = others.slice(0, K).map((p) => {
    let flags: any = {};
    let ft: number | undefined; for (const t of p.borderTiles()) { ft = t; break; }                       // premier element SANS copier tout l'ensemble de tuiles
    if (ft === undefined) for (const t of p.tiles()) { ft = t; break; }
    const it = ft === undefined ? undefined
      : fast("inter") && g.hasOwner(ft) && g.owner(ft) === p ? interaction(me, p)     // meme contenu que playerActions(...).interaction (tuile possedee par p)
      : env.runner.playerActions(me.id(), m.x(ft), m.y(ft), null).interaction;
    if (it) flags = it;
    return {
      id: p.id(), type: p.type(), tiles: p.numTilesOwned(), troops: Math.round(p.troops()), relation: me.relation(p), allied: me.isAlliedWith(p), traitor: p.isTraitor(), immune: p.isImmune(),
      theirRelation: p.relation(me), border: shares(p), canAttack: me.canAttackPlayer(p), canTrade: me.canTrade(p), embargoedByMe: me.hasEmbargoAgainst(p), embargoesMe: p.hasEmbargoAgainst(me),
      incomingRequest: me.incomingAllianceRequests().some((r: any) => r.requestor() === p), canAlly: me.canSendAllianceRequest(p),
      canEmoji: !!flags.canSendEmoji, canDonateGold: !!flags.canDonateGold, canDonateTroops: !!flags.canDonateTroops, canTarget: !!flags.canTarget, canBreak: !!flags.canBreakAlliance, canEmbargo: !!flags.canEmbargo,
      allianceInfo: flags.allianceInfo ?? null,
    };
  });
  const win = { landTiles: g.numLandTiles() - g.numTilesWithFallout(), thresholdTenths: cfg.percentageTilesOwnedToWinTenths(g.elapsedGameSeconds()), canDeleteUnit: me.canDeleteUnit() };
  return { tick: env.tick, spawnPhase: g.inSpawnPhase(), map: { w: W, h: H }, win, self, units, outgoingAttacks: out, incomingAttacks: inc, players, nOthersAlive: others.length, othersSummary };
}

/** Prix des unites constructibles (gold) + abordabilite. */
export function costs(env: OFEnv, agentIdx: number) {
  const me = playerOf(env, agentIdx); if (!me) return {};
  return Object.fromEntries(env.runner.playerBuildables(me.id()).map((b) => [b.type, num(b.cost)]));
}

/** Tuiles de construction legales pour `unit`, avec caracteristiques (cote, relief, distance frontiere approx.). */
export function buildCands(env: OFEnv, agentIdx: number, unit: UnitType, maxN = 16, probe = 96) {
  const me = playerOf(env, agentIdx); if (!me) return [];
  const m = env.game.map(), W = m.width(), H = m.height(), tiles = [...me.tiles()]; if (!tiles.length) return [];
  const step = Math.max(1, Math.floor(tiles.length / probe)), out: any[] = [], seen = new Set<number>();
  for (let i = (env.tick % step); i < tiles.length && out.length < maxN; i += step) {
    const t = tiles[i], a = env.runner.playerActions(me.id(), m.x(t), m.y(t), [unit as any]);
    const b = a.buildableUnits.find((u) => u.type === (unit as any)); if (!b || b.canBuild === false) continue;
    const c = b.canBuild as number; if (seen.has(c)) continue; seen.add(c);
    out.push({ tile: c, x: m.x(c) / W, y: m.y(c) / H, shore: m.isShore(c), mag: m.magnitude(c) / 31, border: m.isBorder(c), railOverlap: (b.overlappingRailroads?.length ?? 0) > 0, cost: num(b.cost) });
  }
  return out;
}

/** Ameliorations legales : unites propres ameliorables avec cout exact (cumule pour amount=1..). */
export function upgradeCands(env: OFEnv, agentIdx: number) {
  const me = playerOf(env, agentIdx); if (!me) return [];
  const m = env.game.map(), out: any[] = [];
  for (const u of me.units()) {
    if (!u.isActive() || !(UPGRADABLE as readonly string[]).includes(u.type()) || !me.canUpgradeUnit(u)) continue;
    const b = buildablesAt(env, me, u.tile(), [u.type() as any]).find((x) => x.type === (u.type() as any));
    out.push({ id: u.id(), type: u.type(), level: u.level(), x: m.x(u.tile()), y: m.y(u.tile()), cost: b?.upgradeCosts ? b.upgradeCosts.map(num) : [] });
  }
  return out;
}

/** Cibles d'arme nucleaire legales (silo a portee selon le moteur) : structures et zones ennemies. */
export function nukeCands(env: OFEnv, agentIdx: number, nuke: UnitType, maxN = 16) {
  const me = playerOf(env, agentIdx); if (!me) return [];
  const m = env.game.map(), W = m.width(), H = m.height(), out: any[] = [], seen = new Set<number>();
  const targets: { t: number; who: any; kind: string }[] = [];
  for (const p of env.game.players()) {
    if (p === me || !p.isAlive() || me.isAlliedWith(p)) continue;
    for (const u of p.units()) if (u.isActive() && (STRUCT as readonly string[]).includes(u.type())) targets.push({ t: u.tile(), who: p, kind: u.type() });
  }
  for (const { t, who, kind } of targets) {
    if (out.length >= maxN) break; if (seen.has(t)) continue; seen.add(t);
    const b = buildablesAt(env, me, t, [nuke as any]).find((x) => x.type === (nuke as any)); if (!b || b.canBuild === false) continue;
    out.push({ tile: t, x: m.x(t) / W, y: m.y(t) / H, owner: who.id(), ownerTiles: who.numTilesOwned(), kind, cost: num(b.cost) });
  }
  return out;
}

/** Zones de patrouille pour un Warship : eau proche de mes cotes, valide selon le moteur. */
export function warshipCands(env: OFEnv, agentIdx: number, maxN = 8) {
  const me = playerOf(env, agentIdx); if (!me) return [];
  const m = env.game.map(), W = m.width(), H = m.height(), tiles = [...me.borderTiles()].filter((t) => m.isShore(t)); if (!tiles.length) return [];
  const out: any[] = [], step = Math.max(1, Math.floor(tiles.length / 40));
  for (let i = env.tick % step; i < tiles.length && out.length < maxN; i += step) {
    for (const n of m.neighbors(tiles[i])) {
      if (!m.isWater(n)) continue;
      const b = buildablesAt(env, me, n, [UnitType.Warship as any]).find((x) => x.type === (UnitType.Warship as any));
      if (b && b.canBuild !== false) { out.push({ tile: n, x: m.x(n) / W, y: m.y(n) / H, cost: num(b.cost) }); break; }
    }
  }
  return out;
}


/** Candidats de construction pour PLUSIEURS types en un seul passage (une requete moteur par tuile sondee pour tous les types). */
export function buildCandsAll(env: OFEnv, agentIdx: number, units: UnitType[], maxN = 16, probe = 160) {
  const me = playerOf(env, agentIdx); const res: Record<string, any[]> = Object.fromEntries(units.map((u) => [u, []]));
  if (!me) return res;
  const m = env.game.map(), W = m.width(), H = m.height();
  const seen: Record<string, Set<number>> = Object.fromEntries(units.map((u) => [u, new Set<number>()]));
  const probeTile = (t: number) => {
    for (const b of buildablesAt(env, me, t, units as any)) {
      const u = b.type as string; if (!res[u] || res[u].length >= maxN || b.canBuild === false) continue;
      const c = b.canBuild as number; if (seen[u].has(c)) continue; seen[u].add(c);
      res[u].push({ tile: c, x: m.x(c) / W, y: m.y(c) / H, shore: m.isShore(c), mag: m.magnitude(c) / 31, border: m.isBorder(c), railOverlap: (b.overlappingRailroads?.length ?? 0) > 0, cost: num(b.cost) });
    }
  };
  if (fast("build")) {                                   // meme suite d'indices (i0, i0+step, ...) dans l'ordre d'iteration de l'ensemble, sans copier toutes mes tuiles
    const len = me.numTilesOwned(); if (!len) return res;
    const step = Math.max(1, Math.floor(len / probe)); let next = env.tick % step, idx = 0;
    for (const t of me.tiles()) {
      if (idx++ !== next) continue; next += step;
      if (units.every((u) => res[u].length >= maxN)) break;
      probeTile(t);
    }
    return res;
  }
  const tiles = [...me.tiles()]; if (!tiles.length) return res;
  const step = Math.max(1, Math.floor(tiles.length / probe));
  for (let i = (env.tick % step); i < tiles.length; i += step) {
    if (units.every((u) => res[u].length >= maxN)) break;
    probeTile(tiles[i]);
  }
  return res;
}
