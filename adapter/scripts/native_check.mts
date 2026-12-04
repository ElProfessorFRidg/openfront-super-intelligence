// Verification sur FIXTURES (vraies cartes, vraie partie) + micro-banc des noyaux : reference TS (copie exacte du demon) vs TS rapide vs natif Rust (si charge).
// Usage (cwd = vendor/openfront-engine) : OFSI_NATIVE=1 node --import tsx osi/scripts/native_check.mts World [compact] [ticks]
// MICRO-banc uniquement : ne dit rien du gain de bout en bout (voir perf/bench_engine.py). Sortie : une ligne JSON ; code 1 si une egalite echoue.
import { OFEnv } from "../env.mts";
import { landCompRef, landMask, labelTS, labelNative, grid2Fast, borderOwners, nativeInfo, mapKeyOf } from "../fast.mts";

const [mapName = "World", c2 = "", t3 = "600"] = process.argv.slice(2);
const compact = c2 === "compact"; const ticks = Number(compact ? t3 : (c2 && c2 !== "compact" ? c2 : t3));
const env = new OFEnv();
await env.reset({ map: mapName, seed: "natchk01", agents: 1, bots: 100, compact, difficulty: "Medium" } as any);
for (let i = 0; i < ticks; i++) env.stepTick([]);              // les bots apparaissent et s'etendent : grille non triviale
const m: any = env.game.map(), W = m.width(), H = m.height();

function time<T>(f: () => T, reps = 5): { ms: number; v: T } { let v!: T; const ts: number[] = []; for (let r = 0; r < reps; r++) { const t = performance.now(); v = f(); ts.push(performance.now() - t); } ts.sort((a, b) => a - b); return { ms: +ts[ts.length >> 1].toFixed(3), v }; }
const eqI32 = (a: Int32Array, b: Int32Array) => a.length === b.length && a.every((x, i) => x === b[i]);
const eqArr = (a: ArrayLike<number>, b: ArrayLike<number>) => a.length === b.length && Array.prototype.every.call(a, (x: number, i: number) => x === b[i]);
const res: any = { map: mapName, compact, W, H, tiles: W * H, ticks, native: nativeInfo(), ok: true };

// 1) composantes de terre
const ref = time(() => landCompRef(m), 3), mask = time(() => landMask(m), 3), ts = time(() => labelTS(mask.v, W, H), 3);
res.land = { components: ref.v.sizes.length, ref_ms: ref.ms, mask_ms: mask.ms, ts_ms: ts.ms, ts_equal: eqI32(ref.v.comp, ts.v.comp) && eqArr(ref.v.sizes, ts.v.sizes) };
const nat = labelNative(mask.v, W, H);
if (nat) { const tn = time(() => labelNative(mask.v, W, H)!, 3); res.land.native_ms = tn.ms; res.land.native_equal = eqI32(ref.v.comp, nat.comp) && eqArr(ref.v.sizes, nat.sizes); }
res.ok &&= res.land.ts_equal && (res.land.native_equal ?? true);

// 2) grid2 (pour chaque joueur vivant comme « moi » : couvre mine / allie / autre)
function gridRef(me: any, size = 32) {                       // COPIE EXACTE de la branche de reference de daemon.mts (case "grid2")
  const blk = Math.max(1, Math.ceil(Math.max(W, H) / size)), gw = Math.ceil(W / blk), gh = Math.ceil(H / blk);
  const data = new Float32Array(gw * gh * 4); const allies = new Set(me ? me.allies().map((a: any) => a.smallID()) : []);
  for (let by = 0; by < gh; by++) for (let bx = 0; bx < gw; bx++) {
    let n = 0, land = 0, mine = 0, ally = 0, foe = 0;
    for (let y = by * blk; y < Math.min(H, (by + 1) * blk); y += 2) for (let x = bx * blk; x < Math.min(W, (bx + 1) * blk); x += 2) {
      const r = m.ref(x, y); n++; if (!m.isLand(r)) continue; land++;
      if (m.hasOwner(r)) { const o = m.ownerID(r); if (me && o === me.smallID()) mine++; else if (allies.has(o)) ally++; else foe++; }
    }
    const i = (by * gw + bx) * 4; data[i] = n ? land / n : 0; data[i + 1] = n ? mine / n : 0; data[i + 2] = n ? ally / n : 0; data[i + 3] = n ? foe / n : 0;
  }
  return Array.from(data, (v) => Math.round(v * 100) / 100);
}
const fastG = (me: any, nat: boolean) => { const r = grid2Fast(m, mapKeyOf(env), 32, me ? me.smallID() : null, new Set(me ? me.allies().map((a: any) => a.smallID()) : []), nat)!; return Array.from(r.data, (v) => Math.round(v * 100) / 100); };
const alive = env.game.players().filter((p: any) => p.isAlive()); const probe = [null, ...alive.slice(0, 20)];
let gEq = true, gEqN = true;
for (const me of probe) { const r = gridRef(me); gEq &&= eqArr(r, fastG(me, false)); if (nativeInfo().loaded) gEqN &&= eqArr(r, fastG(me, true)); }
const me0 = alive[0];
res.grid = { players_checked: probe.length, ref_ms: time(() => gridRef(me0)).ms, ts_ms: time(() => fastG(me0, false)).ms, ts_equal: gEq };
if (nativeInfo().loaded) { res.grid.native_ms = time(() => fastG(me0, true)).ms; res.grid.native_equal = gEqN; }
res.ok &&= gEq && gEqN;

// 3) frontiere : sharesBorderWith par joueur (reference) vs un parcours (rapide), pour le plus grand joueur
const big = alive.slice().sort((a: any, b: any) => b.numTilesOwned() - a.numTilesOwned())[0];
const others = env.game.players().filter((p: any) => p !== big && p.isAlive());
const bRef = time(() => others.map((p: any) => big.sharesBorderWith(p))), bFast = time(() => { const s = borderOwners(big, m); return others.map((p: any) => s.has(p.smallID())); });
res.border = { me_tiles: big.numTilesOwned(), me_border: big.borderTiles().size, others: others.length, ref_ms: bRef.ms, fast_ms: bFast.ms, equal: eqArr(bRef.v.map(Number), bFast.v.map(Number)) };
res.ok &&= res.border.equal;

// 4) cout fixe du pont FFI (appel natif sur un petit TypedArray)
if (nativeInfo().loaded) {
  const N = (globalThis as any).NATIVE_N ?? 200000; const x = new Uint8Array(16); const nat: any = (await import("module")).createRequire(import.meta.url)(process.env.OFSI_NATIVE_PATH || new URL("../../../../native/ofsi_kernels/ofsi_kernels.node", import.meta.url).pathname);
  const t = performance.now(); for (let i = 0; i < N; i++) nat.noop(x); const ns = (performance.now() - t) * 1e6 / N;
  const tj = performance.now(); let s = 0; for (let i = 0; i < N; i++) s += x[i & 15]; const nsj = (performance.now() - tj) * 1e6 / N;
  res.ffi = { calls: N, ns_per_call: +ns.toFixed(1), js_loop_ns_per_iter: +nsj.toFixed(2) };
}
console.error(JSON.stringify(res));
process.stderr.write("", () => process.exit(res.ok ? 0 : 1));
