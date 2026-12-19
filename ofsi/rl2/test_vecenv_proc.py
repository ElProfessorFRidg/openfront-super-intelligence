"""Equivalence VecEnv2 (threads) / VecEnv2Proc (processus) : memes parties (graine fixe), memes actions pseudo-aleatoires LEGALES (derivees des masques), observations, recompenses et fins d'episode IDENTIQUES."""
import sys, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np
from ofsi.rl2.vecenv2 import VecEnv2
from ofsi.rl2.vecenv2_proc import VecEnv2Proc
from ofsi.rl2 import space as S
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
CF = [{"map": "Onion", "bots": 6, "difficulty": "Easy", "_seed": "pe000001"}, {"map": "Pangaea", "bots": 8, "difficulty": "Medium", "_seed": "pe000002"}]
def make(cls):
    it = iter(range(10**6)); return cls(2, lambda: dict(CF[next(it) % 2]), max_steps=40)
def act(o, rng):
    if o is None: return []
    if o["type_mask"][S.T["SPAWN"]] and o["ptr_mask"][S.T["SPAWN"]].any(): return [(S.T["SPAWN"], int(rng.choice(list(np.flatnonzero(o["ptr_mask"][S.T["SPAWN"]])))), 0)]
    tl = [t for t in np.flatnonzero(o["type_mask"]) if t != S.T["STOP"]]; A = []
    for _ in range(rng.randint(0, 2)):
        if not tl: break
        t = rng.choice(tl); pl = np.flatnonzero(o["ptr_mask"][t]); A.append((int(t), int(rng.choice(list(pl))) if len(pl) else 0, rng.randrange(len(S.FRACS))))
    return A
def main():
    global ok
    A, B = make(VecEnv2), make(VecEnv2Proc); ra, rb = random.Random(7), random.Random(7); same_obs = same_rew = same_done = True; ends = 0; n = 0
    def eq(x, y): return (x is None and y is None) or (x is not None and y is not None and all(np.array_equal(x[k], y[k]) for k in x))
    same_obs = all(eq(A.obs[i], B.obs[i]) for i in range(2))
    for step in range(130):
        aa = [act(A.obs[i], ra) for i in range(2)]; bb = [act(B.obs[i], rb) for i in range(2)]
        if aa != bb: same_obs = False; break
        r1, d1, i1 = A.step(aa); r2, d2, i2 = B.step(bb); n += 1
        same_rew &= (np.allclose(r1, r2)); same_done &= (d1 == d2); ends += sum(d1)
        same_obs &= all(eq(A.obs[i], B.obs[i]) for i in range(2))
        same_done &= all((x is None) == (y is None) and (x is None or (x["end"], x["steps"], x["win"]) == (y["end"], y["steps"], y["win"])) for x, y in zip(i1, i2))
        if not (same_obs and same_rew and same_done): break
    check(f"observations IDENTIQUES sur {n} pas ({ends} fins d'episode incluses)", same_obs); check("recompenses identiques", same_rew); check("fins d'episode identiques (issue, nombre de pas)", same_done)
    check("statistiques d'actions invalides propagees", (A.sess[0].exec_n, A.sess[1].exec_n) == (B.sess[0].exec_n, B.sess[1].exec_n))
    A.close(); B.close(); print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
