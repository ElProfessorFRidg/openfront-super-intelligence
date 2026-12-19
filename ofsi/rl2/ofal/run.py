"""Application des scanners OFAL-lite aux resultats existants (lecture seule ; aucun moteur, aucune ecriture dans benchmarks/, data/, runs/).

Usage (secondes a ~1 min, un seul processus, sans torch) :
  nice -n 19 python -m ofsi.rl2.ofal.run --out reports/ofal_lite [--data-root /chemin/vers/data]
Sorties : <out>/A_*.json, B_*.json, C_*.json, D_*.json, E_*.json, F_*.json, shards.json, summary.json (resume chiffre, entrees, SHA-256 des fichiers lus).
"""
import argparse, collections, glob, gzip, hashlib, json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np
from ofsi.rl2.ofal import scanners as SC

ROOT = pathlib.Path(__file__).resolve().parents[3]
SEL74 = {"v5": "benchmarks/sel74_v5_n108.json", "e08_corrige": "benchmarks/sel74_e08_maskstop1_n108.json", "e08_ancien": "benchmarks/sel74_e08_maskstop0_n108.json"}
SHARD_DIRS = ["dagger_spawn_it1", "dagger_spawn_it2", "dagger_v5_it1", "dagger_v5_it2", "spawn_v5", "demos_v5"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def load_json(path):
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f: return json.load(f)


def bench_files():
    """Tous les benchmarks au format eval_big portant exec_n + ledger."""
    out = {}
    for f in sorted(glob.glob(str(ROOT / "benchmarks/*.json"))):
        try: d = load_json(f)
        except Exception: continue
        if isinstance(d, dict) and isinstance(d.get("parties"), list) and any(isinstance(p, dict) and "exec_n" in p and "ledger" in p for p in d["parties"]):
            out[pathlib.Path(f).name] = d
    return out


def diag_runs(pattern):
    out = []
    for f in sorted(glob.glob(str(ROOT / pattern))):
        try: d = load_json(f)
        except Exception: continue
        if isinstance(d, dict): out.append((os.path.relpath(f, ROOT), d))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="reports/ofal_lite"); ap.add_argument("--data-root", default=str(ROOT / "data")); a = ap.parse_args()
    out = ROOT / a.out; out.mkdir(parents=True, exist_ok=True); inputs = {}; summ = {}
    w = lambda name, obj: (out / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")

    # ---- benchmarks ----
    B = bench_files()
    for k, f in SEL74.items(): inputs[f] = sha(ROOT / f)
    sel = {k: load_json(ROOT / f)["parties"] for k, f in SEL74.items()}
    a_all = {}
    for name, d in B.items():
        r = SC.a_spawn_orders_bench(d["parties"]); r["fichier"] = name; r["agent"] = d.get("agent"); r["code"] = d.get("code"); r["maskstop"] = ((d.get("profil") or {}).get("env_ofsi") or {}).get("OFSI_MASKSTOP")
        a_all[name] = r
    w("A_apparition_benchmarks.json", a_all)
    summ["A_benchmarks"] = {n: {"agent": r["agent"], "n": r["n_unites"], "parties_avec_extras": r["stats"]["parties_avec_extras"], "distribution": r["stats"]["distribution_extras"],
                                "incoherentes": r["stats"]["incoherentes"], "maskstop": r["maskstop"]} for n, r in a_all.items()}
    b_all = {k: SC.b_decode_bench(p) for k, p in sel.items()}; w("B_decodage_sel74.json", b_all)
    summ["B_sel74"] = {k: {"parties_invalid_exec": r["stats"]["parties_invalid_exec"], "non_executes_par_type": r["stats"]["non_executes_par_type"]} for k, r in b_all.items()}
    c = SC.c_coverage_bench(sel); w("C_couverture_sel74.json", c)
    summ["C_sel74"] = {k: {"n_hors_apparition": v["n_hors_apparition"], "n_avec_spawn": v["n_avec_spawn"], "types": v["types_emis_hors_apparition"]} for k, v in c["agents"].items()}
    summ["C_sel74"]["differences"] = c["differences"]; summ["C_sel74"]["jamais_emis_par_aucun"] = c["jamais_emis_par_aucun"]
    d_all = {k: SC.d_attribution_bench(p) for k, p in sel.items()}; w("D_attribution_sel74.json", d_all)
    summ["D_sel74"] = {k: {"anomalies": [{kk: an[kk] for kk in an if kk != "preuve"} for an in r["anomalies"]], "hors_ledger": r["stats"]["hors_ledger"],
                           "parties_attaque_efficaces_gt_acceptees": r["stats"]["parties_attaque_efficaces_gt_acceptees"]} for k, r in d_all.items()}
    f_all = {k: SC.f_ledger_vs_obs_bench(p) for k, p in sel.items()}; w("F_ledger_sel74.json", f_all)
    summ["F_sel74"] = {k: {"par_code": r["stats"]["par_code"], "F3": collections.Counter(x["unite"] for x in r["anomalies"] if x["code"].startswith("F3"))} for k, r in f_all.items()}
    e_b = {k: SC.e_absurd_states([(f"{k}:{p['spec']['_seed']}", p.get("fin_trace") or []) for p in ps if "spec" in p]) for k, ps in sel.items()}; w("E_etats_sel74.json", e_b)
    summ["E_sel74"] = {k: {"series": r["n_unites"], "series_avec": r["stats"]["series_avec"], "E1": [x["serie"] for x in r["anomalies"] if x["code"].startswith("E1")]} for k, r in e_b.items()}

    # ---- trajectoires de diagnostic ----
    rev = diag_runs("reports/diag_revenus/runs/*.json"); probes = diag_runs("reports/diag_revenus/probe_apparition/*.json"); t150 = diag_runs("reports/diag_morts/traces150/*.json")
    morts = [x for x in diag_runs("reports/diag_morts/*.json") if "trajectoire" in x[1]]; comp = diag_runs("reports/diag_composantes/runs/*.json.gz")
    a_tr = {"revenus_runs": SC.a_spawn_orders_traj(rev), "revenus_sondes": SC.a_spawn_orders_traj(probes), "traces150": SC.a_spawn_orders_traj(t150)}; w("A_apparition_trajectoires.json", a_tr)
    summ["A_trajectoires"] = {k: {"runs": r["n_unites"], "avec_apparition": r["stats"]["runs_avec_decision_apparition"], "anomalies": r["n_anomalies"], "sequences": r["stats"]["sequences"]} for k, r in a_tr.items()}
    b_tr = SC.b_mask_trace(t150); w("B_masque_traces150.json", b_tr); summ["B_traces150"] = {"decisions": b_tr["n_unites"], **b_tr["stats"]}
    e_tr = {"revenus_runs": SC.e_absurd_states([(n, r.get("trajectoire") or []) for n, r in rev]), "diag_morts": SC.e_absurd_states([(n, r.get("trajectoire") or []) for n, r in morts]),
            "diag_composantes": SC.e_absurd_states([(n, r.get("trajectoire") or []) for n, r in comp])}
    w("E_etats_trajectoires.json", e_tr)
    summ["E_trajectoires"] = {k: {"series": r["n_unites"], "series_avec": r["stats"]["series_avec"], "E1": [(x["serie"], x["decisions"], x["ratio_max"]) for x in r["anomalies"] if x["code"].startswith("E1")]} for k, r in e_tr.items()}
    f_tr = {"diag_morts": SC.f_ledger_vs_traj(morts), "diag_composantes": SC.f_ledger_vs_traj(comp)}; w("F_trajectoires.json", f_tr)
    summ["F_trajectoires"] = {k: {"runs": r["n_unites"], "divergents": r["n_anomalies"], "exemples": r["anomalies"][:8]} for k, r in f_tr.items()}

    # ---- shards ----
    sh = {}; cov = {}
    for dname in SHARD_DIRS:
        p = pathlib.Path(a.data_root) / dname
        files = sorted(p.glob("*.npz")) if p.is_dir() else []
        meta = sorted(p.glob("meta*.json")) if p.is_dir() else []
        ent = {"chemin": str(p), "present": p.is_dir(), "shards": len(files), "meta": [load_json(m).get("args") or {} for m in meta], "resultats": [], "A": [], "B": []}
        rows = []
        for f in files:
            z = np.load(f, allow_pickle=False); inputs[str(f)] = sha(f)
            res, oa, ob = SC.a_b_shard(f.name, z); ent["resultats"].append(res); ent["A"] += oa; ent["B"] += ob; rows.append(SC.shard_rows(z))
        if rows: cov[dname] = SC.c_coverage_shard(rows)
        if files: ent["F_auto_embargo"] = SC.f_self_embargo_shard([(f.name, np.load(f, allow_pickle=False)) for f in files])
        tot = collections.Counter()
        for res in ent["resultats"]:
            tot["lignes"] += res["lignes"]; tot["lignes_apparition"] += res["lignes_apparition"]
            for kind in ("etiquette", "execute"):
                if f"A_{kind}" in res:
                    tot[f"A_{kind}_lignes"] += res[f"A_{kind}"]["lignes"]; tot[f"A_{kind}_episodes"] += res[f"A_{kind}"]["n_episodes"]
                    tot[f"B_{kind}_violations"] += res[f"B_{kind}"]["violations"]
            if "F_src0_execute_vs_etiquette" in res: tot["F_src0_divergentes"] += res["F_src0_execute_vs_etiquette"]["divergentes"]; tot["F_src0_lignes"] += res["F_src0_execute_vs_etiquette"]["lignes_src0"]
        ent["totaux"] = dict(tot); sh[dname] = ent
    w("shards.json", sh); w("C_couverture_shards.json", cov)
    summ["shards"] = {k: {"present": v["present"], "shards": v["shards"], **v["totaux"],
                          **({"auto_embargo_precoce": {"episodes": v["F_auto_embargo"]["n_unites"], "au_dessus_seuil": v["F_auto_embargo"]["n_anomalies"], "histogramme": v["F_auto_embargo"]["stats"]["histogramme_[0,.01,.1,.5,.9,1]"],
                                                      "embargo_all_executes": v["F_auto_embargo"]["stats"]["episodes_avec_embargo_all_execute"]}} if "F_auto_embargo" in v else {})} for k, v in sh.items()}
    summ["C_shards"] = {k: {"legaux_jamais_etiquetes": v["legaux_jamais_etiquetes"], "jamais_legaux": v["jamais_legaux"]} for k, v in cov.items()}
    summ["entrees_sha256"] = inputs
    w("summary.json", summ); print(json.dumps({k: v for k, v in summ.items() if k != "entrees_sha256"}, indent=1, ensure_ascii=False, default=str)[:20000])


if __name__ == "__main__":
    main()
