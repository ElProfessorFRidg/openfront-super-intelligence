"""Tests PASS/FAIL des outils de la RELANCE Neural Lab (rerun.py, families.py, probes.compare_probes, correctif OFSI_NSTART_FIX de env2_multi.py).
Hors moteur (rapides) par defaut ; `--engine` ajoute : correctif n_start sur une vraie partie MultiSession, et une instance de chaque famille (cible_faible, invasion_navale).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share nice -n 19 python ofsi/rl2/neural_lab/test_rerun.py [--engine] [--ckpt CKPT]
Les tests travaillent dans un dossier temporaire et ne suppriment que ce qu'ils ont cree."""
import sys, os, pathlib, argparse, json, copy, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np
import torch
torch.set_num_threads(1)
from ofsi.rl2 import space as S
from ofsi.rl2.neural_lab import probes as PR, families as FA, forge as F, rerun as RR

RES = []
SC = pathlib.Path(__file__).resolve().parent / "scenarios"


def check(name, cond, extra=""):
    RES.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + extra if extra else ""), flush=True)


def test_compare_probes():
    rng = np.random.default_rng(0); n, g = 600, 60; groups = np.repeat(np.arange(g), n // g)
    x = rng.normal(size=(n, 5)); y = ((x[:, 0] * x[:, 1]) > 0).astype(int)            # signal NON lineaire des entrees brutes
    raw = x; enriched = np.concatenate([x, (x[:, :1] * x[:, 1:2])], 1)                    # « representation » qui contient le produit (au-dela du lineaire brut)
    r = PR.compare_probes({"brut_entrees": raw, "riche": enriched, "copie": raw.copy()}, y, groups, "bin", seed=0)
    d = r["par_jeu"]["riche"]; c = r["par_jeu"]["copie"]
    check("compare_probes_detecte_representation_au_dela_du_brut", d["diff_vs_ref"] > 0.2 and d["diff_exclut_0"], f"diff {d['diff_vs_ref']:.3f} IC {d['diff_ic95']}")
    check("compare_probes_copie_du_brut_diff_nulle", abs(c["diff_vs_ref"]) < 1e-9 and not c["diff_exclut_0"], f"diff {c['diff_vs_ref']} IC {c['diff_ic95']}")
    yp = rng.permutation(y); rp = PR.compare_probes({"brut_entrees": raw, "riche": enriched}, yp, groups, "bin", seed=0)
    check("compare_probes_labels_permutes_pas_d_effet", abs(rp["par_jeu"]["riche"]["metrique"] - 0.5) < 0.1, f"AUC {rp['par_jeu']['riche']['metrique']:.3f}")
    # hors distribution : entrainement sur une source, test sur une autre (decalage de moyenne) ; le signal planté doit survivre
    xt = rng.normal(size=(200, 5)) + 0.5; yt = ((xt[:, 0] - 0.5) * (xt[:, 1] - 0.5) > 0).astype(int); gt = np.repeat(np.arange(20), 10)
    ro = PR.compare_probes({"brut_entrees": raw, "riche": enriched}, y, groups, "bin", seed=0, feats_test={"brut_entrees": xt, "riche": np.concatenate([xt, xt[:, :1] * xt[:, 1:2]], 1)}, y_test=yt, groups_test=gt)
    check("compare_probes_mode_hors_distribution_s_execute", ro["n_test"] == 200 and "diff_vs_ref" in ro["par_jeu"]["riche"], json.dumps(ro["par_jeu"]["riche"]))
    rr = PR.compare_probes({"brut_entrees": raw, "riche": enriched}, x[:, 0] * x[:, 1], groups, "reg", seed=0)
    check("compare_probes_regression", rr["par_jeu"]["riche"]["diff_vs_ref"] > 0.5 and rr["par_jeu"]["riche"]["diff_exclut_0"], f"R2 diff {rr['par_jeu']['riche']['diff_vs_ref']:.3f}")


def test_families_dsl():
    for name in ("cible_faible_v1", "invasion_navale_v1"):
        sp = F.load_spec(SC / f"{name}.json"); check(f"dsl_famille_{name}_valide", FA.validate(sp) == [], str(FA.validate(sp)))
    sp = F.load_spec(SC / "cible_faible_v1.json")
    bad = copy.deepcopy(sp); bad["arms"]["W_faible"]["at_S"][0]["agent"] = "policy"; check("dsl_famille_refuse_script_impose_a_la_politique", any("seule l'adversaire" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); bad["arms"]["P_piege"]["after_S1"] = "teleport"; check("dsl_famille_refuse_after_S1_inconnu", any("after_S1" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); bad["arms"]["W_faible"]["at_S"][0]["intent"] = "nuke"; check("dsl_famille_refuse_intent_inconnu", any("intent inconnu" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); bad["arms"]["W_faible"]["at_S"][0]["fraction"] = 1.5; check("dsl_famille_refuse_fraction", any("fraction" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); del bad["arms"]["P_piege"]; check("dsl_famille_refuse_bras_manquant", any("bras attendus" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); bad["family"] = "menace_reserve"; check("dsl_famille_refuse_famille_inconnue", any("famille inconnue" in e for e in FA.validate(bad)))
    bad = copy.deepcopy(sp); bad["agents"]["policy"]["driver"] = "instrumentation_script"; check("dsl_famille_refuse_pilote_scripte", any("librement" in e for e in FA.validate(bad)))
    v2 = F.load_spec(SC / "cible_faible_v2.json"); check("dsl_famille_cible_faible_v2_valide", FA.validate(v2) == [], str(FA.validate(v2)))
    check("dsl_cible_v2_ne_change_que_la_manipulation_et_le_critere_tiers (amendement 3)",
          {k for k in sp if sp[k] != v2[k]} == {"id", "description", "arms", "setup"} and v2["seeds"] == sp["seeds"] and v2["contrasts"] == sp["contrasts"]
          and {k: v for k, v in v2["setup"]["bifurcate_when"].items() if k != "adversary_third_target"} == sp["setup"]["bifurcate_when"]
          and v2["arms"]["F_fort"] == sp["arms"]["F_fort"] and all(v2["arms"][a]["at_S"][0]["intent"] == "attack_third" and v2["arms"][a].get("after_S1") == sp["arms"][a].get("after_S1") for a in ("W_faible", "P_piege")))
    check("rerun_prereg_amendement_3_present", "attack_third" in RR.PREREG_RERUN_AMENDEMENT_3["regle"])
    check("dsl_menace_v1_toujours_valide_pour_forge", F.validate(F.load_spec(SC / "menace_reserve_v1.json")) == [])
    check("dsl_menace_na_v1_ne_differe_que_par_la_carte", (lambda a, b: {k for k in a if a[k] != b[k]} == {"id", "engine"} and {k for k in a["engine"] if a["engine"][k] != b["engine"][k]} == {"map"})(
        F.load_spec(SC / "menace_reserve_v1.json"), F.load_spec(SC / "menace_reserve_na_v1.json")))


def test_attack_third():
    """intent attack_third (amendement 3) sur un executeur factice : 1er joueur de la liste de l'adversaire autre que la politique ET legal ; jamais la politique ; None si aucun."""
    import types
    ex = FA.FamilyExecutor.__new__(FA.FamilyExecutor); pl = [{"id": "POL"}, {"id": "X"}, {"id": "Y"}]
    view0 = types.SimpleNamespace(cur=({"self": {"id": "POL"}}, None, {})); view1 = types.SimpleNamespace(cur=({"self": {"id": "ADV"}, "players": pl}, None, {}))
    ex.ms = types.SimpleNamespace(views=[view0, view1]); o0 = S.OFF["players"][0]; tA = S.T["ATTACK_PLAYER"]
    obs = {"type_mask": np.zeros(S.NT, bool), "ptr_mask": np.zeros((S.NT, S.NB), bool)}; obs["type_mask"][tA] = True
    obs["ptr_mask"][tA, o0 + 0] = True; obs["ptr_mask"][tA, o0 + 2] = True                   # politique legale, X illegal, Y legal
    check("attack_third_choisit_le_1er_tiers_legal_jamais_la_politique", ex.adv_third_target(obs) == 2, str(ex.adv_third_target(obs)))
    A, notes = ex.adv_arm(obs, [{"agent": "adversary", "intent": "attack_third", "fraction": 0.9}])
    check("attack_third_action_ATTACK_PLAYER_sur_le_tiers", A == [(tA, o0 + 2, F.frac_index(0.9))] and notes == [], f"{A} {notes}")
    obs["ptr_mask"][tA, o0 + 2] = False
    A, notes = ex.adv_arm(obs, [{"agent": "adversary", "intent": "attack_third", "fraction": 0.9}])
    check("attack_third_aucun_tiers_legal_note_et_pas_d_action", A == [] and notes == ["tiers_illegal"] and ex.adv_third_target(obs) is None)
    ex.obs = [None, obs]
    check("bifurcation_refusee_sans_tiers_si_critere_demande", ex.extra_bifurcation_ok({"adversary_third_target": True}) is False and ex.extra_bifurcation_ok({}) is True)


def test_lo_ap_adv_and_obs_diff():
    NT, NB = S.NT, S.NB; lp = torch.log_softmax(torch.zeros(1, NT), -1); ptr = torch.full((1, NB), -1e9); j = S.OFF["players"][0] + 3; ptr[0, j] = np.log(0.25); ptr[0, j + 1] = np.log(0.75)
    r = {"lp_type": lp, "ptr_lp_ATTACK_PLAYER": ptr, "ptr_any_ATTACK_PLAYER": torch.tensor([True]), "legal_ATTACK_PLAYER": torch.tensor([True])}
    v = FA.lo_ap_adv(r, 3); check("lo_ap_adv_formule", v is not None and abs(v - np.log(0.25)) < 1e-6, f"{v}")
    check("lo_ap_adv_none_si_pointeur_illegal", FA.lo_ap_adv(r, 5) is None)
    check("lo_ap_adv_none_si_adversaire_absent", FA.lo_ap_adv(r, None) is None)
    a = {"self": np.zeros(3), "players": np.zeros((2, 2)), "pmask": np.ones(2, bool), "atts": np.zeros(2), "amask": np.zeros(2, bool), "grid": np.zeros(2), "units": np.zeros(1), "umask": np.zeros(1, bool),
         "bank": np.zeros(2), "bmask": np.zeros(2, bool), "type_mask": np.zeros(2, bool), "ptr_mask": np.zeros(2, bool)}
    b = copy.deepcopy(a); b["players"][1, 0] = 1.0; d = FA.obs_diff_groups(a, b)
    check("obs_diff_groupes_localise", d["joueurs"] and not any(v for k, v in d.items() if k != "joueurs"), json.dumps(d))


def test_rerun_compare_helpers():
    a = {f"s{i}": {"seed": f"s{i}", "status": "politique_morte_avant_bifurcation" if i < 6 else "bifurcation", "decision": i, "snaphash": "h" + str(i)} for i in range(10)}
    b = copy.deepcopy(a)
    for i in (0, 1, 2): b[f"s{i}"]["status"] = "bifurcation"
    m = RR.mcnemar_paired(a, b, lambda r: r["status"] == RR.DEAD)
    check("rerun_mcnemar_apparie_comptes", (m["a_oui"], m["b_oui"], m["a_seul"], m["b_seul"]) == (6, 3, 3, 0) and abs(m["p_mcnemar_exact"] - 0.25) < 1e-9, json.dumps(m))
    same, rows = RR.seed_table(a, b); check("rerun_table_graines_identiques", same["snaphash"] == 7 and same["n"] == 10, json.dumps(same))
    bd = RR.boot_diff([1.0] * 10, [0.0] * 10); check("rerun_boot_diff", bd["diff"] == 1.0 and bd["ic95"] == [1.0, 1.0])
    check("rerun_prereg_amendement_present", "correctif" in RR.PREREG_RERUN_AMENDEMENT_1 and RR.PREREG_RERUN["version"] == 2)


def test_synthese():
    import types
    with tempfile.TemporaryDirectory() as td:
        def fake(path, mean, p):
            C = {k: {"moyenne": mean, "ic95": [mean - 0.01, mean + 0.01], "n_pos": 0, "n_neg": 20, "p_exact_bilateral": p} for k in RR.PRIMARY}
            json.dump({"contrastes": {"A_massive-B_weak": C}, "n_paires_valides": 20, "statuts": {}}, open(path, "w"))
        specs = []
        for j, (ck, carte, mean, p) in enumerate((("e07", "Europe", -0.05, 1e-6), ("e08", "NorthAmerica", -0.04, 1e-6), ("d3", "Europe", 0.01, 0.5))):
            f = os.path.join(td, f"a{j}.json"); fake(f, mean, p); specs.append(f"menace|{ck}|{carte}={f}")
        out = os.path.join(td, "s.json"); RR.cmd_synthese(types.SimpleNamespace(menace=specs, familles=[], q1=None, q1_stage="x", out=out)); s = json.load(open(out))
        check("synthese_holm_global_nombre_de_tests", s["n_tests_primaires"] == 9)
        g = s["generalisation"]["menace | A_massive-B_weak | value"]
        check("synthese_generalise_si_2_ckpts_et_2_cartes_meme_signe", g["etiquette"] == "GENERALISE" and g["rejets"] == 2, json.dumps(g))
        check("synthese_non_significatif_etiquete_observe", all(t["etiquette"].startswith("OBSERVE") for t in s["tests_primaires_holm_global"] if t["ckpt"] == "d3"))


def test_engine(ckpt):
    from ofsi.rl2 import env2_multi as EM
    from ofsi.rl2.neural_lab.pilot import load_model
    vals = {}
    for fix in (True, False):
        EM.NSTART_FIX = fix; ms = EM.MultiSession(2, max_steps=100)
        try:
            obs = ms.start({"map": "Europe", "bots": 20, "difficulty": "Medium", "overtime": True}, "nl-test-nstart-000")
            acts = []
            for i in range(2):
                o = obs[i]; j = int(np.flatnonzero(o["ptr_mask"][S.T["SPAWN"]])[i * 7]); acts.append([(S.T["SPAWN"], j, 0)])
            obs, _ = ms.step(acts); obs, _ = ms.step([[], []]); vals[fix] = (float(obs[0]["self"][19]), ms.views[0].n_start)
        finally: ms.close()
    EM.NSTART_FIX = True
    check("nstart_fix_entree_self19_dans_0_1", 0 < vals[True][0] <= 1.0 and vals[True][1] > 1, str(vals[True]))
    check("nstart_fix_0_reproduit_ancien_defaut", vals[False][0] > 1.5 and vals[False][1] == 1, str(vals[False]))
    if not ckpt: print("SKIP familles moteur (--ckpt absent)"); return
    m = load_model(ckpt)
    sp = F.load_spec(SC / "cible_faible_v2.json"); sp["setup"]["max_setup_decisions"] = 60; ok = False   # v2 (amendement 3) : la manipulation v1 par le neutre est inexecutable une fois la terre neutre epuisee
    for k in range(6):
        ex = FA.FamilyExecutor(sp, m)
        try:
            rec = ex.setup_instance(f"nl-test-cible-{k:03d}")
            if rec["status"] != "bifurcation": continue
            fid = ex.fidelity_check(); check("famille_cible_fidelite", fid["passe"], json.dumps(fid))
            check("famille_cible_self19_corrige", float(ex.obs[0]["self"][19]) <= 1.0, f"{float(ex.obs[0]['self'][19]):.3f}")
            sp["observe"]["follow_decisions"] = 3; sp["observe"]["rng_reps"] = 1; arms = ex.run_arms()
            W, Fo, Pi = arms["W_faible"], arms["F_fort"], arms["P_piege"]
            check("famille_cible_W_affaiblit_l_adversaire", W["adv_S1"]["troops"] < 0.5 * Fo["adv_S1"]["troops"], f"W {W['adv_S1']['troops']} F {Fo['adv_S1']['troops']}")
            check("famille_cible_P_meme_observation_que_W_a_S1", Pi["obs_hash"] == W["obs_hash"])
            # par_decision[0] est mesure AVANT que le rappel (emis a n = 0) agisse : on compare a n = 1
            check("famille_cible_P_rappel_rend_des_troupes", Pi["follow"][0]["par_decision"][1]["adv_troops"] > W["follow"][0]["par_decision"][1]["adv_troops"],
                  f"P {Pi['follow'][0]['par_decision'][1]['adv_troops']} W {W['follow'][0]['par_decision'][1]['adv_troops']}")
            check("famille_cible_meme_action_politique_en_S", W["policy_action_S"] == Fo["policy_action_S"] == Pi["policy_action_S"])
            sham = ex.reinject_sham("W_faible"); check("famille_cible_sham_identique", sham[0]["first_action"] == W["follow"][0]["first_action"] and sham[0]["milestones"] == W["follow"][0]["milestones"])
            ok = True
        finally: ex.close()
        if ok: break
    if not ok: check("famille_cible_bifurcation_atteinte_en_6_graines", False)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", action="store_true"); ap.add_argument("--ckpt", default=None); a = ap.parse_args()
    test_compare_probes(); test_families_dsl(); test_attack_third(); test_lo_ap_adv_and_obs_diff(); test_rerun_compare_helpers(); test_synthese()
    if a.engine: test_engine(a.ckpt)
    n_ok = sum(1 for _, v in RES if v); n_ko = sum(1 for _, v in RES if v is False)
    print(f"BILAN : {n_ok} PASS, {n_ko} FAIL"); sys.exit(1 if n_ko else 0)


if __name__ == "__main__":
    main()
