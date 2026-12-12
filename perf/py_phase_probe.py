"""Sonde PAR PHASE du temps d'une decision cote Python (boucle d'eval_big : une Session, un agent), hors calcul du moteur.
Instrumente SANS modifier le comportement (enveloppes de chronometrage) : IPC (json.dumps+ecriture, attente de la reponse = moteur + tuyau, json.loads, octets),
grille (conversion liste->numpy), candidats (hors IPC), build_obs, collate, inference (model.act), decodage des actions de l'agent, S.decode des intents.
Usage : python perf/py_phase_probe.py AGENT CARTE:BOTS[,CARTE:BOTS...] [DECISIONS] [--threads N] [--record obs.pkl]
AGENT = chemin de checkpoint (neuronal, echantillonne, seed 0) | teacher5"""
import sys, time, json, pathlib, argparse, collections, pickle
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np

P = collections.defaultdict(float); C = collections.Counter(); B = collections.Counter()


def timed(name, fn):
    def w(*a, **k):
        t = time.perf_counter()
        try: return fn(*a, **k)
        finally: P[name] += time.perf_counter() - t; C[name] += 1
    return w


def install():
    from ofsi import client
    from ofsi.rl2 import space as S, env2
    def call(self, cmd, **kw):
        t0 = time.perf_counter(); self._id += 1; line = json.dumps({"id": self._id, "cmd": cmd, **kw}) + "\n"; self.p.stdin.write(line); self.p.stdin.flush(); t1 = time.perf_counter()
        raw = self.p.stdout.readline(); t2 = time.perf_counter()
        while not raw.lstrip().startswith("{"): raw = self.p.stdout.readline()
        r = json.loads(raw); t3 = time.perf_counter()
        P["ipc_send"] += t1 - t0; P["ipc_wait[" + cmd + "]"] += t2 - t1; P["json_loads"] += t3 - t2; C["rt[" + cmd + "]"] += 1
        B["out"] += len(line); B["in"] += len(raw); B["in[" + cmd + "]"] += len(raw)
        if not r.get("ok", False) and r.get("error") and cmd != "step": raise RuntimeError(r["error"])
        return r
    client.OFEnvProc.call = call
    S.build_obs = timed("build_obs", S.build_obs); S.decode = timed("decode_intents", S.decode)
    env2.Session._grid = timed("grid_total", env2.Session._grid); env2.Session._cands = timed("cands_total", env2.Session._cands)


def run(agent_spec, maps, n_dec, record=None):
    import torch
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.league import make_agent, TeacherAgent
    out = []
    for mp in maps:
        name, bots = mp.split(":"); P.clear(); C.clear(); B.clear()
        if agent_spec == "teacher5":
            from ofsi.rl2.teacher_v5 import TeacherV5
            ag = TeacherAgent(TeacherV5, 0)
            ag.act = timed("agent_act", ag.act)
        else:
            ag = make_agent(agent_spec, seed=0)
            ag.collate = timed("collate", ag.collate)
            if not getattr(ag.m, "_probe", False): ag.m.act = timed("model_act", ag.m.act); ag.m._probe = True      # modele partage par le cache de NeuralAgent : une seule enveloppe
            ag.act = timed("agent_act", ag.act)
        sess = Session(20, n_dec + 50); obs = sess.start({"map": name, "bots": int(bots), "difficulty": "Medium", "overtime": True}, f"probe-{name}-{bots}")
        P.clear(); C.clear(); B.clear(); rec = []; d = 0; t_all = time.perf_counter()
        while d < n_dec and obs is not None:
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase"))
            if record is not None and len(rec) < 400: rec.append(obs)
            acts = ag.act(obs, st, costs, cands)
            r = sess.apply(acts); d += 1
            if was: sess.spawn_wait(); r = sess.last
            if r.get("winner") is not None or "self" not in r["state"]: break
            t = time.perf_counter(); obs = sess.observe(); P["observe_total"] += time.perf_counter() - t
        wall = time.perf_counter() - t_all; Q = collections.defaultdict(float, P)
        wait = sum(v for k, v in Q.items() if k.startswith("ipc_wait"))
        rows = {"carte": mp, "decisions": d, "wall_s": round(wall, 2), "dec_s": round(d / wall, 2), "ms_par_decision": {}, "allers_retours_par_decision": {k[3:-1]: round(v / d, 2) for k, v in C.items() if k.startswith("rt[")},
                "octets_par_decision": {"envoyes": round(B["out"] / d), "recus": round(B["in"] / d), **{k: round(v / d) for k, v in B.items() if k.startswith("in[")}}}
        ph = {"moteur+tuyau (attente reponse)": wait, "ipc_send (dumps+ecriture)": Q["ipc_send"], "json_loads": Q["json_loads"], "build_obs": Q["build_obs"], "decode_intents": Q["decode_intents"]}
        if "model_act" in Q: ph.update({"collate": Q["collate"], "model_act (inference)": Q["model_act"], "agent_post (decodage actions)": Q["agent_act"] - Q["model_act"] - Q["collate"]})
        else: ph["agent_act (professeur)"] = Q["agent_act"]
        rest = wall - sum(ph.values()); ph["autre Python (grille np, candidats, boucle)"] = rest
        for k, v in ph.items(): rows["ms_par_decision"][k] = [round(1000 * v / d, 2), round(100 * v / wall, 1)]
        rows["detail_attente_ms"] = {k[9:-1]: round(1000 * v / d, 2) for k, v in sorted(Q.items()) if k.startswith("ipc_wait")}
        rows["torch_threads"] = torch.get_num_threads()
        sess.close(); out.append(rows); print(json.dumps(rows, ensure_ascii=False), flush=True)
        if record is not None: pickle.dump(rec, open(f"{record}.{name}.pkl", "wb"))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("agent"); ap.add_argument("maps"); ap.add_argument("n", type=int, nargs="?", default=300); ap.add_argument("--threads", type=int, default=0); ap.add_argument("--record", default=None)
    a = ap.parse_args()
    if a.threads:
        import torch; torch.set_num_threads(a.threads)
    install(); run(a.agent, a.maps.split(","), a.n, a.record)
