"""Debit de bout en bout (decisions/s) a 1, 2, 4 PROCESSUS independants (boucle d'eval_big : une Session + un agent par processus, torch 1 thread), meme carte pour tous.
Chaque processus joue des parties successives a graines fixes ; on compte les decisions effectuees dans une fenetre de SECS secondes apres un echauffement de WARM decisions.
Usage : python perf/py_scaling_probe.py AGENT CARTE:BOTS 1,2,4 [SECS] [WARM]     AGENT = checkpoint (neuronal echantillonne) | teacher5
Les drapeaux OFSI_FASTINF / OFSI_PACKENC sont herites de l'environnement."""
import sys, time, json, pathlib, multiprocessing as mp
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


def worker(i, agent, mpb, secs, warm, q, go):
    import torch; torch.set_num_threads(1)
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.league import make_agent, TeacherAgent
    name, bots = mpb.split(":")
    if agent == "teacher5":
        from ofsi.rl2.teacher_v5 import TeacherV5
        ag = TeacherAgent(TeacherV5, i)
    else: ag = make_agent(agent, seed=i)
    g = 0; d = 0; t0 = None; sess = Session(20, 100000); obs = None
    def new_game():
        nonlocal g
        g += 1; return sess.start({"map": name, "bots": int(bots), "difficulty": "Medium", "overtime": True}, f"scal{i}-{g}")
    obs = new_game(); n_warm = 0
    while True:
        if obs is None: obs = new_game(); continue
        st, costs, cands = sess.cur; was = bool(st.get("spawnPhase"))
        r = sess.apply(ag.act(obs, st, costs, cands))
        if was: sess.spawn_wait(); r = sess.last
        if t0 is None:
            n_warm += 1
            if n_warm >= warm: q.put(("ready", i)); go.wait(); t0 = time.perf_counter()
        else:
            d += 1
            if time.perf_counter() - t0 >= secs: break
        obs = None if (r.get("winner") is not None or "self" not in r["state"]) else sess.observe()
    q.put(("done", i, d, time.perf_counter() - t0)); sess.close()


def probe(agent, mpb, n, secs, warm):
    ctx = mp.get_context("spawn"); q = ctx.Queue(); go = ctx.Event()
    ps = [ctx.Process(target=worker, args=(i, agent, mpb, secs, warm, q, go)) for i in range(n)]
    for p in ps: p.start()
    for _ in range(n): q.get()
    go.set(); R = [q.get() for _ in range(n)]
    for p in ps: p.join()
    dec = sum(r[2] for r in R); el = max(r[3] for r in R)
    return {"agent": "teacher5" if agent == "teacher5" else pathlib.Path(agent).name, "carte": mpb, "processus": n, "dec_s": round(dec / el, 2), "decisions": dec, "secondes": round(el, 1)}


if __name__ == "__main__":
    import os
    agent, mpb, ns = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")]; secs = float(sys.argv[4]) if len(sys.argv) > 4 else 60; warm = int(sys.argv[5]) if len(sys.argv) > 5 else 20
    for n in ns:
        r = probe(agent, mpb, n, secs, warm); r.update({"FASTINF": os.environ.get("OFSI_FASTINF", "0"), "PACKENC": os.environ.get("OFSI_PACKENC", "0")}); print(json.dumps(r), flush=True)
