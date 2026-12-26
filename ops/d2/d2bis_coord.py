#!/usr/bin/env python3
"""D2bis (it5 contre teacher5, bloc 84 M ; copie de ops/d2/d2coord.py) : generateur de paquets apparies, controle, soumission et fusion aveugle (docs/PREREGISTRATION_D2BIS.md).

Paquets : 54 paquets de 20 graines contigues du bloc 83 M (bg83000001..1080, ordre d'eval_big.specs : 20 bots puis 100 bots), jamais a cheval sur deux cellules.
Chaque paquet = DEUX taches (bras A = it4, bras B = teacher5) avec la MEME machine imposee (placement), donc les deux bras d'une graine sur la meme machine ;
les reprises automatiques du coordinateur restent sur cette machine. Machine fixee D'AVANCE par l'indice du paquet (p % 3 == 2 -> cloud, sinon MSI),
independante de toute issue. Machine perdue : le paquet ENTIER (A et B) est resoumis sur l'autre machine (suffixe _rN) ; la fusion prend, par paquet,
la tentative la plus recente ou les deux bras ont reussi sur la meme machine.
Controle avant soumission : arguments et sorties passes au filtre `_safe` du worker (version approuvee), version, profil, device_mode cpu au niveau de la
tache, graines = plan, carte/horizon du plan, machine designee.
Fusion (`merge`) : telecharge les sorties (SHA-256 verifie), verifie graines, specs, agent, horizon, profil, adaptateur, calcul, absence d'erreur, ajoute
`integrite.machine` (lease_worker du coordinateur), ecrit benchmarks/d2bis_it5_n1080.json, benchmarks/d2bis_v5_n1080.json et reports/d2bis/machine_par_graine.json.
Le bloc `code` final est l'identite du depot local propre (PREREGISTRATION_D2 §4, test d'identite du 18/12) ; celui des workers est garde dans `code_workers`.
AUCUNE issue n'est affichee (comptes et statuts seulement).

Usage : d2coord.py gen [--out spec.json] | check <spec.json> | submit <spec.json> | status | merge | selftest
"""
import argparse, json, os, pathlib, subprocess, sys, hashlib, urllib.request, urllib.error
_TF = pathlib.Path("/root/.ofsi_admin_token")                  # 20/12 : jeton admin change (ancien publie) ; fichier 0600 hors depot, prioritaire sur la variable d environnement
if _TF.is_file() and _TF.read_text().strip(): os.environ["OPEN_SI_ADMIN_TOKEN"] = _TF.read_text().strip()

COORD = "https://ofsi.57.128.183.60.sslip.io"
VERSION = "0fabd38ff740"
RELEASE = pathlib.Path("/home/user/ofsi-worker/release")
MAIN = pathlib.Path(__file__).resolve().parents[2]
EXP = "d2b_eval"
SEED0, GAMES, BOTS, MAP, HORIZON, PACK = 84000000, 540, (20, 100), "NorthAmerica", 2500, 20
MACHINES = {"cloud": "w_7f4dd1bc", "msi": "w_40f01106"}      # cloud : w_b820a1a1 jusqu au 26/12 (conteneur perdu)
AGENTS = {"A": "spawngreedy:runs/_snap/spawn_it5_last.pt", "B": "teacher5"}
IT4 = [{"sha": "d0533cf1fa4c663ba898d20e894fdebd3a5e9d232fd38affa6371fde820454fa", "path": "runs/_snap/spawn_it5_last.pt"},
       {"sha": "d862564582ced479029cb1d23741042acc866848946b7a9cf431d9c1e0da1885", "path": "runs/_snap/spawn_it5_last.pt.sha256"}]
ENV = {"OFSI_OBS": "v3", "OFSI_FRACS": "fine", "OFSI_SPAWNFEAT": "share"}
PRIO = 60
MSI_EN_LIGNE_AU_GEL = False                                # 20/12 : MSI hors ligne depuis le 18/12 -> tous les paquets sur le cloud (plan D2bis §4)
PLACEMENT = (lambda p: "cloud" if p % 3 == 2 else "msi") if MSI_EN_LIGNE_AU_GEL else (lambda p: "cloud")                                                  # au-dessus de la collecte DAgger (30)
OUT = {"A": MAIN / "benchmarks/d2bis_it5_n1080.json", "B": MAIN / "benchmarks/d2bis_v5_n1080.json", "machines": MAIN / "reports/d2bis/machine_par_graine.json"}
CACHE = pathlib.Path("/home/user/ofsi-worker/d2bis/cache")


def plan_seed(k):
    assert 1 <= k <= 2 * GAMES
    return (BOTS[0] if k <= GAMES else BOTS[1]), f"bg{SEED0 + k:08d}"


def packets():
    """[(p, k_first, k_last, bots, machine_key)] : 27 paquets par cellule, machine fixee par l'indice."""
    out = []
    for p in range(2 * GAMES // PACK):
        k1 = p * PACK + 1; k2 = k1 + PACK - 1; b1, _ = plan_seed(k1); b2, _ = plan_seed(k2)
        assert b1 == b2
        out.append((p, k1, k2, b1, PLACEMENT(p)))
    return out


def task(arm, p, k1, k2, bots, mkey, suffix=""):
    tid = f"d2b_{arm}_p{p:02d}{suffix}"
    args = ["--agent", AGENTS[arm], "--maps", MAP, "--bots", str(bots), "--games", str(k2 - k1 + 1), "--horizon", str(HORIZON),
            "--seed0", str(SEED0 + k1 - 1), "--workers", "4", "--out", f"{tid}.json"]
    return {"id": tid, "kind": "script", "version": VERSION, "env": dict(ENV), "inputs": [dict(i) for i in IT4] if arm == "A" else [],
            "placement": {"workers": [MACHINES[mkey]]}, "device_mode": "cpu",
            "params": {"script": "ofsi/rl2/eval_big.py", "args": args, "outputs": [f"{tid}.json"], "output_kind": "dataset"},
            "req": {"cores": 4, "ram_gb": 6}, "est_cost": 90 * (k2 - k1 + 1), "unit": "seconds", "priority": PRIO, "value": 1,
            "_d2": {"arm": arm, "packet": p, "k_first": k1, "k_last": k2, "machine": mkey}}


def gen(only=None, suffix="", machine_override=None):
    tasks = []
    for p, k1, k2, b, m in packets():
        if only is not None and p not in only: continue
        for arm in ("A", "B"): tasks.append(task(arm, p, k1, k2, b, machine_override or m, suffix))
    return {"experiment": {"id": EXP, "title": "D2bis : it5 contre teacher5 (v5), NorthAmerica Medium, bloc 84 M, 1 080 paires, paquets apparies (cloud)", "priority": PRIO},
            "tasks": tasks}


def worker_safe():
    sys.path.insert(0, str(RELEASE)); from distributed.worker.runners import _safe; return _safe


def static_check(spec):
    errs, _safe = [], worker_safe(); pairs = {}
    for t in spec["tasks"]:
        for v in t["params"]["args"] + t["params"]["outputs"]:
            try:
                if not _safe(v): errs.append(f"{t['id']} : refuse par _safe : {v!r}")
            except Exception: errs.append(f"{t['id']} : refuse par _safe : {v!r}")
        a = t["params"]["args"]; g = lambda f: a[a.index(f) + 1]; m = t["_d2"]
        if t.get("version") != VERSION: errs.append(f"{t['id']} : version {t.get('version')}")
        if t.get("env") != ENV: errs.append(f"{t['id']} : profil {t.get('env')}")
        if t.get("device_mode") != "cpu": errs.append(f"{t['id']} : device_mode {t.get('device_mode')!r} (cpu au niveau de la tache)")
        if g("--agent") != AGENTS[m["arm"]]: errs.append(f"{t['id']} : agent hors plan")
        if g("--horizon") != str(HORIZON) or g("--maps") != MAP: errs.append(f"{t['id']} : horizon/carte hors plan")
        if "/" in g("--out") or "\\" in g("--out"): errs.append(f"{t['id']} : --out hors racine")
        w = (t.get("placement") or {}).get("workers") or []
        if len(w) != 1: errs.append(f"{t['id']} : il faut exactement une machine"); continue
        s0, n, bots = int(g("--seed0")), int(g("--games")), int(g("--bots"))
        for j in range(1, n + 1):
            k = s0 + j - SEED0
            if not (1 <= k <= 2 * GAMES) or plan_seed(k)[0] != bots: errs.append(f"{t['id']} : graine k={k} hors plan ou mauvaise cellule"); break
        if m["arm"] == "A" and {i["path"] for i in t["inputs"]} != {i["path"] for i in IT4}: errs.append(f"{t['id']} : entrees it4 manquantes")
        pairs.setdefault((m["packet"], t["id"][len(f"d2b_{m['arm']}_p{m['packet']:02d}"):]), {})[m["arm"]] = (w[0], s0, n, bots)
    for key, v in pairs.items():
        if set(v) != {"A", "B"}: errs.append(f"paquet {key} : bras manquant ({sorted(v)})")
        elif v["A"] != v["B"]: errs.append(f"paquet {key} : A et B differents (machine ou graines) {v['A']} / {v['B']}")
    return errs


def api(path, tries=6):
    """GET authentifie ; 404 = tache absente (leve aussitot) ; erreurs reseau/proxy transitoires -> reessais."""
    import time, urllib.error
    for i in range(tries):
        r = urllib.request.Request(COORD + path, headers={"Authorization": "Bearer " + os.environ["OPEN_SI_ADMIN_TOKEN"]})
        try: return json.load(urllib.request.urlopen(r, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == tries - 1: raise
        except Exception:
            if i == tries - 1: raise
        time.sleep(3 * (i + 1))


def submit(spec_path):
    spec = json.load(open(spec_path)); errs = static_check(spec)
    if errs: print("REFUS :\n  " + "\n  ".join(errs[:20])); return 2
    clean = {**spec, "tasks": [{k: v for k, v in t.items() if k != "_d2"} for t in spec["tasks"]]}
    p = pathlib.Path(spec_path).with_suffix(".submit.json"); p.write_text(json.dumps(clean, indent=1))
    env = dict(os.environ, OFSI_COORD_URL=COORD, OFSI_COORD_TOKEN=os.environ["OPEN_SI_ADMIN_TOKEN"])
    r = subprocess.run([sys.executable, str(RELEASE / "distributed/cli/ofsi_dist.py"), "submit", str(p)], env=env, capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-800:]); return r.returncode


def task_records():
    """Statut, machine et artefact de chaque tache D2 (aucune issue)."""
    out = {}
    for p, k1, k2, b, m in packets():
        for arm in ("A", "B"):
            for suf in [""] + [f"_r{i}" for i in range(1, 4)]:
                tid = f"d2b_{arm}_p{p:02d}{suf}"
                try: d = api(f"/api/v1/tasks/{tid}", tries=12)
                except urllib.error.HTTPError as e:
                    if e.code == 404: continue  # tentative jamais soumise
                    raise SystemExit(f"{tid} : HTTP {e.code} persistant, fusion interrompue (jamais traiter une erreur comme une tache absente)")
                except Exception as e:
                    raise SystemExit(f"{tid} : erreur reseau persistante ({type(e).__name__}), fusion interrompue")
                arts = ((d.get("result") or {}).get("artifacts") or [])
                # lease_worker est efface quand le bail expire juste avant un resultat accepte en retard
                # (evenement late_result_accepted) : la machine est alors celle de l'evenement task_succeeded.
                worker = d.get("lease_worker") or next((e.get("worker_id") for e in (d.get("events") or []) if e.get("type") == "task_succeeded" and e.get("worker_id")), None)
                out[tid] = {"status": d.get("status"), "worker": worker, "packet": p, "arm": arm, "suffix": suf,
                            "artifact": next((a["sha"] for a in arts if a.get("name") == f"{tid}.json"), None), "updated": d.get("updated")}
    return out


def choose(recs):
    """Par paquet : tentative la plus recente (suffixe le plus grand) ou A et B ont reussi sur la MEME machine. -> {p: (recA, recB)} ; paquets manquants listes."""
    chosen, missing = {}, []
    for p, *_ in packets():
        ok = None
        for suf in [""] + [f"_r{i}" for i in range(1, 4)]:
            a, b = recs.get(f"d2b_A_p{p:02d}{suf}"), recs.get(f"d2b_B_p{p:02d}{suf}")
            if a and b and a["status"] == b["status"] == "succeeded" and a["worker"] == b["worker"] and a["artifact"] and b["artifact"]: ok = (a, b)
        if ok: chosen[p] = ok
        else: missing.append(p)
    return chosen, missing


def fetch(sha, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    import time
    for i in range(6):  # proxy intermittent : reessais ; l'empreinte SHA-256 reste exigee
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == sha: break
        r = subprocess.run(["curl", "-s", "-f", "-m", "300", "-H", f"Authorization: Bearer {os.environ['OPEN_SI_ADMIN_TOKEN']}", "-o", str(dst), f"{COORD}/api/v1/artifacts/{sha}"])
        if r.returncode == 0 and dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == sha: break
        time.sleep(5 * (i + 1))
    else:
        raise SystemExit(f"artefact {sha[:12]} : telechargement ou empreinte invalide apres 6 essais")
    return json.loads(dst.read_text())


def local_code():
    sys.path.insert(0, str(MAIN)); from ofsi.rl2.eval_big import code_identity; return code_identity()


def assemble(chosen_docs, code):
    """chosen_docs : {p: {"A": (worker, doc), "B": (worker, doc)}} -> (finalA, finalB, machines). Refus (SystemExit) sur toute incoherence."""
    want = {}
    for p, k1, k2, b, m in packets():
        for k in range(k1, k2 + 1): want[plan_seed(k)[1]] = (p, k, b)
    final, machines = {}, {}
    for arm in ("A", "B"):
        parts, head = {}, None
        for p, d in sorted(chosen_docs.items()):
            w, doc = d[arm]
            if doc.get("agent") != AGENTS[arm] or doc.get("horizon") != HORIZON: raise SystemExit(f"paquet {p} bras {arm} : agent/horizon hors plan")
            pf = (doc.get("obs_profile"), doc.get("spawnfeat"), doc.get("fracs"))
            if pf != ("v3", "share", "fine"): raise SystemExit(f"paquet {p} bras {arm} : profil {pf}")
            h = {k: doc.get(k) for k in ("agent", "horizon", "obs_profile", "spawnfeat", "fracs")}; h["perf"] = json.dumps(((doc.get("profil") or {}).get("perf") or {}), sort_keys=True)
            h["adapter"] = (doc.get("code") or {}).get("adapter_sha256")
            if head is None: head = (h, doc)
            elif h != head[0]: raise SystemExit(f"paquet {p} bras {arm} : en-tete different des autres paquets")
            for g in doc.get("parties", []):
                sd = (g.get("spec") or {}).get("_seed")
                if sd not in want or want[sd][0] != p: raise SystemExit(f"paquet {p} bras {arm} : graine {sd!r} hors paquet")
                if sd in parts: raise SystemExit(f"paquet {p} bras {arm} : graine {sd} en double")
                if "error" in g: raise SystemExit(f"paquet {p} bras {arm} : partie {sd} en erreur (paquet a relancer)")
                g = json.loads(json.dumps(g)); g["spec"]["_id"] = want[sd][1]
                g.setdefault("integrite", {})["machine"] = w; parts[sd] = g
                if arm == "A": machines[sd] = {"A": w}
                else: machines.setdefault(sd, {})["B"] = w
        if set(parts) != set(want): raise SystemExit(f"bras {arm} : {len(set(want) - set(parts))} graines absentes")
        h, doc = head
        final[arm] = {"agent": doc["agent"], "horizon": doc["horizon"], "obs_profile": doc["obs_profile"], "spawnfeat": doc["spawnfeat"], "fracs": doc["fracs"],
                      "code": code, "code_workers": doc.get("code"), "profil": doc.get("profil"), "version_code": VERSION,
                      "resume": "non calcule par la fusion (aveugle) ; voir reports/d2bis/verdict.json", "parties": [parts[s] for s in sorted(parts, key=lambda s: want[s][1])]}
    if code.get("adapter_sha256") != head[0]["adapter"]: raise SystemExit("adaptateur local different de celui des workers")
    return final["A"], final["B"], machines


def merge():
    recs = task_records(); chosen, missing = choose(recs)
    if missing: print(f"fusion impossible : {len(missing)} paquets sans paire reussie sur une meme machine : {missing}"); return 3
    code = local_code()
    if code.get("git_dirty") is not False or not code.get("engine_commit"): print(f"REFUS : depot local non propre ou moteur inconnu : {code}"); return 4
    docs = {p: {arm: (r["worker"], fetch(r["artifact"], CACHE / f"{r['artifact']}.json")) for arm, r in zip(("A", "B"), ab)} for p, ab in chosen.items()}
    A, B, M = assemble(docs, code)
    for k, obj in (("A", A), ("B", B), ("machines", M)):
        OUT[k].parent.mkdir(parents=True, exist_ok=True); OUT[k].write_text(json.dumps(obj, ensure_ascii=False))
    print(f"fusion OK : {len(A['parties'])} + {len(B['parties'])} parties ; machines : " + json.dumps({w: sum(1 for v in M.values() if v['A'] == w) for w in set(v['A'] for v in M.values())}))
    return 0


def status():
    recs = task_records(); c = {}
    for r in recs.values(): c[r["status"]] = c.get(r["status"], 0) + 1
    chosen, missing = choose(recs)
    print(json.dumps({"taches": c, "paquets_complets": len(chosen), "paquets_manquants": len(missing)})); return 0


def selftest():
    import copy
    ok = {}
    spec = gen(); ok["n_taches"] = len(spec["tasks"]) == 108
    ok["controle_ok"] = static_check(spec) == []
    ms = [t["_d2"]["machine"] for t in spec["tasks"] if t["_d2"]["arm"] == "A"]; ok["repartition"] = (ms.count("msi"), ms.count("cloud")) == ((36, 18) if MSI_EN_LIGNE_AU_GEL else (0, 54))
    seeds = []
    for t in spec["tasks"]:
        if t["_d2"]["arm"] == "A":
            a = t["params"]["args"]; s0, n = int(a[a.index("--seed0") + 1]), int(a[a.index("--games") + 1]); seeds += [s0 + j for j in range(1, n + 1)]
    ok["graines_plan"] = seeds == list(range(SEED0 + 1, SEED0 + 1081))
    s2 = json.loads(json.dumps(spec)); s2["tasks"][1]["placement"]["workers"] = ["w_autre"]; ok["refus_machines_differentes"] = bool(static_check(s2))
    s3 = json.loads(json.dumps(spec)); s3["tasks"][0]["device_mode"] = None; ok["refus_device"] = bool(static_check(s3))
    s4 = json.loads(json.dumps(spec)); s4["tasks"][0]["params"]["args"][-1] = "../x.json"; ok["refus_out"] = bool(static_check(s4))
    s5 = gen(only={4}, suffix="_r1", machine_override="cloud"); ok["relance_paquet"] = static_check(s5) == [] and len(s5["tasks"]) == 2
    # fusion synthetique
    sys.path.insert(0, str(MAIN)); from ofsi.rl2 import d2bis_verdict as V
    code = {"git_head": "x", "git_dirty": False, "engine_commit": "e", "adapter_sha256": "a"}
    def doc(arm, p, k1, k2, b):
        return {"agent": AGENTS[arm], "horizon": HORIZON, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine", "code": {"adapter_sha256": "a", "engine_commit": None},
                "profil": {"perf": dict(V.PLAN["perf_requis"])},
                "parties": [{"spec": {"map": MAP, "bots": b, "difficulty": "Medium", "overtime": True, "_seed": plan_seed(k)[1], "_id": k - k1 + 1}, "win": k % 4 == 0 if arm == "A" else k % 5 == 0,
                             "survit": True, "end": "win", "calcul": dict(V.PLAN["calcul"][arm]), "integrite": {"code": {"adapter_sha256": "a"}, "spawn_acceptee": {"tile": k}}} for k in range(k1, k2 + 1)]}
    docs = {p: {arm: (MACHINES[m], doc(arm, p, k1, k2, b)) for arm in ("A", "B")} for p, k1, k2, b, m in packets()}
    A, B, M = assemble(docs, code)
    try: V.verdict(A, B, M); ok["fusion_puis_verdict"] = True
    except V.Refus as e: ok["fusion_puis_verdict"] = False; print("refus inattendu :", e)
    bad = copy.deepcopy(docs); bad[3]["B"][1]["parties"].pop();
    try: assemble(bad, code); ok["fusion_refus_manquante"] = False
    except SystemExit: ok["fusion_refus_manquante"] = True
    bad = copy.deepcopy(docs); bad[5]["A"][1]["parties"][2]["error"] = "x"
    try: assemble(bad, code); ok["fusion_refus_erreur"] = False
    except SystemExit: ok["fusion_refus_erreur"] = True
    bad = copy.deepcopy(docs); bad[6]["A"][1]["parties"][0]["spec"]["_seed"] = "bg83000999"
    try: assemble(bad, code); ok["fusion_refus_hors_paquet"] = False
    except SystemExit: ok["fusion_refus_hors_paquet"] = True
    recs = {f"d2b_{arm}_p{p:02d}": {"status": "succeeded", "worker": MACHINES[m], "artifact": "s"} for p, k1, k2, b, m in packets() for arm in ("A", "B")}
    recs["d2b_B_p07"]["worker"] = "w_autre"; ch, mi = choose(recs); ok["choix_refuse_machines_differentes"] = mi == [7]
    recs["d2b_A_p07_r1"] = {"status": "succeeded", "worker": "w_b820a1a1", "artifact": "s"}; recs["d2b_B_p07_r1"] = dict(recs["d2b_A_p07_r1"])
    ch, mi = choose(recs); ok["choix_relance"] = mi == [] and ch[7][0] is recs["d2b_A_p07_r1"]
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("spec", nargs="?"); ap.add_argument("--out", default="/home/user/ofsi-worker/d2bis/spec_eval.json")
    a = ap.parse_args()
    if a.cmd == "gen": pathlib.Path(a.out).write_text(json.dumps(gen(), indent=1)); print(a.out); return 0
    if a.cmd == "check": e = static_check(json.load(open(a.spec))); print("OK" if not e else "\n".join(e)); return 0 if not e else 2
    if a.cmd == "submit": return submit(a.spec)
    if a.cmd == "status": return status()
    if a.cmd == "merge": return merge()
    if a.cmd == "selftest": return selftest()
    ap.error("commande inconnue")


if __name__ == "__main__": sys.exit(main())
