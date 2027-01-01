"""Banc de DEBIT d'une voie moteur (reference ou rapide), UN processus moteur, parties jouees par le professeur v5 deterministe (meme boucle que vecenv2).
Mesure : decisions/s de bout en bout (Python + demon), et repartition du temps cote demon par phase (OFSI_PHASE_TIMING=1 : ticks moteur, state2, costs, candidats, grid2, JSON).
Ne PAS lancer pendant un entrainement : les chiffres seraient faux (coeurs partages) et l'entrainement ralenti. Voir perf/bench_engine.sh.

  python perf/bench_engine.py --lane ref  --cases "Europe:20,World:100" --horizon 200 --games 2
  python perf/bench_engine.py --lane fast --cases "Europe:20,World:100" --horizon 200 --games 2 [--fast-env OFSI_NATIVE=1]
Une ligne JSON par (cas, partie) puis un resume par cas."""
import argparse, json, os, pathlib, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "perf"))
os.environ.setdefault("OFSI_OBS", "v3"); os.environ.setdefault("OFSI_FRACS", "fine")
from diff_engine import export_ref, new_session
from ofsi.rl2.teacher_v5 import TeacherV5


def one_game(sess, cfg, seed, horizon):
    te = TeacherV5(seed=1); sess.e.call("timing", reset=True)
    t0 = time.perf_counter(); obs = sess.start(cfg, seed); t_start = time.perf_counter() - t0; d = 0; t_py = 0.0; end = "timeout"
    tim0 = sess.e.call("timing", reset=True)                # la mise en place (reset, landmasses, spawn_candidates) est comptee a part
    t1 = time.perf_counter()
    for d in range(1, horizon + 1):
        if obs is None: end = "obs_none"; break
        tp = time.perf_counter(); st, costs, cands = sess.cur; acts = te.act(obs, st, costs, cands); t_py += time.perf_counter() - tp
        was_spawn = bool(sess.last["state"].get("spawnPhase")); r = sess.apply(acts)
        if not r["ok"]: end = "engine_error"; break
        if was_spawn: sess.spawn_wait()
        st = sess.last["state"]
        if sess.last.get("winner") is not None: end = "winner"; break
        if "self" in st and not st["self"]["alive"]: end = "dead"; break
        obs = sess.observe()
    wall = time.perf_counter() - t1; tim = sess.e.call("timing")
    tk = tim.get("phases", {}).get("step_state.ticks", {})                    # ticks moteur seuls (OFSI_PHASE_TIMING) : nombre et duree
    return {"engine_ticks": tk.get("units"), "engine_ticks_per_s": round(1000 * tk["units"] / tk["ms"], 2) if tk.get("ms") else None, "decisions": d, "end": end, "tick": sess.last.get("tick"), "wall_s": round(wall, 2), "start_s": round(t_start, 2), "start_daemon_ms": {k: round(v["ms"], 1) for k, v in tim0.get("phases", {}).items()}, "dec_per_s": round(d / wall, 2),
            "teacher_py_ms_per_dec": round(1000 * t_py / max(1, d), 2),
            "daemon_ms_per_dec": {k: round(v["ms"] / max(1, d), 2) for k, v in sorted(tim.get("phases", {}).items(), key=lambda kv: -kv[1]["ms"])}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", choices=["ref", "refflag", "fast"], help="ref = adaptateur d'origine gele (sans chronometrage par phase) ; refflag = adaptateur courant, OFSI_FAST=0 (branches de reference + chronometrage) ; fast = OFSI_FAST", required=True); ap.add_argument("--ref-rev", default="merge-base")
    ap.add_argument("--cases", default="Europe:20,Iceland:100:compact"); ap.add_argument("--horizon", type=int, default=200); ap.add_argument("--games", type=int, default=1)
    ap.add_argument("--seed", default="bench"); ap.add_argument("--fast", default="1"); ap.add_argument("--fast-env", action="append", default=[])
    ap.add_argument("--fast-dir", default="osi", help="dossier de l'adaptateur de la voie rapide dans vendor/openfront-engine (defaut osi)")
    ap.add_argument("--cpu-prof-dir", default=None, help="profil Node --cpu-prof du demon (une partie, a ouvrir dans Chrome DevTools / speedscope)")
    a = ap.parse_args()
    if a.lane == "ref": d, sha = export_ref(a.ref_rev); daemon = f"{d.name}/daemon.mts"; env = {"OFSI_FAST": None}
    elif a.lane == "refflag": daemon, sha = "osi/daemon.mts", "osi"; env = {"OFSI_FAST": "0"}
    else: daemon, sha = f"{a.fast_dir}/daemon.mts", a.fast_dir; env = {"OFSI_FAST": a.fast, "OFSI_TICKS": None}; env.update(dict(kv.split("=", 1) for kv in a.fast_env))   # OFSI_TICKS jamais herite du shell : seulement via --fast-env
    env["OFSI_PHASE_TIMING"] = "1"
    if a.cpu_prof_dir: pathlib.Path(a.cpu_prof_dir).mkdir(parents=True, exist_ok=True); env["NODE_OPTIONS"] = f"--cpu-prof --cpu-prof-dir={pathlib.Path(a.cpu_prof_dir).resolve()}"
    print(json.dumps({"lane": a.lane, "daemon": daemon, "rev": sha, "env": env, "horizon": a.horizon, "games": a.games}), flush=True)
    for case in a.cases.split(","):
        p = case.split(":"); cfg = {"map": p[0], "bots": int(p[1]) if len(p) > 1 else 20, "difficulty": "Medium", "overtime": True}
        if "compact" in p[2:]: cfg["compact"] = True
        rows = []
        sess = new_session(daemon, env, 20, a.horizon)
        try:
            if a.lane == "ref": sess.e.call = _tolerant(sess.e.call)
            for g in range(a.games):
                r = one_game(sess, cfg, f"{a.seed}{g}{p[0][:3]}", a.horizon); r.update(case=case, game=g, lane=a.lane); rows.append(r); print(json.dumps(r), flush=True)
        finally:
            if a.cpu_prof_dir:                             # laisser Node ecrire le profil a la sortie (process.exit) avant de tuer le processus
                try: sess.e.send("close"); sess.e.p.wait(timeout=120)
                except Exception: pass
            sess.close()
        print(json.dumps({"summary": case, "lane": a.lane, "dec_per_s_median": statistics.median(r["dec_per_s"] for r in rows), "decisions": sum(r["decisions"] for r in rows),
                          "wall_s": round(sum(r["wall_s"] for r in rows), 1)}), flush=True)


def _tolerant(call):
    """La reference gelee ne connait pas la commande "timing" : reponse vide au lieu d'une exception."""
    def f(cmd, **kw):
        if cmd == "timing": return {"ok": True, "phases": {}}
        return call(cmd, **kw)
    return f


if __name__ == "__main__":
    main()
