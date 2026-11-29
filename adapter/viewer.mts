// Vue OMNISCIENTE du moteur pour le visualiseur (ofsi/viewer). LECTURE SEULE : aucune action n'est injectee, le moteur n'est jamais modifie.
// Tout ce qui est renvoye est lu directement dans l'etat du moteur (map, players, units, alliances, attaques) ou dans les mises a jour officielles
// qu'il emet a chaque tick (packedTileUpdates, ConquestEvent, Win...). Rien n'est estime : une information que le moteur ne fournit pas n'est pas renvoyee.
import zlib from "zlib";
import { UnitType } from "@openfront/engine-api/game/GameTypes";
import { GameUpdateType } from "@openfront/engine-api/game/GameUpdates";
import type { OFEnv } from "./env.mts";

export const UNIT_TYPES: string[] = Object.values(UnitType) as string[];
const UT_INDEX = new Map<string, number>(UNIT_TYPES.map((t, i) => [t, i]));
const MAX_EVENTS_PER_FRAME = 400;
const jsonSafe = (_k: string, v: unknown) => (typeof v === "bigint" ? Number(v) : v instanceof Set ? [...v] : v);
const b64z = (u8: Uint8Array) => zlib.deflateSync(u8, { level: 1 }).toString("base64");
const asU8 = (a: ArrayBufferView) => new Uint8Array(a.buffer, a.byteOffset, a.byteLength);

interface VState {
  W: number; H: number;
  shadow: Uint16Array;               // proprietaire (smallID) | fallout<<15, tenu a jour UNIQUEMENT a partir des mises a jour officielles de tuiles
  dirty: number[]; dirtyFlag: Uint8Array;
  events: any[]; eventsDropped: number;
  units: Map<number, number[]>;      // id -> ligne precedente (pour le delta)
  seq: number; announced: Set<number>;
}
const STATES = new WeakMap<object, VState>();

function ownerWord(m: any, ref: number): number { return (m.hasOwner(ref) ? m.ownerID(ref) : 0) | (m.hasFallout(ref) ? 0x8000 : 0); }

function pushEvent(st: VState, e: any) { if (st.events.length < MAX_EVENTS_PER_FRAME) st.events.push(e); else st.eventsDropped++; }

function capture(env: OFEnv, st: VState, gu: any) {
  const pt: Uint32Array | undefined = gu.packedTileUpdates;
  if (pt) for (let i = 0; i < pt.length; i += 2) { const r = pt[i]; if (!st.dirtyFlag[r]) { st.dirtyFlag[r] = 1; st.dirty.push(r); } }
  const u = gu.updates; if (!u) return; const t = gu.tick; const g = env.game;
  const sid = (id: any) => { try { return g.player(id).smallID(); } catch { return null; } };
  for (const e of u[GameUpdateType.ConquestEvent] ?? []) pushEvent(st, { t, k: "conquest", conqueror: sid(e.conquerorId), conquered: sid(e.conqueredId), gold: Number(e.gold) });
  for (const e of u[GameUpdateType.Win] ?? []) pushEvent(st, { t, k: "win", winner: JSON.parse(JSON.stringify(e.winner ?? null, jsonSafe)) });
  for (const e of u[GameUpdateType.BrokeAlliance] ?? []) pushEvent(st, { t, k: "alliance_broken", traitor: e.traitorID, betrayed: e.betrayedID });
  for (const e of u[GameUpdateType.AllianceExpired] ?? []) pushEvent(st, { t, k: "alliance_expired", a: e.player1ID, b: e.player2ID });
  for (const e of u[GameUpdateType.AllianceRequest] ?? []) pushEvent(st, { t, k: "alliance_request", from: e.requestorID, to: e.recipientID });
  for (const e of u[GameUpdateType.AllianceRequestReply] ?? []) pushEvent(st, { t, k: e.accepted ? "alliance_accepted" : "alliance_rejected", from: e.request.requestorID, to: e.request.recipientID });
  for (const e of u[GameUpdateType.EmbargoEvent] ?? []) pushEvent(st, { t, k: e.event === "start" ? "embargo_on" : "embargo_off", from: e.playerID, to: e.embargoedID });
  for (const e of u[GameUpdateType.TargetPlayer] ?? []) pushEvent(st, { t, k: "target", from: e.playerID, to: e.targetID });
  for (const e of u[GameUpdateType.DonateEvent] ?? []) pushEvent(st, { t, k: "donate_" + e.donationType, from: sid(e.senderId), to: sid(e.recipientId), amount: Number(e.amount) });
  for (const e of u[GameUpdateType.SpawnPhaseEnd] ?? []) pushEvent(st, { t, k: "spawn_phase_end" });
  for (const e of u[GameUpdateType.UnitIncoming] ?? []) pushEvent(st, { t, k: "unit_incoming", unit: e.unitID, player: e.playerID, message: e.message });
  for (const e of u[GameUpdateType.DisplayEvent] ?? []) pushEvent(st, { t, k: "display", message: e.message, messageType: String(e.messageType), player: e.playerID, params: e.params ? JSON.parse(JSON.stringify(e.params, jsonSafe)) : undefined });
}

function ensure(env: OFEnv): { st: VState; fresh: boolean } {
  const r: any = env.runner; let st = STATES.get(r);
  if (st) return { st, fresh: false };
  const m: any = env.game.map(), W = m.width(), H = m.height(), N = W * H;
  st = { W, H, shadow: new Uint16Array(N), dirty: [], dirtyFlag: new Uint8Array(N), events: [], eventsDropped: 0, units: new Map(), seq: 0, announced: new Set() };
  for (let i = 0; i < N; i++) st.shadow[i] = ownerWord(m, i);          // base : balayage complet UNE fois ; ensuite uniquement les mises a jour officielles
  STATES.set(r, st);
  const orig = r.callBack; const stc = st;
  r.callBack = (gu: any) => { try { capture(env, stc, gu); } catch (e) { console.error("viewer hook:", e); } return orig(gu); };
  return { st, fresh: true };
}

function unitRow(m: any, u: any): number[] {
  const tt = u.targetTile?.(); const fl = (u.isUnderConstruction?.() ? 1 : 0) | (u.isMarkedForDeletion?.() ? 2 : 0) | (u.isLoaded?.() ? 4 : 0) | (u.hasTrainStation?.() ? 8 : 0) | (u.isInCooldown?.() ? 16 : 0);
  return [u.id(), UT_INDEX.get(u.type()) ?? -1, u.owner().smallID(), u.tile(), u.level(), Math.round(u.troops?.() ?? 0), u.hasHealth?.() ? Number(u.health()) : -1, tt === undefined ? -1 : tt, fl];
}

const playerMeta = (p: any) => ({ sid: p.smallID(), id: p.id(), name: p.name(), displayName: p.displayName(), type: String(p.type()), clientID: p.clientID(), team: p.team() ?? null });
/** Joueurs pas encore annonces (les bots sont crees par le moteur APRES le tick 0 : le roster grandit au debut de la partie). */
function newPlayers(env: OFEnv, st: VState) { const out: any[] = []; for (const p of (env.game as any).allPlayers()) if (!st.announced.has(p.smallID())) { st.announced.add(p.smallID()); out.push(playerMeta(p)); } return out; }

function playersRows(env: OFEnv) {
  const g: any = env.game, cfg = g.config(), rows: number[][] = [];
  for (const p of g.allPlayers()) {
    let mt = 0; try { mt = Math.round(cfg.maxTroops(p)); } catch { mt = -1; }
    rows.push([p.smallID(), p.isAlive() ? 1 : 0, p.numTilesOwned(), Math.round(p.troops()), Number(p.gold()), mt, Number(p.tradeGold()), Number(p.trainGold()), Number(p.piracyGold()), Number(p.goldEarned()),
      p.isTraitor() ? 1 : 0, p.hasSpawned() ? 1 : 0, p.isDisconnected() ? 1 : 0, p.isImmune() ? 1 : 0, p.spawnTile() ?? -1, p.unitCount(UnitType.TransportShip), p.betrayals()]);
  }
  return rows;
}
export const PLAYER_COLS = ["sid", "alive", "tiles", "troops", "gold", "maxTroops", "tradeGold", "trainGold", "piracyGold", "goldEarned", "traitor", "spawned", "disconnected", "immune", "spawnTile", "transports", "betrayals"];
export const UNIT_COLS = ["id", "type", "owner", "tile", "level", "troops", "health", "targetTile", "flags"];

function relations(env: OFEnv) {
  const g: any = env.game, alliances: number[][] = [], embargoes: number[][] = [], attacks: any[] = [], targets: number[][] = [];
  const seen = new Set<string>();
  for (const p of g.allPlayers()) {
    if (!p.isAlive()) continue; const a = p.smallID();
    for (const al of p.alliances()) { const o = al.other(p).smallID(); const k = a < o ? a + "," + o : o + "," + a; if (!seen.has(k)) { seen.add(k); alliances.push([Math.min(a, o), Math.max(a, o), al.createdAt(), al.expiresAt()]); } }
    for (const e of p.getEmbargoes()) embargoes.push([a, e.target.smallID()]);
    for (const t of p.targets()) targets.push([a, t.smallID()]);
    for (const at of p.outgoingAttacks()) { const tg = at.target(); attacks.push([a, tg.isPlayer() ? (tg as any).smallID() : 0, Math.round(at.troops()), at.retreating() ? 1 : 0]); }
  }
  return { alliances, embargoes, attacks, targets };
}

function winInfo(env: OFEnv) {
  const g: any = env.game, cfg = g.config(); const w = g.getWinner();
  return { landTiles: g.numLandTiles() - g.numTilesWithFallout(), thresholdTenths: cfg.percentageTilesOwnedToWinTenths(g.elapsedGameSeconds()), elapsedSeconds: g.elapsedGameSeconds(),
    winner: w ? (typeof w.smallID === "function" ? { kind: "player", sid: w.smallID(), id: w.id() } : { kind: "team", name: String(w.name ?? w) }) : null };
}

export function viewerInit(env: OFEnv) {
  const { st } = ensure(env); const g: any = env.game, m: any = g.map(), N = st.W * st.H;
  const terrain = new Uint8Array(N); for (let i = 0; i < N; i++) terrain[i] = m.terrainByte(i);
  const cfg = JSON.parse(JSON.stringify(g.config().gameConfig(), jsonSafe));
  st.announced.clear(); const players = newPlayers(env, st);
  st.dirty.length = 0; st.dirtyFlag.fill(0); st.events.length = 0; st.eventsDropped = 0; st.units.clear();
  return { W: st.W, H: st.H, tick: env.tick, config: cfg, unitTypes: UNIT_TYPES, playerCols: PLAYER_COLS, unitCols: UNIT_COLS, players, numLandTiles: g.numLandTiles(),
    terrainZ: b64z(terrain), ownersZ: b64z(asU8(st.shadow)), terrainBits: "bit7=terre, bit6=rivage, bit5=ocean, bits0-4=magnitude (GameMapImpl)" };
}

export function viewerFrame(env: OFEnv) {
  const { st, fresh } = ensure(env); const g: any = env.game, m: any = g.map();
  const out: any = { tick: env.tick, spawnPhase: g.inSpawnPhase(), error: env.error ?? null, resync: fresh, seq: ++st.seq };
  // tuiles : seules celles signalees par le moteur, filtrees sur changement reel
  const idx: number[] = [], val: number[] = [];
  for (const r of st.dirty) { st.dirtyFlag[r] = 0; const w = ownerWord(m, r); if (w !== st.shadow[r]) { st.shadow[r] = w; idx.push(r); val.push(w); } }
  st.dirty.length = 0;
  const ib = new Uint32Array(idx), vb = new Uint16Array(val);
  out.nTiles = idx.length; out.tilesZ = idx.length ? b64z(Buffer.concat([asU8(ib), asU8(vb)])) : "";
  out.newPlayers = newPlayers(env, st); out.players = playersRows(env);
  Object.assign(out, relations(env));
  // unites : delta par identifiant
  const up: number[][] = [], seen = new Set<number>(); const counts: Record<string, number> = {};
  for (const u of g.units()) {
    if (!u.isActive()) continue; const row = unitRow(m, u); seen.add(row[0]); counts[u.type()] = (counts[u.type()] ?? 0) + 1;
    const prev = st.units.get(row[0]); let same = !!prev; if (prev) for (let i = 1; i < row.length; i++) if (prev[i] !== row[i]) { same = false; break; }
    if (!same) { up.push(row); st.units.set(row[0], row); }
  }
  const del: number[] = []; for (const id of st.units.keys()) if (!seen.has(id)) { del.push(id); st.units.delete(id); }
  out.unitsUp = up; out.unitsDel = del; out.unitCounts = counts; out.nUnits = seen.size;
  out.win = winInfo(env); out.events = st.events; out.eventsDropped = st.eventsDropped; st.events = []; st.eventsDropped = 0;
  if (fresh) { out.fullUnits = true; }
  return out;
}

/** Recalcul INDEPENDANT (balayage direct, requetes moteur) pour auditer le delta : sert aux tests de coherence. */
export function viewerAudit(env: OFEnv) {
  const { st } = ensure(env); const g: any = env.game, m: any = g.map(), N = st.W * st.H;
  const scan = new Uint16Array(N); const perOwner = new Map<number, number>(); let mismatch = 0, firstMismatch = -1;
  for (let i = 0; i < N; i++) { const w = ownerWord(m, i); scan[i] = w; if (w !== st.shadow[i]) { mismatch++; if (firstMismatch < 0) firstMismatch = i; } const o = w & 0x7fff; if (o) perOwner.set(o, (perOwner.get(o) ?? 0) + 1); }
  const unitCounts: Record<string, number> = {}; for (const t of UNIT_TYPES) { const n = g.unitCount(t as any); if (n) unitCounts[t] = n; }
  const byG: Record<string, number> = {}, inactive: Record<string, number> = {}, byP: Record<string, number> = {}, byPlayerCount: Record<string, number> = {}, underC: Record<string, number> = {}, deadOwned: Record<string, number> = {};
  for (const u of g.units()) { if (u.isActive()) byG[u.type()] = (byG[u.type()] ?? 0) + 1; else inactive[u.type()] = (inactive[u.type()] ?? 0) + 1; }
  for (const p of g.allPlayers()) { for (const u of p.units()) { if (u.isActive()) { byP[u.type()] = (byP[u.type()] ?? 0) + 1; if (!p.isAlive()) deadOwned[u.type()] = (deadOwned[u.type()] ?? 0) + 1; if (u.isUnderConstruction?.()) underC[u.type()] = (underC[u.type()] ?? 0) + 1; } } for (const t of UNIT_TYPES) { const n = p.unitCount(t as any); if (n) byPlayerCount[t] = (byPlayerCount[t] ?? 0) + n; } }
  const per = g.allPlayers().map((p: any) => ({ sid: p.smallID(), alive: p.isAlive(), tiles: p.numTilesOwned(), scanTiles: perOwner.get(p.smallID()) ?? 0, troops: Math.round(p.troops()), gold: Number(p.gold()), allies: p.allies().map((a: any) => a.smallID()).sort((a: number, b: number) => a - b) }));
  return { tick: env.tick, mismatch, firstMismatch, perPlayer: per, unitCounts, unitCountsGameUnits: byG, unitCountsPlayerUnits: byP, unitCountsPlayerUnitCount: byPlayerCount, inactiveInGameUnits: inactive, underConstruction: underC, ownedByDeadPlayers: deadOwned, pendingDirty: st.dirty.length };
}

export function viewerOwners(env: OFEnv) { const { st } = ensure(env); return { W: st.W, H: st.H, tick: env.tick, ownersZ: b64z(asU8(st.shadow)) }; }
