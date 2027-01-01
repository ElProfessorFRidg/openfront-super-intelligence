// Controle de la voie `lazy` (cands.mts, boatCandidatesLazy) contre la reference (canBuildTransportShip du moteur, boucle complete) sur des etats REELS :
// tous les EVERY ticks, pour CHAQUE joueur vivant (agent compris ou non), les deux listes doivent etre egales champ par champ, dans le meme ordre.
// La voie lazy est executee d'abord. Variantes de (maxN, stride) tirees en rotation, pour exercer aussi les rangs 2 et 3 et l'arret anticipe.
// Usage (cwd = vendor/openfront-engine) : node --import tsx osi/scripts/lazy_check.mts MAP BOTS TICKS EVERY [compact] [seed=xxxxxxxx] [break]
//   break : sabotage volontaire (test negatif) -> des ecarts DOIVENT etre signales
import { OFEnv } from "../env.mts";
import { installTicks } from "../ticks.mts";
import { boatCandidatesFor } from "../cands.mts";
import { boatStats } from "../fast.mts";
const [MAP = "Europe", BOTS = "20", TICKS = "2000", EVERY = "200", ...rest] = process.argv.slice(2);
const seed = rest.find((r) => r.startsWith("seed="))?.slice(5) ?? "lzy00001", BREAK = rest.includes("break");
installTicks();
const env = new OFEnv();
await env.reset({ map: MAP, bots: Number(BOTS), difficulty: "Medium", compact: rest.includes("compact"), seed, agents: 0 } as any);
const SH: [number, number][] = [[24, 6], [24, 6], [8, 6], [60, 9], [400, 12]];
const st = { lists: 0, nonEmpty: 0, full: 0, cands: 0, mismatches: 0, ticks: 0, lazyMs: 0, refMs: 0 }; let k = 0;
for (let t = 1; t <= Number(TICKS); t++) {
  env.stepTick(); st.ticks = t;
  if (t % Number(EVERY)) continue;
  for (const p of env.game.players() as any[]) {
    if (!p.isAlive()) continue;
    const [n, s] = SH[k++ % SH.length];
    const t0 = performance.now(); const a = boatCandidatesFor(env, p, n, s, "lazy"); const t1 = performance.now();
    if (BREAK && a.length > 1) a[a.length - 1] = { ...a[a.length - 1], src: a[a.length - 1].src + 1 };
    const b = boatCandidatesFor(env, p, n, s, "ref"); const t2 = performance.now();
    st.lazyMs += t1 - t0; st.refMs += t2 - t1; st.lists++; if (b.length) st.nonEmpty++; if (b.length === n) st.full++; st.cands += b.length;
    if (JSON.stringify(a) !== JSON.stringify(b)) { st.mismatches++; if (st.mismatches < 5) console.log(JSON.stringify({ ECART: p.id(), t, n, s, la: a.length, lb: b.length, i: b.findIndex((x, i) => JSON.stringify(x) !== JSON.stringify(a[i])) })); }
  }
}
console.log(JSON.stringify({ map: MAP, bots: BOTS, seed, ...st, lazyMs: Math.round(st.lazyMs), refMs: Math.round(st.refMs), waterVersion: env.game.map().waterVersion(), boatStats }));
process.exit(st.mismatches ? 1 : 0);
