"""Extension « Calcul » (categorie 04) : benchmarks recus, RECOMMANDATIONS d'autotune (jamais appliquees en silence), simulateur d'ETA / de debit total par placement.
Regle : tout chiffre vient d'un debit MESURE (workers.perf, echantillons de taches reussies, benchmark versionne). Sans mesure : « inconnu », jamais une valeur inventee.
Un seul slot par machine (voir docs/OPENFRONT_SI_V2_ROADMAP.md, 04 : multi-slots non implemente, P0 WM2-REV-002)."""
import json, time
from .store import J, L

PAGE = {"key": "calcul", "label": "Calcul", "icon": "pulse", "module": "pages/compute.js"}
BENCH_KEEP = 5; BENCH_MAX_BYTES = 200_000; BENCH_STALE_S = 30 * 86400; EFF_KNEE = 0.95; GPU_GAIN_MIN = 1.5; SAMPLES_N = 200
BENCH_TASK = {"kind": "script", "params": {"script": "distributed/worker/bench.py", "args": ["--out", "runs/bench_result.json"], "outputs": ["runs/bench_result.json"], "output_kind": "dataset"},
              "note": "tache `script` existante (liste blanche) ; le resultat JSON est ensuite transmis a POST /api/v1/x/compute/bench (ou python -m distributed.worker.bench sur la machine)"}


def _bench_get(s, wid): return s.kv_get(f"compute.bench.{wid}", []) or []


def store_bench(s, wid, bench):
    if not isinstance(bench, dict) or not isinstance(bench.get("bench_version"), int) or not isinstance(((bench.get("cpu") or {}).get("scaling")), list): raise ValueError("benchmark invalide (bench_version, cpu.scaling attendus)")
    if len(json.dumps(bench)) > BENCH_MAX_BYTES: raise ValueError("benchmark trop volumineux")
    if not s.q1("SELECT 1 FROM workers WHERE id=? AND revoked=0", (wid,)): raise ValueError("machine inconnue")
    h = ([bench] + _bench_get(s, wid))[:BENCH_KEEP]; s.kv_set(f"compute.bench.{wid}", h); return len(h)


def samples(s, wid=None):
    """Debits reels observes (unites/s) par machine et par genre, depuis les taches reussies. Duree = finished-started : inclut l'envoi des artefacts, donc legerement pessimiste."""
    out = {}
    for t in s.q("SELECT lease_worker w, kind, unit, result, started, finished FROM tasks WHERE status='succeeded' AND lease_worker IS NOT NULL AND started IS NOT NULL AND finished>started ORDER BY finished DESC LIMIT ?", (SAMPLES_N * 5,)):
        if wid and t["w"] != wid: continue
        u = (L(t["result"], {}) or {}).get("units_done")
        if not u: continue
        v = out.setdefault(t["w"], {}).setdefault(f"{t['kind']}:{t['unit']}", [])
        if len(v) < SAMPLES_N: v.append(float(u) / (t["finished"] - t["started"]))
    return out


def rate_band(perf, key, smp):
    """(central, bas, haut, n, note) : central = perf (moyenne mobile du coordinateur) ; bornes = min/max des echantillons reels s'il y en a >= 2, sinon aucune incertitude estimable."""
    c = (perf or {}).get(key)
    if not c: return None
    v = (smp or {}).get(key) or []
    if len(v) >= 2: return c, min(min(v), c), max(max(v), c), len(v), f"{len(v)} taches mesurees"
    return c, c, c, len(v), "1 mesure : incertitude non estimable"


def recommend(hw, limits, bench_hist, perf, smp, now=None):
    """Recommandations par machine, chacune avec la mesure qui la justifie. NE MODIFIE RIEN. Liste vide + `missing` si rien n'est mesure."""
    now = now or time.time(); recs = []; missing = []
    b = bench_hist[0] if bench_hist else None
    if not b: return {"recs": [], "missing": ["aucun benchmark : lancer distributed/worker/bench.py sur cette machine (voir `bench_task`)"], "bench_age_s": None, "bench_stale": None}
    age = now - float(b.get("t", 0)); stale = age > BENCH_STALE_S
    if (b.get("host") or {}).get("cores") not in (None, hw.get("cores")): stale = True; missing.append("le nombre de coeurs a change depuis le benchmark : relancer")
    sc = (b.get("cpu") or {}).get("scaling") or []
    if sc:
        best = max(sc, key=lambda o: o["total_mips"]["median"]); top = best["total_mips"]["median"]
        pick = next(o for o in sorted(sc, key=lambda o: o["procs"]) if o["total_mips"]["median"] >= EFF_KNEE * top)
        spread = pick["total_mips"]; recs.append({"id": "threads", "setting": "limits.max_cores", "value": pick["procs"],
            "evidence": f"debit total {spread['median']} Mit/s a {pick['procs']} processus (min {spread['min']}, max {spread['max']}, n={spread['n']}) contre {top} au maximum mesure ({best['procs']} processus) ; efficacite par processus {pick['efficiency']}",
            "caveat": "microbenchmark CPU pur : valider sur la charge reelle (ticks/s moteur) avant/apres a workload identique"})
    g = b.get("gpu") or {}
    if g.get("available") and g.get("gflops") and g.get("cpu_gflops_same_op"):
        ratio = g["gflops"]["median"] / max(1e-9, g["cpu_gflops_same_op"])
        recs.append({"id": "gpu", "setting": "limits.use_gpu", "value": ratio >= GPU_GAIN_MIN, "evidence": f"matmul : GPU {g['gflops']['median']} GFLOP/s contre CPU {g['cpu_gflops_same_op']} GFLOP/s (x{ratio:.1f}) ; {g.get('device')}",
                     "caveat": "ne mesure pas le PPO complet ; AMP/compile non recommandes sans validation scientifique"})
    elif g and not g.get("available"): missing.append(f"GPU : {g.get('reason', 'non mesure')}")
    e = b.get("engine") or {}
    if e.get("available") and e.get("ticks_per_s"):
        recs.append({"id": "envs", "setting": "nombre d'environnements moteur", "value": None, "evidence": f"1 partie : {e['ticks_per_s']} ticks/s (une seule mesure, pas d'etendue)",
                     "caveat": "le nombre d'envs optimal n'est PAS mesure : lancer perf/scaling_probe.py (liste blanche) puis comparer le debit total ; aucune valeur recommandee sans cette courbe"})
    else: missing.append("moteur : non mesure sur cette machine (envs non recommandables)")
    missing.append("batch : aucun benchmark de taille de lot sur la charge reelle (non recommande)")
    return {"recs": recs, "missing": missing, "bench_age_s": int(age), "bench_stale": stale}


def simulate(tasks, workers, exclude=None):
    """Placements compares pour la file donnee. tasks=[{id,key,cost}], workers=[{id,name,bands:{key:(c,lo,hi,n,note)}}]. Une tache = un bloc indivisible sur UNE machine a la fois.
    Retourne, par scenario, un makespan central et une fourchette [rapide, lent] issue des bornes mesurees ; les taches sans mesure sont comptees a part (jamais estimees)."""
    def run(ws, which):
        free = {w["id"]: 0.0 for w in ws}; placed = []; unplaced = 0.0
        for t in sorted(tasks, key=lambda t: -t["cost"]):
            best = None
            for w in ws:
                b = w["bands"].get(t["key"])
                if not b: continue
                r = b[{"mid": 0, "fast": 2, "slow": 1}[which]]
                if r <= 0: continue
                fin = free[w["id"]] + t["cost"] / r
                if best is None or fin < best[0]: best = (fin, w["id"])
            if best is None: unplaced += t["cost"]; continue
            free[best[1]] = best[0]; placed.append((t["id"], best[1]))
        return max(free.values(), default=0.0), unplaced, placed
    def scenario(label, ws):
        mid, unp, placed = run(ws, "mid"); lo = run(ws, "fast")[0]; hi = run(ws, "slow")[0]
        n_unc = sum(1 for w in ws for b in w["bands"].values() if b[3] < 2)
        return {"label": label, "machines": [w["name"] for w in ws], "eta_s": round(mid), "range_s": [round(lo), round(hi)], "unplaceable_cost": round(unp, 1), "placed": len(placed),
                "uncertainty": "incertitude estimee depuis des taches reelles" if ws and n_unc == 0 else "au moins une machine n'a qu'une mesure : fourchette sous-estimee"}
    if not tasks: return {"scenarios": [], "note": "file vide"}
    ws = [w for w in workers if w["id"] != exclude] if exclude else list(workers); sc = [scenario("Toutes les machines mesurees", ws)] if ws else []
    for w in ws:
        if len(ws) > 1: sc.append(scenario(f"Sans {w['name']}", [x for x in ws if x["id"] != w["id"]]))
    for w in ws: sc.append(scenario(f"{w['name']} seule", [w]))
    return {"scenarios": sc, "note": "ordonnancement glouton (plus longue tache d'abord) ; un slot par machine ; temps de transfert/attente et pannes non modelises ; machines sans mesure du genre exclues"}


def _queue_tasks(s):
    return [{"id": r["id"], "key": f"{r['kind']}:{r['unit']}", "cost": float(r["est_cost"] or 0)} for r in s.q("SELECT id,kind,unit,est_cost FROM tasks WHERE status IN ('ready','waiting','leased','running') LIMIT 500") if (r["est_cost"] or 0) > 0]


def _workers(s, smp):
    out = []
    for w in s.q("SELECT id,name,perf FROM workers WHERE revoked=0 AND online=1"):
        perf = L(w["perf"], {}) or {}; out.append({"id": w["id"], "name": w["name"], "bands": {k: rate_band(perf, k, smp.get(w["id"], {})) for k in perf if perf[k]}})
    return out


def snapshot(app, exclude=None):
    s = app.store; smp = samples(s); now = time.time(); machines = []
    for w in s.q("SELECT id,name,online,hw,limits,perf FROM workers WHERE revoked=0"):
        hw = L(w["hw"], {}) or {}; lim = L(w["limits"], {}) or {}; perf = L(w["perf"], {}) or {}; hist = _bench_get(s, w["id"])
        machines.append({"id": w["id"], "name": w["name"], "online": bool(w["online"]), "profile": lim.get("profile") or "(historique)", "limits": lim, "cores": hw.get("cores"), "gpus": [g.get("name") for g in hw.get("gpus", [])],
                         "perf": {k: {"rate": v, "samples": len(smp.get(w["id"], {}).get(k, []))} for k, v in perf.items()}, "bench": hist[0] if hist else None, "bench_history": len(hist),
                         "autotune": recommend(hw, lim, hist, perf, smp.get(w["id"], {}), now)})
    return {"t": now, "machines": machines, "bench_task": BENCH_TASK, "simulation": simulate(_queue_tasks(s), _workers(s, smp), exclude),
            "multi_slots": {"implemented": True, "opt_in": True, "how": "limits.json du PC : \"slots\": N (eco = 1 ; au-dela de 2 seulement en extreme avec extreme_optin) ; plafonne par coeurs, RAM (2 Go/emplacement) et VRAM ; un GPU par tache sauf vram_gb declaree ; modifiable sans redemarrer le worker.", "limits": "gain de debit non mesure sur vrais ppo_train/eval ; isolation des ports/caches du moteur non verifiee ; aucun essai sur un vrai PC (voir roadmap 04)."}}


def _get(app, req): return 200, snapshot(app, ((req["qs"] or {}).get("exclude") or [None])[0])


def _post_bench(app, req):
    b = req["body"] or {}
    if not b.get("worker"): raise ValueError("worker requis")
    return 200, {"ok": True, "stored": store_bench(app.store, b["worker"], b.get("bench"))}


ROUTES = [("GET", r"/api/v1/x/compute", _get), ("POST", r"/api/v1/x/compute/bench", _post_bench)]
