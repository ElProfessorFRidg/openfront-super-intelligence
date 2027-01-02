"""Resume et VERDICT technique du test de fumee Z0 (perf/run_zero_smoke.sh) : relit les fichiers produits (rien n'est recalcule a partir de memoire), compte, et echoue si un controle ne passe pas.
Controles : lignee zero (provenance + controle du checkpoint), temoin contamine refuse, integrite de collecte (0 hors masque, 0 ordre apres SPAWN, logp/valeurs/avantages/recompenses finis),
evaluation courte : drapeaux OFSI_MASKSTOP=1 / OFSI_DECODE_SEED=hash enregistres, decision d'apparition = SPAWN seul, toutes les sous-actions dans le masque.
Usage : python perf/zero_smoke_summary.py OUT_DIR  -> OUT_DIR/smoke_summary.json"""
import sys, json, hashlib, pathlib

out = pathlib.Path(sys.argv[1]); run = out / "z0_smoke"; checks = {}
M = [json.loads(l) for l in open(run / "metrics.jsonl")]
prov = json.load(open(run / "provenance.json")); lc = json.load(open(out / "lineage_check.json")); refus = json.load(open(out / "z0_contamine" / "lineage_refus.json"))
man = json.load(open(run / "ckpt_latest.pt.lineage.json"))
I = {}
for r in M:
    for k, v in r["integrity"].items():
        if isinstance(v, (int,)) and not isinstance(v, bool) and k not in ("logp_min",): I[k] = I.get(k, 0) + v
last = M[-1]
checks["lignee_provenance_zero"] = prov["lineage"]["zero_strict"] and prov["lineage"]["violations"] == []
checks["lignee_checkpoint_zero"] = lc["zero_strict"] and lc["lineage"] == "zero" and man["lineage"] == "zero"
checks["init_aleatoire_empreinte"] = bool((prov.get("init_fingerprint") or {}).get("sha256")) and man.get("init_fingerprint", {}).get("sha256") == prov["init_fingerprint"]["sha256"]
checks["temoin_contamine_refuse"] = refus["lineage"] == "teacher" and not (out / "z0_contamine" / "ckpt_latest.pt").exists()
checks["maskstop_effectif"] = prov["maskstop_effectif"] is True
checks["collecte_0_hors_masque"] = I.get("mask_viol_type", 0) == 0 and I.get("mask_viol_ptr", 0) == 0
checks["collecte_0_ordre_apres_spawn"] = I.get("spawn_extra", 0) == 0 and I.get("spawn_decisions", 0) >= 1
checks["finis_logp_val_adv_rew"] = all(I.get(k, 0) == 0 for k in ("nonfinite_logp", "nonfinite_val", "nonfinite_adv", "nonfinite_rew", "nonfinite_lp_train")) and all(r["pg_loss"] == r["pg_loss"] and r["v_loss"] == r["v_loss"] for r in M)
ev = json.load(open(out / "eval_smoke.json")); p = ev["parties"][0]; perf = ev["profil"]["perf"]
tr = [json.loads(l) for l in open(out / "eval_smoke.json.decisions.jsonl")]
sp = [t for t in tr if t["spawnPhase"]]
checks["eval_drapeaux"] = perf.get("OFSI_MASKSTOP") == "1" and perf.get("OFSI_DECODE_SEED") == "hash"
checks["eval_apparition_spawn_seul"] = len(sp) >= 1 and all([a["type"] for a in t["actions"]] == ["SPAWN"] for t in sp)
checks["eval_actions_dans_masque"] = all(a["type_disponible"] for t in tr for a in t["actions"])
checks["eval_sans_erreur"] = "error" not in p
checks["code_propre"] = ev["code"].get("git_dirty") is False
summary = {"verdict": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
           "entrainement": {"updates": last["update"], "decisions": last["env_steps"], "wall_s": last["wall_s"], "cpu_s_arbre": last["cpu_s_tree"], "dec_par_s_mur": round(last["env_steps"] / last["wall_s"], 2),
                            "dec_par_s_par_update": [r["decisions_per_s"] for r in M], "collect_s": [r["collect_s"] for r in M], "train_s": [r["train_s"] for r in M],
                            "episodes_finis": sum(r["episodes_finished"] for r in M), "victoires": sum(r["wins"] for r in M), "entropie": [round(r["entropy"], 2) for r in M],
                            "approx_kl": [round(r["approx_kl"], 4) for r in M], "clipfrac": [round(r["clipfrac"], 4) for r in M], "value_ev": [r["integrity"].get("value_ev") for r in M],
                            "invalid_exec_frac_fin": round(last["invalid_exec_frac"], 4), "integrite_cumulee": I, "logp_min": min(r["integrity"]["logp_min"] for r in M)},
           "provenance": {"lineage": prov["lineage"]["lineage"], "parents": prov["manifest_parents"], "init_fingerprint": prov["init_fingerprint"]["sha256"], "engine_seed_ns": prov["engine_seed_ns"], "code": prov["code"],
                          "perf": prov["perf"]["flags"], "engine_commit": prov["perf"]["engine_commit"], "engine_dirty": prov["perf"]["engine_dirty"]},
           "temoin_negatif": {"lineage": refus["lineage"], "violations": [v["type"] + " " + v["ref"] for v in refus["violations"]]},
           "evaluation_courte": {"spec": p["spec"], "end": p.get("end"), "decisions": p.get("steps"), "secondes": p.get("secondes"), "invalid_exec": p.get("invalid_exec"), "exec_n": p.get("exec_n"),
                                 "graine_decodage_attendue": int(hashlib.sha256(("ofsi-decode-v1|" + p["spec"]["_seed"]).encode()).hexdigest()[:8], 16), "perf": perf, "code": ev["code"],
                                 "apparition": [[a["type"] for a in t["actions"]] for t in sp]}}
json.dump(summary, open(out / "smoke_summary.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({"verdict": summary["verdict"], "checks": checks, "entrainement": {k: summary["entrainement"][k] for k in ("decisions", "wall_s", "cpu_s_arbre", "dec_par_s_mur")}}, indent=1, ensure_ascii=False))
sys.exit(0 if summary["verdict"] == "PASS" else 1)
