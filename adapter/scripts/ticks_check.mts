// Verification METHODE PAR METHODE des surcharges OFSI_TICKS (adapter/ticks.mts) sur des etats REELS. Une partie (bots + nations, aucun agent) est jouee
// AVEC les surcharges actives ; pendant la partie :
//   clusters : tous les K ticks, pour chaque PlayerExecution vivante, l'original (ORIG) et la surcharge sont executes sur le MEME etat, le tableau de travail
//              partage (visited + generation) etant restaure entre les deux ; on compare la SORTIE et les ECRITURES de travail (visited entier, generation) ;
//              chronometrage des deux (ordre alterne).
//   attack   : CHAQUE appel de EngineConfig.attackLogic du jeu est aussi calcule par l'original ; les 3 champs doivent etre egaux bit a bit (Object.is).
//   mirv     : CHAQUE appel de NationStructureBehavior.isMirvWorthSavingFor du jeu est aussi calcule par l'original exporte (NationMIRVBehavior), ainsi que
//              mirvLeakShare(original) == copie pour la cible meneuse en territoire, bit a bit.
// Usage (cwd = vendor/openfront-engine) : OFSI_TICKS=1 node --import tsx osi/scripts/ticks_check.mts MAP BOTS TICKS EVERY [compact] [seed=xxxxxxxx] [diff=Hard]
//         --hashes : empreintes des sources d'origine et des fichiers copies (a reporter dans PINNED / PINNED_FILES de ticks.mts)
import { OFEnv } from "../env.mts";
import { installTicks, ORIG, srcHash, fileHash, PINNED_FILES, ticksList, stats as tstats, isMirvWorthSavingForFast, mirvLeakShareFast, largeTerritoryBonusMemo, largeTerritoryBonusRef } from "../ticks.mts";
import { PlayerExecution } from "@openfront/engine/execution/PlayerExecution";
import { EngineConfig } from "@openfront/engine/configuration/EngineConfig";
import { NationStructureBehavior } from "@openfront/engine/execution/nation/NationStructureBehavior";
import { isMirvWorthSavingFor, mirvLeakShare } from "@openfront/engine/execution/nation/NationMIRVBehavior";
import { GameImpl } from "@openfront/engine/game/GameImpl";
import { tileTraversalScratch } from "@openfront/engine/game/TileTraversalScratch";
import { PlayerType, UnitType } from "@openfront/engine-api/game/GameTypes";

const args = process.argv.slice(2);
if (args[0] === "--hashes") {
  const PE = PlayerExecution.prototype as any;
  for (const n of ["calculateClusters", "floodComponent"]) console.log(`PlayerExecution.${n}`, srcHash(PE[n]));
  console.log("EngineConfig.attackLogic", srcHash((EngineConfig.prototype as any).attackLogic));
  console.log("NationStructureBehavior.isMirvWorthSavingFor", srcHash((NationStructureBehavior.prototype as any).isMirvWorthSavingFor));
  for (const n of ["conquer", "relinquish"]) console.log(`GameImpl.${n}`, srcHash((GameImpl.prototype as any)[n]));
  for (const f of Object.keys(PINNED_FILES)) console.log("FILE", f, fileHash(f));
  process.exit(0);
}
if (args[0] === "--ltb") {   // balayage EXHAUSTIF de largeTerritoryBonus memorisee vs calcul direct pour n = 0..N et les 3 profondeurs (bit a bit)
  const N = Number(args[1] ?? 3_000_000); let bad = 0;
  for (const d of [0.7, 0.3, 0.73]) for (let n = 0; n <= N; n++) { const a = largeTerritoryBonusRef(n, d), b = largeTerritoryBonusMemo(n, d), c = largeTerritoryBonusMemo(n, d); if (!Object.is(a, b) || !Object.is(a, c)) bad++; }
  console.log(JSON.stringify({ ltb_sweep: N, depths: 3, mismatches: bad, ...tstats })); process.exit(bad ? 1 : 0);
}
const [MAP = "Europe", BOTS = "20", TICKS = "2000", EVERY = "50", ...rest] = args;
const compact = rest.includes("compact"); const seed = rest.find((r) => r.startsWith("seed="))?.slice(5) ?? "tck00001";
const difficulty = (rest.find((r) => r.startsWith("diff="))?.slice(5) ?? "Medium") as any;
const overrides = rest.includes("gold") ? { infiniteGold: true, instantBuild: true } : undefined;   // SCENARIO DE TEST (couverture bombes/MIRV/eau), jamais pour l'entrainement
installTicks();
const ON = new Set(ticksList());
const stats = { checks: 0, clusters: 0, multi: 0, floods: 0, fallout: 0, tCalcRef: 0, tCalcFast: 0, tFloodRef: 0, tFloodFast: 0,
  attackCalls: 0, attackPlayer: 0, attackFallout: 0, attackDefPost: 0, attackTraitor: 0, mirvCalls: 0, mirvTrue: 0, leakChecks: 0, leakBelow1: 0, invChecks: 0, mismatches: 0 };
let curTick = 0;
function fail(what: string, extra: any = {}) { stats.mismatches++; if (stats.mismatches < 20) console.log(JSON.stringify({ MISMATCH: what, tick: curTick, ...extra })); }
const sameArr = (a: ArrayLike<any>, b: ArrayLike<any>) => { if (a.length !== b.length) return false; for (let i = 0; i < a.length; i++) if (!Object.is(a[i], b[i])) return false; return true; };

// ---- attack : comparaison a chaque appel
if (ON.has("attack")) {
  const EP = EngineConfig.prototype as any, REF = ORIG.get("EngineConfig.attackLogic")!, FAST = EP.attackLogic;
  EP.attackLogic = function (input: any) {
    const a = REF.call(this, input), b = FAST.call(this, input); stats.attackCalls++;
    if (input.defender) stats.attackPlayer++; if (input.falloutRatio !== null) stats.attackFallout++; if (input.defenderHasDefensePost) stats.attackDefPost++; if (input.defender?.isTraitor) stats.attackTraitor++;
    if (!Object.is(a.attackerTroopLoss, b.attackerTroopLoss) || !Object.is(a.defenderTroopLoss, b.defenderTroopLoss) || !Object.is(a.tickFraction, b.tickFraction) || Object.keys(a).join() !== Object.keys(b).join())
      fail("attackLogic", { input, a, b });
    return b;
  };
}
// ---- mirv : comparaison a chaque appel
if (ON.has("mirv")) {
  const NP = NationStructureBehavior.prototype as any, FAST = NP.isMirvWorthSavingFor;
  NP.isMirvWorthSavingFor = function () {
    const memoBefore = this.mirvWorthSavingMemo?.tick === this.game.ticks();
    const b = FAST.call(this);
    if (!memoBefore) {
      stats.mirvCalls++; if (b) stats.mirvTrue++;
      const a = isMirvWorthSavingFor(this.game, this.player), c = isMirvWorthSavingForFast(this.game, this.player);
      if (a !== b || c !== b) fail("isMirvWorthSavingFor", { player: this.player.id(), a, b, c });
      const g = this.game, me = this.player; let lead: any = null;
      for (const p of g.players()) if (p !== me && p.type() !== PlayerType.Bot && !me.isOnSameTeam(p) && (lead === null || p.numTilesOwned() > lead.numTilesOwned())) lead = p;
      if (lead) { const x = mirvLeakShare(g, me, lead), y = mirvLeakShareFast(g, me, lead); stats.leakChecks++; if (x < 1) stats.leakBelow1++; if (!Object.is(x, y)) fail("mirvLeakShare", { x, y }); }
    }
    return b;
  };
}

const env = new OFEnv();
await env.reset({ map: MAP, seed, agents: 0, bots: Number(BOTS), compact, difficulty, overtime: true, overrides });
const g: any = env.game;

// ---- clusters : comparaison sur etats reels tous les K ticks
const PE = PlayerExecution.prototype as any;
const FASTC = { calc: PE.calculateClusters, flood: PE.floodComponent };
const REFC = { calc: ORIG.get("PlayerExecution.calculateClusters"), flood: ORIG.get("PlayerExecution.floodComponent") };
function checkClusters() {
  const execs: any[] = g.execs.filter((e: any) => e instanceof PlayerExecution && e.isActive() && e.player?.isAlive());
  const scratch = tileTraversalScratch(g);
  for (const pe of execs) {
    stats.checks++;
    const flip = (stats.checks & 1) === 1;                     // ordre alterne (ref d'abord / surcharge d'abord)
    const runCalc = (f: Function, ref: boolean) => { const t = performance.now(); const o = f.call(pe); if (ref) stats.tCalcRef += performance.now() - t; else stats.tCalcFast += performance.now() - t; return o; };
    const v0 = scratch.visited.slice(), g0 = scratch.gen;
    const X = runCalc(flip ? FASTC.calc : REFC.calc!, !flip);
    const vA = scratch.visited.slice(), gA = scratch.gen;
    scratch.visited.set(v0); scratch.gen = g0;
    const Y = runCalc(flip ? REFC.calc! : FASTC.calc, flip);
    const A = flip ? Y : X, B = flip ? X : Y;
    if (gA !== scratch.gen || !sameArr(vA, scratch.visited)) fail("calculateClusters:visited", { player: pe.player.id() });
    if (A.clusters.length !== B.clusters.length || !A.clusters.every((c: number[], i: number) => sameArr(c, B.clusters[i])) || !sameArr(A.boxes, B.boxes)) fail("calculateClusters:sortie", { player: pe.player.id() });
    stats.clusters += A.clusters.length; if (A.clusters.length > 1) stats.multi++;
    if (A.clusters.length === 0) continue;
    const v1 = scratch.visited.slice(), g1 = scratch.gen;
    const runFlood = (ref: boolean) => { PE.floodComponent = ref ? REFC.flood : FASTC.flood; const t = performance.now(); const o = pe.floodTerritoryAreas(A.clusters); if (ref) stats.tFloodRef += performance.now() - t; else stats.tFloodFast += performance.now() - t; PE.floodComponent = FASTC.flood; return o; };
    const P = runFlood(!flip);
    const vFA = scratch.visited.slice(), gFA = scratch.gen;
    scratch.visited.set(v1); scratch.gen = g1;
    const Q = runFlood(flip);
    const FA = flip ? Q : P, FB = flip ? P : Q;
    stats.floods++; if (FA.territoryFallout.some(Boolean)) stats.fallout++;
    if (gFA !== scratch.gen || !sameArr(vFA, scratch.visited)) fail("floodComponent:visited", { player: pe.player.id() });
    if (!sameArr(FA.clusterSizes, FB.clusterSizes) || !sameArr(FA.territoryAreas, FB.territoryAreas) || !sameArr(FA.territoryFallout, FB.territoryFallout)
        || FA.maxTerritoryArea !== FB.maxTerritoryArea || !FA.clusterTileTIds.every((c: Int32Array, i: number) => sameArr(c, FB.clusterTileTIds[i]))) fail("floodComponent:sortie", { player: pe.player.id() });
  }
}
// ---- border : invariant I (t possedee : t dans owner._borderTiles <=> isBorder(t)) et coherence _tiles <=> ownerID, sur TOUTE la carte
function checkBorderInvariant() {
  const m = g.map(), N = m.width() * m.height(); stats.invChecks++;
  const owned = new Int32Array(4096);
  for (const p of g.allPlayers()) {
    const sid = p.smallID(); let bad = 0;
    p._tiles.forEach((t: number) => { if (m.ownerID(t) !== sid) bad++; });
    p._borderTiles.forEach((t: number) => { if (m.ownerID(t) !== sid || !m.isBorder(t)) bad++; });
    owned[sid] = p._tiles.size;
    if (bad) fail("invariant:ensembles", { player: p.id(), bad });
  }
  const cnt = new Int32Array(4096);
  for (let t = 0; t < N; t++) { const o = m.ownerID(t); if (o === 0) continue; cnt[o]++; const p = g.playerBySmallID(o); if (m.isBorder(t) !== p._borderTiles.has(t)) { fail("invariant:I", { t }); return; } }
  for (const p of g.allPlayers()) if (cnt[p.smallID()] !== owned[p.smallID()]) fail("invariant:compte", { player: p.id() });
}
const T = Number(TICKS), K = Number(EVERY); const t0 = performance.now(); let lastTick = 0;
for (let i = 0; i < T; i++) {
  if (!env.stepTick([])) { console.log(JSON.stringify({ stop: "moteur", tick: env.tick, error: env.error?.slice(0, 300) })); break; }
  lastTick = curTick = env.tick;
  if (ON.has("border") && K > 0 && env.tick % K === 0) checkBorderInvariant();
  if (ON.has("clusters") && K > 0 && !g.inSpawnPhase() && env.tick % K === 0) checkClusters();
  if (g.getWinner?.()) { console.log(JSON.stringify({ stop: "gagnant", tick: env.tick })); break; }
}
const r = (x: number) => Math.round(x);
const units: Record<string, number> = {}; for (const u of g.units()) units[u.type()] = (units[u.type()] ?? 0) + 1;
console.log(JSON.stringify({ map: MAP, bots: Number(BOTS), compact, difficulty, seed, overrides: overrides ?? null, on: [...ON], ticks: lastTick, wall_s: r((performance.now() - t0) / 100) / 10, waterVersion: g.map().waterVersion(),
  falloutTiles: g.numTilesWithFallout?.(), mirvLaunched: units[UnitType.MIRV] ?? 0, units, ...stats, tCalcRef: r(stats.tCalcRef), tCalcFast: r(stats.tCalcFast), tFloodRef: r(stats.tFloodRef), tFloodFast: r(stats.tFloodFast),
  ticksStats: tstats, ok: stats.mismatches === 0 }));
process.exit(stats.mismatches === 0 ? 0 : 1);
