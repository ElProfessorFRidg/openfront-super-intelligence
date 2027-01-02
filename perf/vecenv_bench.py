"""Debit de l'environnement SEUL (actions aleatoires legales, sans reseau) : threads (VecEnv2) contre processus (VecEnv2Proc), + taille des observations echangees. Usage : python perf/vecenv_bench.py 4,6"""
import sys, time, pickle, random, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
from ofsi.rl2.vecenv2 import VecEnv2
from ofsi.rl2.vecenv2_proc import VecEnv2Proc
from ofsi.rl2 import space as S

def act(o, rng):
    if o is None: return []
    if o["type_mask"][S.T["SPAWN"]] and o["ptr_mask"][S.T["SPAWN"]].any(): return [(S.T["SPAWN"], int(rng.choice(list(np.flatnonzero(o["ptr_mask"][S.T["SPAWN"]])))), 0)]
    tl = [t for t in np.flatnonzero(o["type_mask"]) if t != S.T["STOP"]]; A = []
    for _ in range(rng.randint(0, 2)):
        if not tl: break
        t = rng.choice(tl); pl = np.flatnonzero(o["ptr_mask"][t]); A.append((int(t), int(rng.choice(list(pl))) if len(pl) else 0, rng.randrange(len(S.FRACS))))
    return A

def bench(cls, n, secs):
    it = iter(range(10**6)); maps = ["Onion", "Pangaea", "Caucasus", "Iceland"]
    env = cls(n, lambda: {"map": maps[next(it) % 4], "bots": 8, "difficulty": "Medium"}, max_steps=1500); rng = random.Random(0); d = 0
    for _ in range(5): env.step([act(env.obs[i], rng) for i in range(n)])
    t0 = time.perf_counter(); W = []
    while time.perf_counter() - t0 < secs:
        a = [act(env.obs[i], rng) for i in range(n)]; t = time.perf_counter(); env.step(a); W.append(time.perf_counter() - t); d += n
    sz = len(pickle.dumps(next(o for o in env.obs if o is not None), protocol=5)); env.close(); return d / (time.perf_counter() - t0), 1000 * float(np.median(W)), sz

if __name__ == "__main__":
    for n in [int(x) for x in sys.argv[1].split(",")]:
        for name, cls in (("threads", VecEnv2), ("processus", VecEnv2Proc)):
            r, m, sz = bench(cls, n, 40); print(f"N={n} {name:9s} {r:6.1f} dec/s ; pas median {m:6.1f} ms ; observation pickle {sz/1024:.0f} Ko", flush=True)
