// Trajectoire DIFFERENTIELLE d'une partie sans agent (bots + nations), avec restauration de snapshot et changement de carte/taille dans le MEME processus.
// Imprime une ligne JSON par etape : hash moteur a CHAQUE tick (GameImpl.hash) agrege, sha256 du snapshot COMPLET tous les K ticks, recensement (eau,
// fallout, unites). A lancer avec et sans OFSI_TICKS : les deux sorties doivent etre IDENTIQUES (perf/ticks_replay_diff.sh).
// Sequence : partie A (MAP) jusqu'a T2 avec snapshot S a T1 ; restauration de S et rejeu T1->T2 (doit egaler le premier passage) ; puis partie B sur
// MAP2 (taille opposee Normal<->Compact) pendant T3 ticks dans le meme processus (fuites d'etat entre parties).
// Usage (cwd = vendor/openfront-engine) : node --import tsx osi/scripts/ticks_replay.mts MAP BOTS T1 T2 K [compact] [seed=..] [diff=..] [gold] [map2=Iceland:100] [t3=600]
import { createHash } from "crypto";
import { OFEnv } from "../env.mts";
import { installTicks, ticksList, stats } from "../ticks.mts";
import { MirvExecution } from "@openfront/engine/execution/MIRVExecution";
import { NukeExecution } from "@openfront/engine/execution/NukeExecution";
import { UnitType } from "@openfront/engine-api/game/GameTypes";

const args = process.argv.slice(2);
const [MAP = "Europe", BOTS = "20", T1s = "1500", T2s = "3000", Ks = "100", ...rest] = args;
const opt = (k: string, d: string) => rest.find((r) => r.startsWith(k + "="))?.slice(k.length + 1) ?? d;
const compact = rest.includes("compact"), seed = opt("seed", "rpl00001"), difficulty = opt("diff", "Medium") as any;
const overrides: any = rest.includes("gold") || rest.includes("water") ? {} : undefined;   // SCENARIOS DE TEST (couverture bombes/MIRV/eau), jamais pour l entrainement
if (rest.includes("gold")) Object.assign(overrides, { infiniteGold: true, instantBuild: true });
if (rest.includes("water")) Object.assign(overrides, { waterNukes: true });   // bombes -> eau (waterVersion > 0)
const STRIKE = Number(opt("strike", "0"));   // au tick STRIKE : la nation possedant un silo lance un MIRV et une bombe H sur le plus grand rival (meme ordre dans les deux voies)
const [map2, bots2] = opt("map2", "Iceland:100").split(":"); const T3 = Number(opt("t3", "600"));
const T1 = Number(T1s), T2 = Number(T2s), K = Number(Ks);
installTicks();
const env = new OFEnv();
const out = (o: any) => console.log(JSON.stringify(o));
function census(g: any) {
  const units: Record<string, number> = {}; for (const u of g.units()) units[u.type()] = (units[u.type()] ?? 0) + 1;
  return { tick: g.ticks(), waterVersion: g.map().waterVersion(), fallout: g.numTilesWithFallout?.(), alive: g.players().length, units };
}
/** Frappe scriptee (couverture MIRV / bombe H / eau), tous les 50 ticks de STRIKE a STRIKE+1500 : chaque joueur (ordre smallID) ayant un silo PRET
 *  (actif, hors recharge, construit) et qui peut lancer (canBuild) vise une tuile de frontiere du plus grand autre joueur ; un MIRV aux rondes paires,
 *  une bombe H aux rondes impaires. Executions ajoutees directement (meme chemin que les intents « build_unit » apres validation). Au plus 3 par ronde. */
function strike(g: any, label: string) {
  const round = (g.ticks() - STRIKE) / 50, type = round % 2 === 0 ? UnitType.MIRV : UnitType.HydrogenBomb;
  const ps = g.players().slice().sort((a: any, b: any) => a.smallID() - b.smallID()); let n = 0;
  if (round === 0) {                                   // ronde 0 : silos scriptes (canBuild -> tuile ; buildUnit comme ConstructionExecution) pour les 3 plus grands joueurs
    const big = ps.slice().sort((a: any, b: any) => b.numTilesOwned() - a.numTilesOwned() || a.smallID() - b.smallID()).slice(0, 3); let built = 0;
    for (const p of big) { p.addGold(1_000_000_000_000n); const ts: number[] = []; p.tiles().forEach((t: number) => { if (ts.length < 400) ts.push(t); });
      for (let i = ts.length - 1; i >= 0; i -= 37) { const sp = p.canBuild(UnitType.MissileSilo, ts[i]); if (sp !== false) { p.buildUnit(UnitType.MissileSilo, sp, {}); built++; break; } } }
    out({ label, silos_built: built }); return;
  }
  for (const p of ps) {
    if (!p.units(UnitType.MissileSilo).some((s: any) => s.isActive() && !s.isInCooldown() && !s.isUnderConstruction())) continue;
    const tgt = ps.filter((q: any) => q !== p).sort((a: any, b: any) => b.numTilesOwned() - a.numTilesOwned() || a.smallID() - b.smallID())[0];
    if (!tgt) continue;
    const bt: number[] = []; tgt.borderTiles().forEach((t: number) => bt.push(t));
    if (bt.length === 0) continue;
    const dst = bt[Math.floor(bt.length / 2)];
    if (p.canBuild(type, dst) === false) continue;
    g.addExecution(type === UnitType.MIRV ? new MirvExecution(p, dst) : new NukeExecution(UnitType.HydrogenBomb as any, p, dst));
    n++; if (n >= 3) break;
  }
  if (n) out({ label, strike_at: g.ticks(), type, launchers: n });
}
function run(label: string, until: number, snapAt: number | null): Uint8Array | null {
  const g: any = env.game; const h = createHash("sha256"); let snap: Uint8Array | null = null; let n = 0;
  while (env.tick < until) {
    if (!env.stepTick([])) { out({ label, stop: "moteur", tick: env.tick, error: env.error?.slice(0, 300) }); break; }
    h.update(String(g.hash())); h.update(","); n++;
    if (STRIKE > 0 && env.tick >= STRIKE && env.tick <= STRIKE + 1500 && (env.tick - STRIKE) % 50 === 0 && label !== "B") strike(g, label);
    if (snapAt !== null && env.tick === snapAt) snap = env.snapshot();
    if (env.tick % K === 0) { const s = env.snapshot(); out({ label, tick: env.tick, snap_sha: createHash("sha256").update(s).digest("hex").slice(0, 24), bytes: s.length, tickhash: h.copy().digest("hex").slice(0, 24), wv: g.map().waterVersion(), fallout: g.numTilesWithFallout?.(), mirvUnits: g.units(UnitType.MIRV, UnitType.MIRVWarhead).length }); }
    if (g.getWinner?.()) { out({ label, stop: "gagnant", tick: env.tick }); break; }
  }
  out({ label, end: census(g), ticks_run: n });
  return snap;
}
await env.reset({ map: MAP, seed, agents: 0, bots: Number(BOTS), compact, difficulty, overtime: true, overrides });
const S = run("A", T2, T1);
if (S) { await env.restore(S); out({ label: "restore", tick: env.tick }); run("A'", T2, null); }
else out({ label: "restore", skipped: "pas de snapshot (partie terminee avant T1)" });
await env.reset({ map: map2, seed: seed.slice(0, 7) + "b", agents: 0, bots: Number(bots2), compact: !compact, difficulty, overtime: true, overrides });
run("B", T3, null);
out({ fin: true, ticks_on: ticksList(), stats });   // ligne de diagnostic : seule ligne qui differe entre voies (exclue de la comparaison)
