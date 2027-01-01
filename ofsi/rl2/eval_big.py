"""Evaluateur REPRESENTATIF (MISSION §47) : parties sur les vraies cartes officielles avec N bots + nations par defaut (moteur officiel, regles completes), horizon fixe en decisions.
Metriques par partie : survie, part de territoire finale, RANG parmi TOUS les joueurs (par tuiles), nombre REEL de joueurs dans le moteur, victoire, duree. Enregistre la configuration EXACTE de chaque partie et verifie au rapport
que les nombres de bots/cartes reels correspondent a ce qui etait demande. Agents : teacher | teacher:<json-params> | random | <checkpoint.pt> (echantillonne, profil d'observation du checkpoint via OFSI_OBS).
Usage : OFSI_OBS=v3 python ofsi/rl2/eval_big.py --agent teacher --maps World,Europe --bots 20,50,100,200 --games 4 --horizon 600 --workers 4 --out benchmarks/big_teacher.json"""
import sys, os, json, time, pathlib, argparse, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import multiprocessing as mp
import functools, hashlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def classify_step(r, after_spawn=False):
    """Classification PURE de fin de partie (STR-041), extraite de `play` a comportement INCHANGE. `r` = resultat de step_state ({"state", "winner"}).
    after_spawn=True : verification juste apres spawn_wait (seul « spawn_failed » y est decide). Retourne (fin | None, victoire).
    Ordre : spawn_failed (apres apparition, agent absent) > vainqueur declare (win / loss_winner_other) > agent mort hors phase d'apparition (dead) > None (la partie continue ; « horizon » = censure si la boucle s'epuise ; « dead » aussi si l'observation est None)."""
    st = r["state"]
    if after_spawn: return ("spawn_failed", False) if "self" not in st else (None, False)
    me = st.get("self"); wid = r.get("winner")
    if wid is not None: win = bool(me and wid == me["id"]); return ("win" if win else "loss_winner_other"), win
    if me is not None and not me["alive"] and not st.get("spawnPhase"): return "dead", False
    return None, False


@functools.lru_cache(maxsize=None)
def code_identity():
    """Identite du CODE qui produit la mesure (journalisation, sans effet sur le jeu) : HEAD git du depot + modifications non commitees des fichiers suivis (ofsi/, adapter/), commit du moteur vendored, SHA-256 de l'adaptateur effectivement charge (vendor/openfront-engine/osi)."""
    out = {"git_head": None, "git_dirty": None, "engine_commit": None, "adapter_sha256": None}
    try:
        out["git_head"] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip() or None
        st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", "ofsi", "adapter"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        out["git_dirty"] = bool(st.stdout.strip()) if st.returncode == 0 else None
    except Exception: pass
    try:
        g = ROOT / "vendor/openfront-engine/.git"; h = (g / "HEAD").read_text().strip()
        if h.startswith("ref:"):
            ref = h[4:].strip(); p = g / ref
            h = p.read_text().strip() if p.exists() else next((l.split()[0] for l in (g / "packed-refs").read_text().splitlines() if l.endswith(" " + ref)), None)
        out["engine_commit"] = h
    except Exception: pass
    try:
        hh = hashlib.sha256(); osi = ROOT / "vendor/openfront-engine/osi"
        for f in sorted(osi.glob("*.mts")): hh.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
        out["adapter_sha256"] = hh.hexdigest() if osi.is_dir() else None
    except Exception: pass
    return out


def profile_identity(spec=None):
    """Profil d'observation/actions effectif dans CE processus (space.py) + toutes les variables OFSI_* (drapeaux moteur/perf futurs inclus) + mode compact de la partie."""
    from ofsi.rl2 import space as S
    return {"obs": S.OBS_PROFILE, "fracs": S.FRAC_PROFILE, "spawnfeat": S.SPAWNFEAT, "n_players": S.N_PLAYERS, "agg": bool(S.AGG), "compact": bool((spec or {}).get("compact")),
            "env_ofsi": {k: ("<REDACTED>" if any(w in k for w in ("TOKEN", "KEY", "SECRET", "PIN", "PASS")) else v) for k, v in sorted(os.environ.items()) if k.startswith("OFSI_")}, "perf": __import__("ofsi.rl2.eval_resume", fromlist=["x"]).perf_provenance()["flags"]}


def _trace_record(S, steps, obs, st, cands, acts, inv_before, inv_after):
    """Une ligne de trace de decision (STR-002/051) : lecture seule (aucun appel a un generateur aleatoire ; S.decode est pur)."""
    tm = obs.get("type_mask") if isinstance(obs, dict) else None; pm = obs.get("ptr_mask") if isinstance(obs, dict) else None
    ids = [int(i) for i in range(len(tm)) if tm[i]] if tm is not None else None
    out = []
    for j, a in enumerate(acts):
        t, ptr, par = a; name = S.TYPES[t]; dom = None
        if ptr is not None and t not in S.NO_PTR:
            dom = next((n for n, (o, sz) in S.OFF.items() if o <= int(ptr) < o + sz), None)
        frac = float(par) if isinstance(par, float) else (float(S.FRACS[par]) if (par is not None and S.USES_PARAM[t] and name != "EMOJI" and 0 <= int(par) < len(S.FRACS)) else None)
        e = {"type": name, "ptr": (int(ptr) if ptr is not None else None), "domaine": dom, "indice": (int(ptr) - S.OFF[dom][0] if dom else None), "param": (None if par is None else (float(par) if isinstance(par, float) else int(par))), "fraction": frac,
             "ptr_disponibles": (int(pm[t].sum()) if pm is not None else None), "type_disponible": (bool(tm[t]) if tm is not None else None)}
        if j >= S.M_SUB: e["statut"] = "tronque"          # Session.apply n'execute que les M_SUB premiers
        else:
            try: it = S.decode(t, ptr, par, st, cands, st["units"]); e["statut"] = "aucun_intent" if it is None else "execute"; e["intent"] = it
            except Exception as ex: e["statut"] = "invalide"; e["erreur"] = type(ex).__name__
        out.append(e)
    return {"decision": steps, "spawnPhase": bool(st.get("spawnPhase")), "tick": st.get("tick"), "types_disponibles_n": (len(ids) if ids is not None else None), "types_disponibles": ids,
            "actions": out, "invalid_exec_delta": inv_after - inv_before}


def integrity_block(spec, agent, horizon, cfg, sess, tile_chosen, tile_accepted, exposed, end, tick, steps):
    """Bloc ADDITIF « integrite » par partie : graine moteur, configuration complete transmise au moteur, identite du code et du profil, tuile d'apparition CHOISIE (avant apply)
    et ACCEPTEE (spawnTile du moteur apres l'apparition ; None + « non_expose » si l'adaptateur ne la fournit pas), tick et decision de fin."""
    W = getattr(sess, "W", None); xy = lambda t: ({"tile": t, "x": t % W, "y": t // W} if (t is not None and W) else ({"tile": t} if t is not None else None))
    return {"schema": 1, "graine_moteur": spec.get("_seed"), "spec_id": spec.get("_id"), "agent": agent, "horizon": horizon,
            "cfg_moteur": {**cfg, "agents": 1, "nations": cfg.get("nations", "default")}, "session": {"decide_every": getattr(sess, "de", None), "max_steps": getattr(sess, "max_steps", None)},
            "code": code_identity(), "profil": profile_identity(spec), "spawn_choisie": xy(tile_chosen), "spawn_acceptee": xy(tile_accepted) if exposed else None,
            "spawn_acceptee_source": "moteur:player.spawnTile()" if exposed else "non_expose", "spawn_identique": (tile_chosen == tile_accepted) if (exposed and tile_chosen is not None) else None,
            "fin": end, "tick_fin": tick, "decisions": steps}


def play(job):
    import torch; torch.set_num_threads(1)
    from ofsi.rl2.env2 import Session
    from ofsi.rl2 import env2 as _E2
    from ofsi.rl2.obs_v4 import naval_summary as _naval_summary
    from ofsi.rl2.league import make_agent
    from ofsi.rl2 import space as S
    from ofsi.rl2 import devsel
    spec, agent, horizon = job[:3]; opts = job[3] if len(job) > 3 else {}; n_trace = int(opts.get("trace_decisions") or 0); dtrace = []      # 4e element optionnel (additif) : {"trace_decisions": N}
    t0 = time.time(); sess = Session(20, horizon + 50)
    _nat = None
    if os.environ.get("OFSI_NATIVE") == "1":                        # STR-063/083 : natif REELLEMENT charge (le hash du fichier ne le prouve pas) ; cle absente sur la voie par defaut
        from ofsi.rl2.eval_resume import native_handshake; _nat = native_handshake(sess.e)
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
            elif agent.startswith("reserve5:"):                        # TeacherV5 a reserve de defense modifiee : "reserve5:<def_mult>:<floor_frac>" (SANS accolades : le coordinateur les refuse) ; "reserve5:1.3:0.15" = teacher5
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_v5 import TeacherV5
                _dm, _ff = map(float, agent.split(":")[1:]); ag = TeacherAgent(TeacherV5, spec["_id"], def_mult=_dm, floor_frac=_ff)
            elif agent.startswith("profres:"):                         # professeur d'it7 (preset sam_pression_complet de collect_v2) a reserve reglable : "profres:<def_mult>:<floor_frac>" ; "profres:1.3:0.15" = professeur actuel
                from ofsi.rl2.league import TeacherAgent
                from ofsi.rl2.teacher_e2 import TeacherV5E2
                _dm, _ff = map(float, agent.split(":")[1:]); ag = TeacherAgent(TeacherV5E2, spec["_id"], e2_mode="sam_pression", trig_share=0.25, pression_seuil=0.6, pression_bateau=True, pression_rupture=True, def_mult=_dm, floor_frac=_ff)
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
            elif agent.startswith(("open5:", "openres5:", "guard5:")):             # hybrides eleve + v5 (docs/PREREGISTRATION_S1.md) ; memes graines que "teacher5" et "spawngreedy:"
                from ofsi.rl2.hybrid_agent import make_hybrid; ag = make_hybrid(agent, spec["_id"], decode_seed(spec))
            elif agent == "random": ag = make_agent("random", seed=spec["_id"])
            else: ag = make_agent(agent, seed=decode_seed(spec), device=devsel.agent_device())      # device : OFSI_DEVICE pose par le worker (None hors worker = defaut historique) ; graine de decodage PAR PARTIE (communes aux bras compares : aleatoire commun) ; OFSI_DECODE_SEED=0 = ancien comportement (seed 0 a chaque partie : memes tirages a decision egale dans les 108 parties, diagnostic STR-074) 
            return ag, planner
        if agent.startswith("switch:"):                              # STR-039/041 : echange d'agent a etat egal : "switch:<K>:<agentA>|<agentB>" = A jusqu'a la decision K (compteur d'appels), puis B ; memes graines, meme debut de partie
            _k, _ab = agent[7:].split(":", 1); _a, _b = _ab.split("|", 1)
            from ofsi.rl2.eval_resume import SwitchAgent
            ag = SwitchAgent(_mk(_a)[0], _mk(_b)[0], int(_k)); planner = None
        else: ag, planner = _mk(agent)
        cfg = {k: spec[k] for k in ("map", "bots", "difficulty") if k in spec}; cfg.update({k: spec[k] for k in ("overtime", "compact", "nations") if k in spec})
        import collections; from ofsi.rl2.action_ledger import Ledger; ledger = Ledger(); trace = collections.deque(maxlen=14); obs = sess.start(cfg, spec["_seed"]); steps = 0; end = "horizon"; spawn_info = None; win = False; best_share = 0.0; tiles_hist = []; start_pop = None
        spawn_tile_chosen = spawn_tile_accepted = None; spawn_tile_exposed = False
        while steps < horizon:
            if obs is None: end = "dead"; break
            st, costs, cands = sess.cur; was = bool(st.get("spawnPhase")); acts = ag.act(obs, st, costs, cands)
            if was and spawn_info is None:
                try:
                    _sp = cands["spawn"]; _o = S.OFF["spawn"][0]; _c = [(x[2], _i) for _i, x in enumerate(_sp)]
                    for _t in acts:
                        if _t[0] == S.T["SPAWN"]: _ch = _sp[int(_t[1]) - _o]; spawn_info = {"x": _ch[0], "y": _ch[1], "masse": _ch[2], "masse_max": max(c[0] for c in _c), "n_cand": len(_sp)}; spawn_tile_chosen = _ch[3] if len(_ch) > 3 else None; break
                except Exception: spawn_info = {"erreur": "non journalise"}
            if planner is not None: acts = planner.choose(sess, obs, acts, steps)
            _inv0 = sess.invalid_exec
            if "self" in st and not was:
                me_ = st["self"]; byid = {q["id"]: q for q in st["players"]}; inc = [a for a in st["incomingAttacks"] if not a["retreating"]]
                trace.append({"step": steps, "tiles": me_["tiles"], "troops": me_["troops"], "maxTroops": me_["maxTroops"], "gold": me_["gold"], "units": dict(me_["units"]),
                              "inc_troops": sum(a["troops"] for a in inc), "inc_n": len(inc), "inc_from": [{"id": a["from"], "troops": a["troops"], "type": str((byid.get(a["from"]) or {}).get("type")), "their_troops": (byid.get(a["from"]) or {}).get("troops")} for a in sorted(inc, key=lambda a: -a["troops"])[:3]],
                              "out_n": len(st["outgoingAttacks"]), "acts": [S.TYPES[a[0]] for a in acts], "nalive": st.get("nOthersAlive")})
            r = sess.apply(acts); steps += 1
            if steps <= n_trace: dtrace.append(_trace_record(S, steps - 1, obs, st, cands, acts, _inv0, sess.invalid_exec))      # STR-002/051 : trace optionnelle, lecture seule
            if steps <= n_trace and _E2.NAVAL_TRACK and not was:                                                                  # ADDITIF (OFSI_NAVAL_TRACK=1) : departs / issues de transports vus a ce pas
                _ls = sess.naval_log.get("last_step") or {}; dtrace[-1]["transports"] = {"departs": _ls.get("started", []), "issues": _ls.get("done", [])}
            if "self" in st and not was and "self" in r["state"]: ledger.step(st, costs, cands, acts, r["state"])
            if was:
                sess.spawn_wait(); r = sess.last
                if classify_step(r, after_spawn=True)[0] == "spawn_failed": end = "spawn_failed"; break
                if start_pop is None:                                    # POPULATION REELLE de depart (apres l'apparition de tous les joueurs), types inclus
                    _pl = sess.e.result()["players"]; start_pop = {"total": len(_pl), "types": {}}
                    for _p in _pl: start_pop["types"][_p["type"]] = start_pop["types"].get(_p["type"], 0) + 1
                    _mine0 = next((p for p in _pl if p.get("clientID") == sess.cid), None)
                    if _mine0 is not None and "spawnTile" in _mine0: spawn_tile_accepted = _mine0["spawnTile"]; spawn_tile_exposed = True      # STR-049 : tuile ACCEPTEE par le moteur (adaptateur recent)
            me = r["state"].get("self")
            if me is not None and steps % 25 == 0: tiles_hist.append(me["tiles"])
            _end, _win = classify_step(r)
            if _end is not None: end, win = _end, _win; break
            obs = sess.observe()
        res = sess.e.result(); pl = res["players"]; me_id = sess.cid; mine = next((p for p in pl if p.get("clientID") == me_id), None)
        tot_tiles = sum(p["tiles"] for p in pl) or 1; ranked = sorted(pl, key=lambda p: -p["tiles"]); rank = (ranked.index(mine) + 1) if mine else None
        types = {}
        for p in pl: types[p["type"]] = types.get(p["type"], 0) + 1
        return {"spec": spec, "spawn": spawn_info, "end": end, "win": win, "steps": steps, "tick": res["tick"], "joueurs_depart": (start_pop or {}).get("total"), "types_depart": (start_pop or {}).get("types"), "joueurs_vivants_fin": len(pl), "types": types, "vivants_fin": sum(p["alive"] for p in pl), "tuiles_finales": mine["tiles"] if mine else 0,
                "part_territoire": (mine["tiles"] / tot_tiles) if mine else 0.0, "rang": rank, "tuiles_max_observees": max(tiles_hist + [mine["tiles"] if mine else 0]), "survit": bool(mine and mine["alive"]), "tuiles_hist": tiles_hist, "tuiles_hist_pas": 25, "ledger": ledger.summary(), "planner": ({"cost": planner.cost, "plans": planner.n_plans, "switches": planner.n_switch, "chosen": planner.chosen, "levels": getattr(planner, "levels", None), "fallback": getattr(planner, "n_fallback", 0), "snap_invalid": planner.n_snap_invalid} if planner is not None else None), "proposees": dict(getattr(getattr(ag, "t", None), "proposed", {}) or {}), "selectionnees_v4": dict(getattr(getattr(ag, "t", None), "selected", {}) or {}), "ecartees": dict(getattr(getattr(ag, "t", None), "dropped", {}) or {}), "fin_trace": (list(trace) if end == "dead" else None), "types_emis": dict(getattr(getattr(ag, "t", None), "used", {}) or {}), "invalid_exec": sess.invalid_exec, "mask_viol_param": getattr(sess, "mask_viol_param", 0), **({"native": _nat} if _nat is not None else {}), "exec_n": sess.exec_n, "secondes": round(time.time() - t0, 1), "obs_profile": S.OBS_PROFILE,
                "calcul": devsel.describe(ag),      # ADDITIF : peripherique, dtype (fp32 | bf16) et generateur effectivement utilises par l'agent de CETTE partie
                "integrite": integrity_block(spec, agent, horizon, cfg, sess, spawn_tile_chosen, spawn_tile_accepted, spawn_tile_exposed, end, res["tick"], steps), **({"_trace_decisions": dtrace} if n_trace else {}),
                **({"naval_transports": _naval_summary(sess.naval_log)} if _E2.NAVAL_TRACK else {}),
                **({"agent_diag": json.loads(json.dumps(ag.diag))} if isinstance(getattr(ag, "diag", None), dict) else {})}      # ADDITIF (agent_diag : compteurs des references publiques ofsi/ext, ex. actions nulles ; absent pour les autres agents) ; ADDITIF : suivi des transports (OFSI_NAVAL_TRACK=1 ; ofsi/rl2/obs_v4.py naval_summary)
    except Exception as e:
        import traceback; return {"spec": spec, "error": (str(e) + "\n" + traceback.format_exc())[:4000]}      # traceback COMPLETE (la troncature a 300 caracteres cachait la cause de l'erreur Windows)
    finally:
        sess.close()



def decode_seed(spec):
    """Graine de decodage d'une partie. Mode OFSI_DECODE_SEED : "hash" (DEFAUT, STR-079) = empreinte versionnee de la graine MOTEUR de la partie (`_seed`, unique par bloc de graines, identique entre les bras compares =
    aleatoire commun, independante du candidat) ; "game" = identifiant de partie `_id` (PREMIERE correction : remis a zero a chaque bloc -> memes flux entre blocs 75M/76M/77M) ; "0" = ancien comportement (graine 0)."""
    m = os.environ.get("OFSI_DECODE_SEED", "hash")
    if m == "0": return 0
    if m == "game": return spec["_id"]
    return int(hashlib.sha256(("ofsi-decode-v1|" + str(spec["_seed"])).encode()).hexdigest()[:8], 16)

def specs(maps, bots, diffs, games, seed0, nations=None):
    """nations : None/"default" = nations de la carte (cle ABSENTE de la spec : specs des plans anterieurs inchangees) ; "disabled" ou un entier = cle `nations` ajoutee."""
    out, k = [], 0
    for m in maps:
        for b in bots:
            for d in diffs:
                for g in range(games):
                    k += 1; sp = {"map": m, "bots": b, "difficulty": d, "overtime": True, "_seed": f"bg{seed0 + k:08d}", "_id": k}
                    if nations not in (None, "default"): sp["nations"] = nations
                    out.append(sp)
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
    ap = argparse.ArgumentParser(); ap.add_argument("--agent", required=True); ap.add_argument("--maps", default="World"); ap.add_argument("--bots", default="50"); ap.add_argument("--difficulties", default="Medium"); ap.add_argument("--games", type=int, default=4); ap.add_argument("--nations", default="default", help="nations de la carte : default (cle absente de la spec), disabled, ou un entier")
    ap.add_argument("--horizon", type=int, default=6000); ap.add_argument("--seed0", type=int, default=20000000); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--out", required=True); ap.add_argument("--adopt-unmanifested-partial", action="store_true", help="STR-044 : adopter un .partial.jsonl sans manifeste (ancien format) ; a n'utiliser que si les parametres sont EXACTEMENT identiques")
    ap.add_argument("--trace-decisions", type=int, default=0, help="STR-002/051 : journaliser les N premieres decisions de chaque partie dans <out>.decisions.jsonl (types decodes, cibles, fractions, masques, execute/invalide) ; 0 = desactive (defaut) ; sans effet sur les resultats ni sur les generateurs aleatoires")
    ap.add_argument("--final-confirmation", action="store_true", help="autorise les cartes/graines de CONFIRMATION FINALE (ofsi/rl2/reserved.py) ; a n'utiliser que pour la confirmation decidee et pre-enregistree"); a = ap.parse_args()
    S_ = specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], a.difficulties.split(","), a.games, a.seed0, nations=(a.nations if a.nations in ("default", "disabled") else int(a.nations)))
    from ofsi.rl2 import devsel as _devsel; _devsel.enforce_subprocess()      # worker (OFSI_DEVICE) : GPU visible en mode cpu (ou absent en mode gpu) -> arret immediat, code 13, aucune partie jouee ; hors worker : rien
    from ofsi.rl2.reserved import check_eval as _reserve_check; _reserve_check(a.maps.split(","), a.seed0, len(S_), allow_final=a.final_confirmation)      # cartes/graines de confirmation finale refusees (code 10) sauf --final-confirmation
    part = pathlib.Path(a.out + ".partial.jsonl"); from ofsi.rl2.eval_resume import load_partial, make_manifest; R = load_partial(part, a.out + ".partial.meta.json", make_manifest(a, S_), adopt=a.adopt_unmanifested_partial)
    done = {r["spec"]["_id"] for r in R if "spec" in r}; todo = [s for s in S_ if s["_id"] not in done]; print(f"deja {len(done)} ; a jouer {len(todo)}", flush=True); t0 = time.time()
    with mp.Pool(a.workers) as pool:
        _opt = ({"trace_decisions": a.trace_decisions},) if a.trace_decisions > 0 else ()
        for r in pool.imap_unordered(play, [(s, a.agent, a.horizon) + _opt for s in todo], chunksize=1):
            _tr = r.pop("_trace_decisions", None)
            if _tr is not None:                                    # fichier ANNEXE (format additif) ; le JSON de resultats n'en contient pas
                with open(a.out + ".decisions.jsonl", "a") as _f:
                    for _d in _tr: _f.write(json.dumps({"spec_id": r["spec"]["_id"], "graine_moteur": r["spec"]["_seed"], **_d}) + "\n")
            R.append(r); part.open("a").write(json.dumps(r) + "\n"); print(f"[{len(R)}/{len(S_)}]", r["spec"]["map"], r["spec"]["bots"], r.get("end", r.get("error")), "depart", r.get("joueurs_depart"), "fin", r.get("joueurs_vivants_fin"), "rang", r.get("rang"), "part", round(r.get("part_territoire", 0), 4), flush=True)
    rows = summarize(R); rep = {"agent": a.agent, "horizon": a.horizon, "obs_profile": os.environ.get("OFSI_OBS", "v2"), "spawnfeat": os.environ.get("OFSI_SPAWNFEAT", "legacy"), "fracs": os.environ.get("OFSI_FRACS", "v1"), "code": code_identity(), "profil": profile_identity(), "secondes": round(time.time() - t0), "resume": rows, "parties": R}
    _tmp = pathlib.Path(a.out + ".tmp"); _tmp.write_text(json.dumps(rep, indent=1), encoding="utf-8"); os.replace(_tmp, a.out); n_err = sum(1 for r in R if "error" in r)
    if n_err: print(f"ATTENTION : {n_err}/{len(R)} parties en ERREUR (premiere : {next(r['error'] for r in R if 'error' in r)[:160]!r})", flush=True)
    print(f"{'carte':13s}{'bots':>5s}{'diff':>8s}{'n':>4s}{'depart':>8s}{'fin':>6s}{'survie':>8s}{'victoires':>10s}{'part terr.':>11s}{'rang med.':>10s}")
    for r in rows: print(f"{r['carte']:13s}{r['bots_demandes']:5d}{r['difficulte']:>8s}{r['parties']:4d}{r['joueurs_depart_moy']:8.1f}{r['vivants_fin_moy']:6.1f}{r['survie']:8.2f}{r['victoires']:10d}{r['part_territoire_moy']:11.4f}{str(r['rang_median']):>10s}")
    if R and sum(1 for r in R if "error" in r) > 0.2 * len(R): sys.exit(3)      # une evaluation dont >20 % des parties echouent ne doit JAMAIS etre « reussie » (un coordinateur la marquerait succeeded)
