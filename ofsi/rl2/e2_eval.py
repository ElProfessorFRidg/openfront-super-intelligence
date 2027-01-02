"""E2 / STR-088 — evaluation INSTRUMENTEE (evenements nucleaires + course au meneur) au-dessus de eval_big.play, SANS modifier eval_big ni le comportement des agents.

Deux modes :
  --replay  : rejeu RETROSPECTIF de parties deja jouees (JSON de reference, ex. benchmarks/sel78_v5_n270.json) avec l'instrumentation ; verifie que la partie est IDENTIQUE
              au JSON (fin, victoire, survie, tick, decisions, tuiles_hist, tuiles finales, rang, part) : preuve que l'instrumentation est sans effet. Diagnostic seulement (§C).
  (defaut)  : evaluation PROSPECTIVE d'un bras E2 (graines/cartes/bots comme eval_big.specs ; reprise sure eval_resume) : docs/PREREGISTRATION_E2.md. NE PAS lancer hors pipeline.

Agents : "teacher5" (v5 inchange) | "e2:<json>" = TeacherV5E2(**json) (ofsi/rl2/teacher_e2.py ; json vide = v5 exact, teste).
Instrumentation : OFSI_DAEMON doit pointer vers daemon_e2.mts (perf/e2_overlay.sh) ; OFSI_NUKE_EVENTS_DIR est fixe a <out>.events/ ; chaque partie ajoute `e2` (resume) et
le journal brut est conserve dans <out>.events/<graine>.jsonl. Contraintes d'execution : nice -n 15, <= 2 travailleurs tant que H6 tourne (refus au-dela sauf --allow-workers)."""
import os, re, sys, json, time, pathlib, argparse, shutil
for _k, _v in {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}.items(): os.environ.setdefault(_k, _v)      # profil sel78 / H6 (identique a diag_na_replay)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
ROOT = pathlib.Path(__file__).resolve().parents[2]
COMPARE = ("end", "win", "survit", "tick", "steps", "tuiles_hist", "tuiles_finales", "rang", "part_territoire")


def _resolve_agent(agent):
    """'e2:<json>' -> 'teacher5:<json>' + remplacement LOCAL AU PROCESSUS de teacher_v5.TeacherV5 par TeacherV5E2 (sous-classe ; json vide = v5 exact)."""
    if agent.startswith("e2:"):
        from ofsi.rl2 import teacher_v5 as T5, teacher_e2 as TE
        T5.TeacherV5 = TE.TeacherV5E2
        return "teacher5:" + agent[3:]
    return agent


def _job(job):
    spec, agent, horizon, evdir = job
    os.environ["OFSI_NUKE_EVENTS_DIR"] = str(evdir)
    from ofsi.rl2 import eval_big as EB, env2 as E2, e2_events as EV
    from ofsi.rl2 import league as L
    holder = {}; S0 = E2.Session; TA0 = L.TeacherAgent
    class CapSession(S0):                                     # capture du pid du demon (aucun changement de comportement)
        def __init__(self, *a, **kw): super().__init__(*a, **kw); holder["pid"] = self.e.p.pid
    class CapTA(TA0):                                         # capture de l'agent professeur (lecture de ses compteurs E2 en fin de partie ; aucun changement de comportement)
        def __init__(self, *a, **kw): super().__init__(*a, **kw); holder["t"] = self.t
    E2.Session = CapSession; L.TeacherAgent = CapTA
    try:
        r = EB.play((spec, _resolve_agent(agent), horizon))
    finally:
        E2.Session = S0; L.TeacherAgent = TA0
    pid = holder.get("pid"); ev = EV.read_events(evdir, pid) if pid else []
    src = EV.events_path(evdir, pid) if pid else None
    if src is not None and src.exists(): shutil.move(str(src), str(pathlib.Path(evdir) / f"{spec['_seed']}__{re.sub(r'[^A-Za-z0-9._-]+', '_', agent)[:60]}.jsonl"))
    r["e2"] = EV.summarize(ev); r["e2"]["agent_demande"] = agent
    t = holder.get("t"); r["e2_agent"] = dict(getattr(t, "e2", {}) or {}) if t is not None else None      # declenchements de la regle E2 (TeacherV5E2 ; mode none : declenchement « fantome » sans effet)
    return r


def select_specs(S_, seeds_from, select):
    """Selection PRE-ENREGISTREE des graines d'un bras E2 a partir du bras temoin (docs/PREREGISTRATION_E2.md §4) :
    triggered = graines ou la regle E2 s'est declenchee au moins une fois dans la partie TEMOIN ; check20 = les 20 PREMIERES graines (ordre des specs) NON declenchees (controle de determinisme)."""
    ctrl = {}
    for l in pathlib.Path(seeds_from).read_text().splitlines():
        if l.strip(): r = json.loads(l); ctrl[r["spec"]["_seed"]] = r
    trig = lambda r: bool((r.get("e2_agent") or {}).get("decisions_declenchees"))
    missing = [s["_seed"] for s in S_ if s["_seed"] not in ctrl or "error" in ctrl[s["_seed"]]]
    if missing: raise SystemExit(f"temoin incomplet ({len(missing)} graines manquantes ou en erreur, ex. {missing[:3]}) : terminer le bras temoin d'abord")
    out = []
    if "triggered" in select: out += [s for s in S_ if trig(ctrl[s["_seed"]])]
    if "check20" in select: out += [s for s in S_ if not trig(ctrl[s["_seed"]])][:20]
    if "rest" in select: out += [s for s in S_ if not trig(ctrl[s["_seed"]])][20:]          # amendement A2 : graines restantes (complement exact de triggered+check20)
    return sorted(out, key=lambda s: s["_id"])


def check_daemon():
    d = os.environ.get("OFSI_DAEMON", "")
    if "daemon_e2" not in d: raise SystemExit("OFSI_DAEMON doit pointer vers daemon_e2.mts (perf/e2_overlay.sh) : sans lui aucun evenement n'est produit")
    p = pathlib.Path(d) if os.path.isabs(d) else ROOT / "vendor/openfront-engine" / d
    if not p.exists(): raise SystemExit(f"demon introuvable : {p}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True); ap.add_argument("--out", required=True); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--horizon", type=int, default=2500)
    ap.add_argument("--replay", default=None, help="JSON de reference (mode rejeu retrospectif)"); ap.add_argument("--seeds", default=None, help="graines a rejouer (mode rejeu), separees par des virgules")
    ap.add_argument("--maps", default="Europe,NorthAmerica,Asia"); ap.add_argument("--bots", default="20,100"); ap.add_argument("--difficulties", default="Medium"); ap.add_argument("--games", type=int, default=45)
    ap.add_argument("--seed0", type=int, default=None); ap.add_argument("--allow-workers", action="store_true")
    ap.add_argument("--seeds-from", default=None, help="bras temoin (.partial.jsonl) : ne jouer que la selection --select (triggered, check20, triggered+check20, rest [A2])"); ap.add_argument("--select", default="triggered+check20"); a = ap.parse_args(argv)
    if a.workers > 2 and not a.allow_workers: raise SystemExit("au plus 2 travailleurs tant qu'une autre evaluation tourne (--allow-workers pour lever)")
    check_daemon()
    out = pathlib.Path(a.out).resolve(); evdir = pathlib.Path(str(out) + ".events"); evdir.mkdir(parents=True, exist_ok=True)      # ABSOLU : le demon tourne dans vendor/openfront-engine
    import multiprocessing as mp
    if a.replay:
        ref = json.loads((ROOT / a.replay).read_text()); by = {p["spec"]["_seed"]: p for p in ref["parties"]}
        seeds = a.seeds.split(","); jobs = [(by[s]["spec"], a.agent, ref.get("horizon", a.horizon), evdir) for s in seeds]
        if a.agent != ref["agent"] and not a.agent.startswith("e2:"): raise SystemExit(f"agent {a.agent} != agent du JSON de reference {ref['agent']}")
        res_f = pathlib.Path(str(out) + ".jsonl"); done = set()
        if res_f.exists(): done = {json.loads(l)["spec"]["_seed"] for l in res_f.read_text().splitlines() if l.strip()}
        todo = [j for j in jobs if j[0]["_seed"] not in done]; print(f"{len(jobs)} rejeux, {len(todo)} a jouer", flush=True)
        with mp.Pool(a.workers, maxtasksperchild=1) as pool:
            for r in pool.imap_unordered(_job, todo, chunksize=1):
                s = r["spec"]["_seed"]; r["_reproduit_reference"] = {k: r.get(k) == by[s].get(k) for k in COMPARE} if a.agent == ref["agent"] else None
                with res_f.open("a") as fh: fh.write(json.dumps(r) + "\n")
                print(s, r.get("end", r.get("error", "")[:300]), "tick", r.get("tick"), "reproduit", r["_reproduit_reference"], "mirv_sur_agent", (r.get("e2") or {}).get("mirv_sur_agent"), flush=True)
        return
    # ---- mode prospectif (pipeline E2 uniquement)
    if a.seed0 is None: raise SystemExit("--seed0 obligatoire (bloc pre-enregistre)")
    if not (92_000_000 <= a.seed0 < 93_000_000 or 96_000_000 <= a.seed0 < 99_000_000): raise SystemExit("E2/E4/E5/E6 : graines des blocs 92 M (docs/PREREGISTRATION_E2.md), 96 M (E4), 97 M (E5) ou 98 M (E6) uniquement")
    from ofsi.rl2.eval_big import specs, summarize
    from ofsi.rl2.eval_resume import load_partial, make_manifest
    S_ = specs(a.maps.split(","), [int(x) for x in a.bots.split(",")], a.difficulties.split(","), a.games, a.seed0)
    if a.seeds_from: S_ = select_specs(S_, a.seeds_from, a.select); print(f"selection {a.select} : {len(S_)} graines", flush=True)
    part = pathlib.Path(str(out) + ".partial.jsonl"); R = load_partial(part, str(out) + ".partial.meta.json", make_manifest(a, S_))
    done = {r["spec"]["_id"] for r in R}; todo = [s for s in S_ if s["_id"] not in done]; print(f"deja {len(done)} ; a jouer {len(todo)}", flush=True); t0 = time.time()
    with mp.Pool(a.workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(_job, [(s, a.agent, a.horizon, evdir) for s in todo], chunksize=1):
            R.append(r); part.open("a").write(json.dumps(r) + "\n")
            print(f"[{len(R)}/{len(S_)}]", r["spec"]["_seed"], r["spec"]["map"], r["spec"]["bots"], "ERREUR " + str(r["error"])[:200] if "error" in r else "ok", flush=True)   # issue JAMAIS affichee (contestation E5, objection 3)
    from ofsi.rl2.eval_big import code_identity, profile_identity
    rep = {"agent": a.agent, "horizon": a.horizon, "code": code_identity(), "profil": profile_identity(), "daemon": os.environ.get("OFSI_DAEMON"), "secondes": round(time.time() - t0), "resume": summarize(R), "parties": R}
    tmp = pathlib.Path(str(out) + ".tmp"); tmp.write_text(json.dumps(rep, indent=1)); os.replace(tmp, out)
    n_err = sum(1 for r in R if "error" in r)
    if n_err > 0.2 * max(1, len(R)): sys.exit(3)


if __name__ == "__main__":
    main()
