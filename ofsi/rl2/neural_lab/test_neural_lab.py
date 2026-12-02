"""Tests PASS/FAIL du Neural Lab. Hors moteur (rapides) par defaut ; `--engine` ajoute les tests du Scenario Forge sur le moteur officiel (snapshot/restore, adversaire pilote).
Usage : OFSI_OBS=v3 OFSI_FRACS=fine OFSI_SPAWNFEAT=share nice -n 19 python ofsi/rl2/neural_lab/test_neural_lab.py [--ckpt CKPT] [--val DIR] [--engine]
Sans --ckpt : reseau aleatoire (graine 0). Sans --val ou si le dossier est absent : etats tires d'une petite partie moteur (--engine) ou tests de donnees sautes (SKIP, jamais PASS)."""
import sys, os, pathlib, argparse, json, copy, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np
import torch
torch.set_num_threads(1)
from ofsi.rl2 import space as S, model as Mo, ckpt as C
from ofsi.rl2.neural_lab import hooks as H, heads as HD, data as DA, jacobian as JL, forge as F, patching as P, probes as PR

RES = []


def check(name, cond, extra=""):
    RES.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (" | " + extra if extra else ""), flush=True)


def skip(name, why): RES.append((name, None)); print(f"SKIP {name} | {why}", flush=True)


def outs_equal(a, b):
    return all(torch.equal(a[k], b[k]) for k in ("types", "ptrs", "params", "logp", "entropy", "value", "type_probs0", "param_logits", "ptr_scores"))


def test_model(m, o):
    B = o["self"].shape[0]
    # 1. identite hooks OFF/ON (sorties ET etat RNG), sous inference_mode puis no_grad, PACKENC actif
    for ctxname, ctxf in (("inference_mode", torch.inference_mode), ("no_grad", torch.no_grad)):
        torch.manual_seed(123)
        with ctxf(): a = m.act(o)
        ra = torch.get_rng_state()
        torch.manual_seed(123)
        with ctxf(), H.Recorder(m, capture=("emb", "L0", "L1", "L2", "L3", "final", "value", "type_logits", "q", "param_logits", "bank_k"), obs=o, decompose=True) as rec: b = m.act(o)
        rb = torch.get_rng_state()
        check(f"hooks_identite_sorties_{ctxname}", outs_equal(a, b)); check(f"hooks_identite_rng_{ctxname}", torch.equal(ra, rb))
        check(f"hooks_sites_captures_{ctxname}", all(k in rec.acts for k in ("emb", "L0", "L3", "final", "value", "type_logits")) and len(rec.acts["type_logits"]) == S.M_SUB, f"{len(rec.acts.get('type_logits', []))} appels type_head")
        err = max(rec.recon_err) if rec.recon_err else 1e9
        check(f"decomposition_attn_mlp_reconstruit_{ctxname}", err < 1e-4, f"erreur max {err:.2e}")
        with ctxf(): ctx_ref, _, _ = m.encode(o)
        ctx_hook = rec.acts["final"][0][:, 0]
        check(f"ctx_egal_final_self_{ctxname}", torch.equal(ctx_hook, ctx_ref.float()) and rec.acts["final"][0].shape[1] == len(rec.roles), f"{rec.acts['final'][0].shape[1]} jetons, {len(rec.roles)} roles")
    # 1b. fait documente : un hook pose directement sur une couche desactive le chemin fusionne (raison du remplacement de boucle dans hooks.Recorder)
    torch.manual_seed(5)
    with torch.inference_mode(): a = m.act(o)
    hd = m.enc.layers[0].register_forward_hook(lambda *x: None); torch.manual_seed(5)
    try:
        with torch.inference_mode(): b = m.act(o)
    finally: hd.remove()
    print(f"INFO hook_direct_sur_couche_change_les_sorties={not outs_equal(a, b)} (ecart valeur max {float((a['value'] - b['value']).abs().max()):.2e})", flush=True)
    # 2. sham : edition identite a tous les sites -> sorties identiques
    torch.manual_seed(7)
    with torch.no_grad(): a = m.act(o)
    torch.manual_seed(7)
    with torch.no_grad(), H.Recorder(m, capture=(), edits={**{f"L{i}": H.identity_edit() for i in range(4)}, "emb": H.identity_edit(), "final": H.identity_edit()}, obs=o): b = m.act(o)
    check("edition_sham_identite", outs_equal(a, b))
    # 3. decodeur k=0 recalcule == act (type_probs0, value, ptr_scores[:,0])
    with torch.no_grad():
        r = HD.run(m, o); torch.manual_seed(1); a = m.act(o)
    check("heads_type_probs0_identique", torch.allclose(r["lp_type"].exp(), a["type_probs0"], atol=1e-6), f"ecart {float((r['lp_type'].exp() - a['type_probs0']).abs().max()):.2e}")
    check("heads_valeur_identique", torch.allclose(r["value"], a["value"], atol=1e-6))
    # fraction teacher-forced : actions forcees (type ATTACK_NEUTRAL si legal), comparer param_logits[:,0]
    legal = o["type_mask"][:, S.T["ATTACK_NEUTRAL"]]
    if legal.any():
        idx = torch.nonzero(legal).flatten(); oo = {k: v[idx] for k, v in o.items()}
        acts = {"types": torch.full((len(idx), S.M_SUB), S.T["STOP"]), "ptrs": torch.zeros(len(idx), S.M_SUB, dtype=torch.long), "params": torch.zeros(len(idx), S.M_SUB, dtype=torch.long)}
        acts["types"][:, 0] = S.T["ATTACK_NEUTRAL"]
        with torch.no_grad(): a2 = m.act(oo, actions=acts); r2 = HD.run(m, oo)
        check("heads_fraction_attack_neutral_identique", torch.allclose(torch.log_softmax(a2["param_logits"][:, 0], -1), r2["frac_ATTACK_NEUTRAL"][0], atol=1e-5), f"n={len(idx)}")
    else: skip("heads_fraction_attack_neutral_identique", "ATTACK_NEUTRAL illegal dans tous les etats de test")
    # 4. patch du jeton self a la sortie de la DERNIERE couche == remplacement de ctx (avant out_norm : on compare sorties de decodeur)
    if B >= 2:
        o0 = {k: v[:1] for k, v in o.items()}; o1 = {k: v[1:2] for k, v in o.items()}
        with torch.no_grad(), H.Recorder(m, capture=("L3", "final"), obs=o1) as rec1: r1 = HD.run(m, o1)
        with torch.no_grad(), H.Recorder(m, capture=("L3",), edits={"L3": H.set_token(("self", 0), rec1.acts["L3"][0][:, 0])}, obs=o0): rp = HD.run(m, o0)
        check("patch_self_derniere_couche_transporte_ctx", torch.allclose(rp["ctx"], r1["ctx"], atol=1e-5) and torch.allclose(rp["value"], r1["value"], atol=1e-5))
        # disposition : nombre de jetons de la capture == layout()
        check("layout_coherent_packenc", rec1.acts["L3"][0].shape[1] == len(rec1.roles), f"{rec1.acts['L3'][0].shape[1]} vs {len(rec1.roles)}")
    # 5. differences finies de la lentille jacobienne (float64)
    fd = JL.finite_difference_check(m, {k: v[:3] for k, v in o.items()}, layers=(0, 2), n_dirs=3, seed=0)
    check("jacobien_differences_finies", fd["max_rel_err"] < 1e-3, f"erreur relative max {fd['max_rel_err']:.2e} (n={fd['n']})")
    # 6. sondes : labels permutes ne doivent pas etre decodables (controle du pipeline), signal plante doit l'etre
    rng = np.random.default_rng(0); X = rng.normal(size=(400, 16)); g = np.repeat(np.arange(40), 10); y = (X[:, 0] + 0.3 * rng.normal(size=400) > 0).astype(int)
    rp = PR.probe_binary(X, y, g, seed=0); rperm = PR.probe_binary(X, rng.permutation(y), g, seed=0)
    check("sonde_signal_plante_detecte", rp["auc"] > 0.9, f"AUC {rp['auc']:.3f}"); check("sonde_labels_permutes_au_hasard", abs(rperm["auc"] - 0.5) < 0.1, f"AUC {rperm['auc']:.3f}")


def test_dsl():
    spec = F.load_spec(F.DEFAULT_SPEC)
    check("dsl_spec_pilote_valide", F.validate(spec) == [], str(F.validate(spec)))
    bad = copy.deepcopy(spec); bad["arms"]["A_massive"][0]["fraction"] = 1.5
    check("dsl_refuse_fraction_hors_bornes", any("fraction" in e for e in F.validate(bad)))
    bad = copy.deepcopy(spec); bad["arms"]["A_massive"][0]["intent"] = "teleport"
    check("dsl_refuse_intent_inconnu", any("intent" in e for e in F.validate(bad)))
    bad = copy.deepcopy(spec); bad["agents"]["adversary"]["slot"] = 0
    check("dsl_refuse_adversaire_sur_slot_politique", any("slot" in e for e in F.validate(bad)))
    bad = copy.deepcopy(spec); bad["dsl_version"] = 99
    check("dsl_refuse_version_inconnue", any("version" in e for e in F.validate(bad)))
    bad = copy.deepcopy(spec); bad["arms"]["A_massive"][0]["agent"] = 0
    check("dsl_refuse_script_impose_a_la_politique", any("politique" in e for e in F.validate(bad)))


def test_engine(m):
    spec = F.load_spec(F.DEFAULT_SPEC); spec = copy.deepcopy(spec); spec["setup"]["max_setup_decisions"] = 150;spec["observe"]["follow_decisions"] = 3
    ex = F.Executor(spec, m, ckpt_sha="test")
    try:
        inst = ex.setup_instance(spec["seeds"]["prefix"] + "test-0")
        if inst.get("status") != "bifurcation":
            skip("forge_bifurcation_atteinte", f"statut {inst.get('status')}"); return
        check("forge_bifurcation_atteinte", True, f"decision {inst['decision']}")
        fid = ex.fidelity_check()
        check("forge_restore_snaphash_identique", fid["snaphash_identique"]); check("forge_restore_obs_identique", fid["obs_identique"])
        check("forge_determinisme_deux_branches_identiques", fid["determinisme_branches"], json.dumps({k: v for k, v in fid.items() if k != "details"})[:300])
        arms = ex.run_arms()
        a, b = arms["A_massive"], arms["B_weak"]
        check("forge_meme_action_politique_au_point_de_bifurcation", a["policy_action_S"] == b["policy_action_S"])
        check("forge_attaque_adversaire_executee_bras_A", a["assert"]["adv_attack_seen"], json.dumps(a["assert"]))
        check("forge_bras_C_sans_attaque", not arms["C_none"]["assert"]["adv_attack_seen"], json.dumps(arms["C_none"]["assert"]))
        sham = ex.reinject("B_weak", {"L3": H.identity_edit(), "emb": H.identity_edit()})
        check("forge_reinjection_sham_identique_au_naturel", sham == b["follow"], f"{sham[0]['first_action']} vs {b['follow'][0]['first_action']}")
        check("forge_politique_ne_recoit_pas_info_cachee", set(a["obs_keys"]) == set(b["obs_keys"]) and "adversary_script" not in a["obs_keys"])
    finally: ex.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ckpt"); ap.add_argument("--val", default="/home/user/openfront-super-intelligence/data/val_common_v3"); ap.add_argument("--engine", action="store_true"); ap.add_argument("--n", type=int, default=6)
    a = ap.parse_args()
    if a.ckpt: m = C.build_model(C.load(a.ckpt, "cpu"), "cpu").eval()
    else: torch.manual_seed(0); m = Mo.PolicyV2().eval()
    for p in m.parameters(): p.requires_grad_(False)
    o = None
    if a.val and os.path.isdir(a.val):
        D = DA.load_shards(os.path.join(a.val, "shard_*.npz")); tm = DA.type_masks(D); keep = np.flatnonzero(~tm[:, S.T["SPAWN"]])
        idx = np.sort(np.random.default_rng(0).choice(keep, a.n, replace=False)); o = DA.batch(D, idx)
    if o is not None: test_model(m, o)
    else: skip("tests_modele", "aucun etat disponible (--val absent)")
    test_dsl()
    if a.engine: test_engine(m)
    n_pass = sum(1 for _, r in RES if r is True); n_fail = sum(1 for _, r in RES if r is False); n_skip = sum(1 for _, r in RES if r is None)
    print(f"BILAN : {n_pass} PASS, {n_fail} FAIL, {n_skip} SKIP")
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
