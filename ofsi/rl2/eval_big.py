"""Evaluateur REPRESENTATIF (MISSION §47) : parties sur les vraies cartes officielles avec N bots + nations par defaut (moteur officiel, regles completes), horizon fixe en decisions.
Metriques par partie : survie, part de territoire finale, RANG parmi TOUS les joueurs (par tuiles), nombre REEL de joueurs dans le moteur, victoire, duree. Enregistre la configuration EXACTE de chaque partie et verifie au rapport
que les nombres de bots/cartes reels correspondent a ce qui etait demande. Agents : teacher | teacher:<json-params> | random | <checkpoint.pt> (echantillonne, profil d'observation du checkpoint via OFSI_OBS).
Usage : OFSI_OBS=v3 python ofsi/rl2/eval_big.py --agent teacher --maps World,Europe --bots 20,50,100,200 --games 4 --horizon 600 --workers 4 --out benchmarks/big_teacher.json"""
import sys, os, json, time, pathlib, argparse, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import multiprocessing as mp


def play(job):
    import torch; torch.set_num_threads(1)
    from ofsi.rl2.env2 import Session
    from ofsi.rl2.league import make_agent
    from ofsi.rl2 import space as S
    spec, agent, horizon = job; t0 = time.time(); sess = Session(20, horizon + 50)
    try:
        def _mk(agent):
            planner = None
            if agent.startswith("teacher:"):
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v2 import TeacherV2
                ag = TeacherAgent(TeacherV2, 0, **json.loads(agent.split(":", 1)[1]))
            elif agent.startswith(("planner", "hier")):                  # RECHERCHE sur snapshots exacts (ofsi/rl2/planner.py) au-dessus du professeur v2 : "planner:<json>" | "hier:<json>" ; json = {"params": {...v2}, "pl": {H, every, margin, budget...}}
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v2 import TeacherV2
                from ofsi.rl2.planner import Planner, HierPlanner
                cj = json.loads(agent.split(":", 1)[1]) if ":" in agent else {}; prm = {"ally_mode": "threats", **cj.get("params", {})}
                ag = TeacherAgent(TeacherV2, spec["_id"], **prm); planner = (Planner if agent.startswith("planner") else HierPlanner)(prm, **cj.get("pl", {}))
            elif agent.startswith("teacher6"):                         # TeacherV6 = v5 + placement deterministe ; "teacher6" | "teacher6:<json>"
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v6 import TeacherV6
                ag = TeacherAgent(TeacherV6, spec["_id"], **(json.loads(agent.split(":", 1)[1]) if ":" in agent else {}))
            elif agent.startswith("teacher5"):                         # TeacherV5 : troupes dynamiques ; "teacher5" | "teacher5:<json>"
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v5 import TeacherV5
                ag = TeacherAgent(TeacherV5, spec["_id"], **(json.loads(agent.split(":", 1)[1]) if ":" in agent else {}))
            elif agent.startswith("teacher4"):                         # TeacherV4 (modules de mecaniques) : "teacher4" (tous) | "teacher4:<json>" (ex. {"mods":"sam,warship"})
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v4 import TeacherV4
                ag = TeacherAgent(TeacherV4, spec["_id"], **{"ally_mode": "threats", **(json.loads(agent.split(":", 1)[1]) if ":" in agent else {})})   # meme base que le professeur de reference (ally_mode threats)
            elif agent == "teacher_none":                               # ancien professeur des demonstrations (ally_mode none) : alias SANS accolades (le coordinateur refuse les arguments avec { })
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v2 import TeacherV2
                ag = TeacherAgent(TeacherV2, spec["_id"])
            elif agent == "teacher": ag = make_agent("teacher_threats", seed=spec["_id"])
            elif agent == "random": ag = make_agent("random", seed=spec["_id"])
            else: ag = make_agent(agent)
            return ag, planner
        if agent.startswith("switch:"):                              # STR-039/041 : echange d'agent a etat egal : "switch:<K>:<agentA>|<agentB>" = A jusqu'a la decision K (compteur d'appels), puis B ; memes graines, meme debut de partie
            _k, _ab = agent[7:].split(":", 1); _a, _b = _ab.split("|", 1)
            from ofsi.rl2.eval_resume import SwitchAgent
            ag = SwitchAgent(_mk(_a)[0], _mk(_b)[0], int(_k)); planner = None
        else: ag, planner = _mk(agent)
        cfg = {k: spec[k] for k in ("map", "bots", "difficulty") if k in spec}; cfg.update({k: spec[k] for k in ("overtime", "compact") if k in spec})
        import collections; from ofsi.rl2.action_ledger import Ledger; ledger = Ledger(); trace = collections.deque(maxlen=14); obs = sess.start(cfg, spec["_seed"]); steps = 0; end = "horizon"; spawn_info = None; win = False; best_share = 0.0; tiles_hist = []; start_pop = None
        while steps < horizon:
            if obs is None: end = "dead"; break
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands)
            if was and spawn_info is None:
                try:
                    _sp = cands["spawn"]; _o = S.OFF["spawn"][0]; _c = [(x[2], _i) for _i, x in enumerate(_sp)]
                    for _t in acts:
                        if _t[0] == S.T["SPAWN"]: _ch = _sp[int(_t[1]) - _o]; spawn_info = {"x": _ch[0], "y": _ch[1], "masse": _ch[2], "masse_max": max(c[0] for c in _c), "n_cand": len(_sp)}; break
                except Exception: spawn_info = {"erreur": "non journalise"}
            if planner is not None: acts = planner.choose(sess, obs, acts, steps)
            if "self" in st and not was:
                me_ = st["self"]; byid = {q["id"]: q for q in st["players"]}; inc = [a for a in st["incomingAttacks"] if not a["retreating"]]
                trace.append({"step": steps, "tiles": me_["tiles"], "troops": me_["troops"], "maxTroops": me_["maxTroops"], "gold": me_["gold"], "units": dict(me_["units"]),
                              "inc_troops": sum(a["troops"] for a in inc), "inc_n": len(inc), "inc_from": [{"id": a["from"], "troops": a["troops"], "type": str((byid.get(a["from"]) or {}).get("type")), "their_troops": (byid.get(a["from"]) or {}).get("troops")} for a in sorted(inc, key=lambda a: -a["troops"])[:3]],
                              "out_n": len(st["outgoingAttacks"]), "acts": [S.TYPES[a[0]] for a in acts], "nalive": st.get("nOthersAlive")})
            r = sess.apply(acts); steps += 1
            if "self" in st and not was and "self" in r["state"]: ledger.step(st, costs, cands, acts, r["state"])
            if was:
                sess.spawn_wait(); r = sess.last
                if "self" not in r["state"]: end = "spawn_failed"; break
                if start_pop is None:                                    # POPULATION REELLE de depart (apres l'apparition de tous les joueurs), types inclus
                    _pl = sess.e.result()["players"]; start_pop = {"total": len(_pl), "types": {}}
                    for _p in _pl: start_pop["types"][_p["type"]] = start_pop["types"].get(_p["type"], 0) + 1
            me = r["state"].get("self"); wid = r.get("winner")
            if me is not None and steps % 25 == 0: tiles_hist.append(me["tiles"])
            if wid is not None: win = bool(me and wid == me["id"]); end = "win" if win else "loss_winner_other"; break
            if me is not None and not me["alive"] and not r["state"].get("spawnPhase"): end = "dead"; break
            obs = sess.observe()
        res = sess.e.result(); pl = res["players"]; me_id = sess.cid; mine = next((p for p in pl if p.get("clientID") == me_id), None)
        tot_tiles = sum(p["tiles"] for p in pl) or 1; ranked = sorted(pl, key=lambda p: -p["tiles"]); rank = (ranked.index(mine) + 1) if mine else None
        types = {}
        for p in pl: types[p["type"]] = types.get(p["type"], 0) + 1
        return {"spec": spec, "spawn": spawn_info, "end": end, "win": win, "steps": steps, "tick": res["tick"], "joueurs_depart": (start_pop or {}).get("total"), "types_depart": (start_pop or {}).get("types"), "joueurs_vivants_fin": len(pl), "types": types, "vivants_fin": sum(p["alive"] for p in pl), "tuiles_finales": mine["tiles"] if mine else 0,
                "part_territoire": (mine["tiles"] / tot_tiles) if mine else 0.0, "rang": rank, "tuiles_max_observees": max(tiles_hist + [mine["tiles"] if mine else 0]), "survit": bool(mine and mine["alive"]), "tuiles_hist": tiles_hist, "tuiles_hist_pas": 25, "ledger": ledger.summary(), "planner": ({"cost": planner.cost, "plans": planner.n_plans, "switches": planner.n_switch, "chosen": planner.chosen, "levels": getattr(planner, "levels", None), "fallback": getattr(planner, "n_fallback", 0), "snap_invalid": planner.n_snap_invalid} if planner is not None else None), "proposees": dict(getattr(getattr(ag, "t", None), "proposed", {}) or {}), "selectionnees_v4": dict(getattr(getattr(ag, "t", None), "selected", {}) or {}), "ecartees": dict(getattr(getattr(ag, "t", None), "dropped", {}) or {}), "fin_trace": (list(trace) if end == "dead" else None), "types_emis": dict(getattr(getattr(ag, "t", None), "used", {}) or {}), "invalid_exec": sess.invalid_exec, "exec_n": sess.exec_n, "secondes": round(time.time() - t0, 1), "obs_profile": S.OBS_PROFILE}
    except Exception as e:
        import traceback; return {"spec": spec, "error": (str(e) + "\n" + traceback.format_exc())[:4000]}      # traceback COMPLETE (la troncature a 300 caracteres cachait la cause de l'erreur Windows)
    finally:
        sess.close()


def specs(maps, bots, diffs, games, seed0):
    out, k = [], 0
    for m in maps:
        for b in bots:
            for d in diffs:
                for g in range(games): k += 1; out.append({"map": m, "bots": b, "difficulty": d, "overtime": True, "_seed": f"bg{seed0 + k:08d}", "_id": k})
    return out


def summarize(R):
    import statistics as st
    groups = {}
    for r in R:
        if "error" in r: continue
        s = r["spec"]; groups.setdefault((s["map"], s["bots"], s["difficulty"]), []).append(r)
    rows = []
    for (m, b, d), g in sorted(groups.items()):
        n = len(g); rows.append({"carte": m, "bots_demandes": b, "difficulte": d, "parties": n, "joueurs_depart_moy": round(st.mean(r["joueurs_depart"] or 0 for r in g), 1), "vivants_fin_moy": round(st.mean(r["joueurs_vivants_fin"] for r in g), 1), "survie": round(sum(r["survit"] for r in g) / n, 3), "victoires": sum(r["win"] for r in g),
                                 "part_territoire_moy": round(st.mean(r["part_territoire"] for r in g), 4), "rang_median": st.median(r["rang"] for r in g if r["rang"]) if any(r["rang"] for r in g) else None, "decisions_moy": round(st.mean(r["steps"] for r in g)), "secondes_moy": round(st.mean(r["secondes"] for r in g))})
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--maps", default="World"); ap.add_argument("--bots", default="50"); ap.add_argument("--difficulties", default="Medium"); ap.add_argument("--games", type=int, default=4)
    ap.add_argument("--horizon", type=int, default=600); ap.add_argument("--seed0", type=int, default=20000000); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", required=True); ap.add_argument("--adopt-unmanifested-partial", action="store_true", help="STR-044 : adopter un .partial.jsonl sans manifeste (ancien format) ; a n'utiliser que si les parametres sont EXACTEMENT identiques"); a = ap.parse_args()
    S_ = specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], a.difficulties.split(","), a.games, a.seed0); part = pathlib.Path(a.out + ".partial.jsonl"); from ofsi.rl2.eval_resume import load_partial, make_manifest; R = load_partial(part, a.out + ".partial.meta.json", make_manifest(a, S_), adopt=a.adopt_unmanifested_partial)
    done = {r["spec"]["_id"] for r in R if "spec" in r}; todo = [s for s in S_ if s["_id"] not in done]; print(f"deja {len(done)} ; a jouer {len(todo)}", flush=True); t0 = time.time()
    with mp.Pool(a.workers) as pool:
        for r in pool.imap_unordered(play, [(s, a.agent, a.horizon) for s in todo], chunksize=1):
            R.append(r); part.open("a").write(json.dumps(r) + "\n"); print(f"[{len(R)}/{len(S_)}]", r["spec"]["map"], r["spec"]["bots"], r.get("end", r.get("error")), "depart", r.get("joueurs_depart"), "fin", r.get("joueurs_vivants_fin"), "rang", r.get("rang"), "part", round(r.get("part_territoire", 0), 4), flush=True)
    rows = summarize(R); rep = {"agent": a.agent, "horizon": a.horizon, "obs_profile": os.environ.get("OFSI_OBS", "v2"), "spawnfeat": os.environ.get("OFSI_SPAWNFEAT", "legacy"), "secondes": round(time.time() - t0), "resume": rows, "parties": R}
    _tmp = pathlib.Path(a.out + ".tmp"); _tmp.write_text(json.dumps(rep, indent=1), encoding="utf-8"); os.replace(_tmp, a.out); n_err = sum(1 for r in R if "error" in r)
    if n_err: print(f"ATTENTION : {n_err}/{len(R)} parties en ERREUR (premiere : {next(r['error'] for r in R if 'error' in r)[:160]!r})", flush=True)
    print(f"{'carte':13s}{'bots':>5s}{'diff':>8s}{'n':>4s}{'depart':>8s}{'fin':>6s}{'survie':>8s}{'victoires':>10s}{'part terr.':>11s}{'rang med.':>10s}")
    for r in rows: print(f"{r['carte']:13s}{r['bots_demandes']:5d}{r['difficulte']:>8s}{r['parties']:4d}{r['joueurs_depart_moy']:8.1f}{r['vivants_fin_moy']:6.1f}{r['survie']:8.2f}{r['victoires']:10d}{r['part_territoire_moy']:11.4f}{str(r['rang_median']):>10s}")
    if R and sum(1 for r in R if "error" in r) > 0.2 * len(R): sys.exit(3)      # une evaluation dont >20 % des parties echouent ne doit JAMAIS etre « reussie » (un coordinateur la marquerait succeeded)
