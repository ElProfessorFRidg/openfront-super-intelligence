"""Evaluateur E1/E3 (STR-088 §A ; pre-enregistrement docs/PREREGISTRATION_E1E3.md) : eval_big INCHANGE + decodage d'apparition choisi par l'agent.

Agent : 'spawndec:<mode>:<base>' ou 'spawndec:forced:<fichier.json>:<base>' (ofsi/rl2/spawn_decode.py) ; <base> = toute specification d'eval_big
(ex. 'spawngreedy:runs/_snap/spawn_it3_last.pt', 'teacher5'). Chaque partie est jouee par eval_big.play (meme code, memes graines, meme graine de decodage) ;
seul le pointeur SPAWN est remplace par l'enveloppe SpawnDecodeAgent, posee par un remplacement LOCAL au processus travailleur de league.make_agent /
league.TeacherAgent (restaure apres la partie). eval_big.py, league.py, eval_resume.py ne sont PAS modifies (une evaluation H6 les utilise).
Provenance : l'agent COMPLET (mode inclus) est dans le manifeste de reprise (eval_resume.make_manifest : SHA du checkpoint ET du fichier de tuiles imposees),
avec le SHA-256 de spawn_decode.py et du present fichier ; chaque partie porte `integrite.agent` = agent complet et un bloc `spawn_decodage`
(mode, u, tuile choisie, tuile native de la base, probabilites/entropie pour une base neuronale) ; incoherence tuile journalisee/choisie -> partie en ERREUR.
Usage (le lancement complet est fait par perf/run_pipeline_e1e3.sh, PAS automatiquement) :
  PATH=$PWD/tools/node24/node_modules/.bin:$PATH OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share nice -n 15 python ofsi/rl2/eval_e1e3.py \\
     --agent spawndec:sample:spawngreedy:runs/_snap/spawn_it3_last.pt --maps NorthAmerica --bots 20,100 --games 75 --seed0 91000000 --horizon 2500 --workers 2 --out benchmarks/e1_....json"""
import sys, os, json, time, pathlib, argparse, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import multiprocessing as mp

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = "ofsi-e1e3-eval-1"


def module_ids():
    h = lambda p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
    return {"schema": SCHEMA, "spawn_decode_sha256": h("ofsi/rl2/spawn_decode.py"), "eval_e1e3_sha256": h("ofsi/rl2/eval_e1e3.py")}


def play_spawndec(job):
    """Une partie : eval_big.play sur l'agent de BASE, enveloppe SpawnDecodeAgent posee localement. Retourne le resultat d'eval_big + `spawn_decodage`."""
    spec, agent, horizon = job[:3]; opts = job[3] if len(job) > 3 else {}
    from ofsi.rl2 import eval_big as EB, league as L, spawn_decode as D
    mode, ffile, base = D.parse_spec(agent); forced = D.load_forced(ffile) if ffile else None
    holder = {}
    mk0, TA0 = L.make_agent, L.TeacherAgent
    def wrap(a):
        if "w" in holder: raise RuntimeError("deux agents crees pour une partie (inattendu)")
        w = D.SpawnDecodeAgent(a, mode, spec["_seed"], map_name=spec["map"], forced=forced); holder["w"] = w; return w
    def mk(spec_, **kw): return wrap(mk0(spec_, **kw))
    def TA(*a, **kw): return wrap(TA0(*a, **kw))
    L.make_agent, L.TeacherAgent = mk, TA
    try: r = EB.play((spec, base, horizon) + ((opts,) if opts else ()))
    finally: L.make_agent, L.TeacherAgent = mk0, TA0
    if "error" in r: return r
    w = holder.get("w"); log = w.log if w else None
    if log is None or "tuile_choisie" not in log: return {"spec": spec, "error": f"spawn_decodage absent ({log!r})"}
    ch = ((r.get("integrite") or {}).get("spawn_choisie") or {}).get("tile"); acc = ((r.get("integrite") or {}).get("spawn_acceptee") or {}).get("tile")
    if ch != log["tuile_choisie"]: return {"spec": spec, "error": f"incoherence : tuile journalisee par eval_big {ch} != tuile choisie par spawndec {log['tuile_choisie']}"}
    if mode == "forced" and log["tuile_choisie"] != log.get("tuile_imposee"): return {"spec": spec, "error": "tuile imposee non appliquee"}
    log["tuile_acceptee_identique"] = (acc == ch) if acc is not None else None
    r["integrite"]["agent"] = agent; r["integrite"]["agent_base"] = base; r["spawn_decodage"] = log
    return r


def main(argv=None):
    from ofsi.rl2 import eval_big as EB, spawn_decode as D
    from ofsi.rl2.eval_resume import load_partial, make_manifest
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--maps", required=True); ap.add_argument("--bots", required=True); ap.add_argument("--difficulties", default="Medium")
    ap.add_argument("--games", type=int, required=True); ap.add_argument("--horizon", type=int, default=2500); ap.add_argument("--seed0", type=int, required=True); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", required=True); ap.add_argument("--max-workers", type=int, default=4, help="garde-fou : refus au-dela (2 tant qu'une autre evaluation tourne)")
    a = ap.parse_args(argv); a.adopt_unmanifested_partial = False
    if a.workers > a.max_workers: raise SystemExit(f"--workers {a.workers} > --max-workers {a.max_workers}")
    D.parse_spec(a.agent)                                                           # refus immediat d'une specification invalide
    if not (91000000 <= a.seed0 < 92000000 or (os.environ.get("OFSI_E1E3_VALIDATION") == "1" and 99900000 <= a.seed0 < 99901000)):
        raise SystemExit("bloc de graines non autorise : E1/E3 = 91 000 001+ ; validation technique (OFSI_E1E3_VALIDATION=1) = 99 900 001-99 901 000 uniquement")
    S_ = EB.specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], a.difficulties.split(","), a.games, a.seed0)
    part = pathlib.Path(a.out + ".partial.jsonl"); man = {**make_manifest(a, S_), "spawn_decode": module_ids()}
    R = load_partial(part, a.out + ".partial.meta.json", man)
    done = {r["spec"]["_id"] for r in R if "spec" in r}; todo = [s for s in S_ if s["_id"] not in done]; print(f"deja {len(done)} ; a jouer {len(todo)}", flush=True); t0 = time.time()
    with mp.Pool(a.workers, maxtasksperchild=8) as pool:
        for r in pool.imap_unordered(play_spawndec, [(s, a.agent, a.horizon) for s in todo], chunksize=1):
            R.append(r); part.open("a").write(json.dumps(r) + "\n")
            print(f"[{len(R)}/{len(S_)}]", r["spec"]["_seed"], r["spec"]["map"], r["spec"]["bots"], r.get("end", (r.get("error") or "")[:160]), "rang", r.get("rang"), "tuile", (r.get("spawn_decodage") or {}).get("tuile_choisie"), flush=True)
    rep = {"agent": a.agent, "horizon": a.horizon, "obs_profile": os.environ.get("OFSI_OBS", "v2"), "spawnfeat": os.environ.get("OFSI_SPAWNFEAT", "legacy"), "fracs": os.environ.get("OFSI_FRACS", "v1"),
           "code": EB.code_identity(), "profil": EB.profile_identity(), "spawn_decode": module_ids(), "secondes": round(time.time() - t0), "resume": EB.summarize(R), "parties": R}
    _tmp = pathlib.Path(a.out + ".tmp"); _tmp.write_text(json.dumps(rep, indent=1), encoding="utf-8"); os.replace(_tmp, a.out)
    n_err = sum(1 for r in R if "error" in r)
    if n_err: print(f"ATTENTION : {n_err}/{len(R)} parties en ERREUR (premiere : {next(r['error'] for r in R if 'error' in r)[:200]!r})", flush=True)
    if R and n_err > 0.2 * len(R): sys.exit(3)


if __name__ == "__main__":
    main()
