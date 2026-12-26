"""Environnement vectorise v2 A PROCESSUS : un processus Python par moteur (au lieu de threads dans un seul processus).
Mesure (perf/scaling_probe.py + sonde de processus independants, 2026-11) : a 4 moteurs, 274 dec/s a 97 % de CPU avec des processus independants contre ~125 dec/s avec les threads de VecEnv2
(le Python utile — JSON, observations — ne pese que ~3 % ; la perte vient des passages de relais du GIL entre threads a chaque aller-retour avec les moteurs).
Interface identique a VecEnv2 pour un agent NEURONAL : .obs, .step(actions) -> (rewards, dones, infos), .sess[i].invalid_exec / .exec_n, .close().
NON supporte : acces aux etats bruts (`env.sess[i].cur`/`.last`) -> les professeurs scriptes doivent rester sur VecEnv2. Aucune difference numerique : meme code VecEnv2(1) dans chaque travailleur."""
import types
import multiprocessing as mp


def worker_ns(seed_ns, i):
    """Espace de noms de graines du travailleur i (STR-042) : distinct par travailleur."""
    return f"{seed_ns}p{i}-"


def _worker(conn, kw):
    from ofsi.rl2.vecenv2 import VecEnv2
    def cfg_fn():
        conn.send(("need_cfg",)); return conn.recv()                      # le curriculum vit dans le processus principal
    env = VecEnv2(1, cfg_fn, **kw); s = env.sess[0]
    conn.send(("ready", env.obs[0], (s.invalid_exec, s.exec_n)))
    while True:
        msg = conn.recv()
        if msg[0] == "close": env.close(); conn.send(("closed",)); return
        rew, done, info = env.step([msg[1]]); s = env.sess[0]
        conn.send(("res", rew[0], done[0], info[0], env.obs[0], (s.invalid_exec, s.exec_n)))


class VecEnv2Proc:
    def __init__(self, n, cfg_fn, max_steps=1500, decide_every=20, seed_ns="w", shape_gamma=None):
        self.n, self.cfg_fn = n, cfg_fn; ctx = mp.get_context("spawn"); self.conns, self.procs = [], []
        for i in range(n):
            a, b = ctx.Pipe(); p = ctx.Process(target=_worker, args=(b, {"max_steps": max_steps, "decide_every": decide_every, "seed_ns": worker_ns(seed_ns, i), "shape_gamma": shape_gamma}), daemon=True); p.start(); self.conns.append(a); self.procs.append(p)
        self.sess = [types.SimpleNamespace(invalid_exec=0, exec_n=0) for _ in range(n)]; self.obs = [None] * n
        for i in range(n): self.obs[i] = self._recv(i, "ready")[1]

    def _recv(self, i, want):
        while True:                                                       # sert les demandes de configuration du travailleur i
            m = self.conns[i].recv()
            if m[0] == "need_cfg": self.conns[i].send(self.cfg_fn()); continue
            assert m[0] == want, m[0]; s = self.sess[i]; s.invalid_exec, s.exec_n = m[-1]; return m

    def step(self, actions_list):
        for i, c in enumerate(self.conns): c.send(("step", actions_list[i]))     # tous les travailleurs calculent en PARALLELE
        res = [self._recv(i, "res") for i in range(self.n)]; self.obs = [r[4] for r in res]
        return [r[1] for r in res], [r[2] for r in res], [r[3] for r in res]

    def close(self):
        for c in self.conns:
            try: c.send(("close",))
            except Exception: pass
        for p in self.procs: p.join(timeout=5)
