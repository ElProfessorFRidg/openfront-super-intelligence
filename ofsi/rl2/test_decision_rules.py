"""Tests de ofsi/rl2/decision_rules.py (STR-078, docs/PREREGISTRATION_IT2.md) et des outils de non-inferiorite ajoutes a power.py.
Fixtures SYNTHETIQUES uniquement (aucune partie jouee, aucun benchmark lu ni ecrit, dossiers temporaires) ; calculs numpy courts.
PYTHONPATH=. python -m pytest -q ofsi/rl2/test_decision_rules.py"""
import io, json, math, copy, contextlib, tempfile, pathlib
import numpy as np
import pytest

from ofsi.rl2 import decision_rules as DR
from ofsi.rl2 import power as P
from ofsi.rl2 import compare_big as CB

PR = DR.PREREG
A = PR["alpha_unilateral_famille"]


# ------------------------------------------------------------ fabrique de fixtures

def outcomes(groups):
    """groups = [(nombre, win_ref, win_cand, surv_ref, surv_cand)] -> 108 tuples (victoire => survie verifie)."""
    out = []
    for n, wr, wc, sr, sc in groups:
        assert (not wr or sr) and (not wc or sc), "une victoire implique la survie"
        out += [(wr, wc, sr, sc)] * n
    assert len(out) == 108, len(out)
    return out


def table(n11, n10, n01, n00, s_extra=(0, 0, 0)):
    """Bloc de 108 paires avec un tableau de victoires donne (cand = 2e) ; survie = victoire + s_extra = (les deux, cand seul, ref seul) survivants sans victoire."""
    both, co, ro = s_extra; rest = n00 - both - co - ro; assert rest >= 0
    return outcomes([(n11, 1, 1, 1, 1), (n10, 0, 1, 1, 1), (n01, 1, 0, 1, 1), (both, 0, 0, 1, 1), (co, 0, 0, 0, 1), (ro, 0, 0, 1, 0), (rest, 0, 0, 0, 0)])


def eval_json(arm, block, side_outcomes, side, errors=(), drop=(), agent=None, perf=None, engine="e" * 40, horizon=2500, seed0=None, mutate=None):
    """Sortie eval_big synthetique d'un bras (side = 0 ref, 1 cand dans les tuples d'outcomes)."""
    s0 = seed0 if seed0 is not None else PR["blocs_seed0"][block - 1]; parties = []
    for i, sp in enumerate(DR.block_specs(s0)):
        if i in drop: continue
        if i in errors: parties.append({"spec": sp, "error": "Traceback: synthetique"}); continue
        wr, wc, sr, sc = side_outcomes[i]; w, s = (wr, sr) if side == 0 else (wc, sc)
        parties.append({"spec": sp, "win": bool(w), "survit": bool(s), "end": "win" if w else ("loss_winner_other" if s else "dead"), "tick": 1000, "steps": 400,
                        "part_territoire": 0.5 if w else (0.2 if s else 0.0), "integrite": {"graine_moteur": sp["_seed"], "agent": agent or PR["agents"][arm]}})
    d = {"agent": agent or PR["agents"][arm], "horizon": horizon, "obs_profile": "v3", "spawnfeat": "share", "fracs": "fine",
         "code": {"git_head": "0" * 40, "git_dirty": False, "engine_commit": engine, "adapter_sha256": "a" * 64},
         "profil": {"perf": perf or {"OFSI_FAST": "1", "OFSI_MASKSTOP": "1", "OFSI_DECODE_SEED": "hash", "OFSI_TICKS": "1"}}, "parties": parties}
    if mutate: mutate(d)
    return d


def arms_from(ref, cand, blocks_outcomes, **kw):
    """{ref: [blocs], cand: [blocs]} a partir d'une liste d'outcomes par bloc."""
    kref = {k[4:]: v for k, v in kw.items() if k.startswith("ref_")}; kc = {k[5:]: v for k, v in kw.items() if k.startswith("cand_")}
    return {ref: [eval_json(ref, j + 1, o, 0, **kref) for j, o in enumerate(blocks_outcomes)],
            cand: [eval_json(cand, j + 1, o, 1, **kc) for j, o in enumerate(blocks_outcomes)]}


def hyp(res, hid): return next(h for h in res["hypotheses"] if h["id"] == hid)


# ------------------------------------------------------------ outils statistiques (power.py, additifs)

def test_bornes_obf_valeurs_publiees():
    c = P.gs_bounds_normal((1 / 3, 2 / 3, 1.0), 0.025, "obf")
    assert abs(c[0] - 3.7103) < 2e-3 and abs(c[1] - 2.5114) < 2e-3 and abs(c[2] - 1.9930) < 2e-3


def test_bornes_normales_simulation():
    """Taux de rejet H0 du plan normal sequentiel (Brownien simule) ~= alpha ; graine fixe, 400 000 trajectoires (< 1 s)."""
    rng = np.random.default_rng(7); t = np.array([1 / 3, 2 / 3, 1.0]); c = P.gs_bounds_normal(tuple(t), 0.025, "obf")
    inc = rng.standard_normal((400000, 3)) * np.sqrt(np.diff(np.r_[0, t])); Z = np.cumsum(inc, 1) / np.sqrt(t)
    rate = float((Z >= np.array(c)).any(1).mean()); assert abs(rate - 0.025) < 4 * math.sqrt(0.025 * 0.975 / 400000) + 5e-4


def test_tango_egal_mcnemar_a_marge_nulle():
    for b, c in ((30, 20), (5, 9), (0, 7), (12, 12)):
        z = float(P.tango_z(b, c, 108, 0.0)); assert abs(z - (b - c) / math.sqrt(b + c)) < 1e-12


def test_tango_monotone_et_ic_coherent():
    for b, c, n in ((20, 25, 108), (40, 30, 216), (3, 0, 108)):
        z = [float(P.tango_z(b, c, n, d)) for d in np.linspace(-0.5, 0.5, 101)]
        assert all(x >= y - 1e-12 for x, y in zip(z, z[1:]))          # decroissant en delta0
        lo, hi = P.score_rci(b, c, n, 2.5); assert lo <= (b - c) / n <= hi
        assert abs(float(P.tango_z(b, c, n, lo)) - 2.5) < 1e-6        # dualite test / IC


def test_ni_fixe_exact_vs_enumeration_directe():
    n, m, d, g = 60, 0.13, 0.4, 0.0; p10, p01 = (d + g) / 2, (d - g) / 2; tot = 0.0
    for b in range(n + 1):
        for c in range(n + 1 - b):
            pr = math.comb(n, b) * math.comb(n - b, c) * p10 ** b * p01 ** c * (1 - d) ** (n - b - c)
            if float(P.tango_z(b, c, n, -m)) >= 1.959963984540054: tot += pr
    assert abs(P.ni_fixed_power(n, m, d, g, 0.025) - tot) < 1e-10


def test_ni_sequentiel_exact_vs_simulation():
    looks, m, d, g, lev = [108, 216, 324], 0.13, 0.42, 0.0, 0.00625
    r = P.ni_sequential(looks, m, d, g, lev, "obf", (2,)); cs = P.gs_bounds_normal((1 / 3, 2 / 3, 1.0), lev, "obf")
    rng = np.random.default_rng(11); S = 20000; p = [(d + g) / 2, (d - g) / 2, 1 - d]
    inc = np.stack([rng.multinomial(108, p, size=S) for _ in range(3)], 1); cum = np.cumsum(inc, 1)
    alive = np.ones(S, bool); rej = 0
    for j, n in enumerate(looks):
        b, c = cum[:, j, 0], cum[:, j, 1]; R = alive & (P.tango_z(b, c, n, -m) >= cs[j]); rej += R.sum(); alive &= ~R
        if j + 1 == 2: alive &= ~((b - c) / n <= -m)
    assert abs(rej / S - r["puissance"]) < 4 * math.sqrt(r["puissance"] * (1 - r["puissance"]) / S)


def test_calibration_taille_exacte_bornee():
    """Avec les facteurs pre-enregistres, la taille EXACTE a la frontiere ne depasse le niveau de Holm pour aucune discordance (grille de controle decalee)."""
    assert PR["ni_calibration"]["facteurs"], "facteurs de calibration absents"
    grid = [[0.13, 0.155, 0.215, 0.305, 0.375, 0.42, 0.455, 0.505, 0.555, 0.625, 0.705, 0.785, 0.865, 0.925, 0.975, 1.0]]
    for k in (4, 3, 2, 1):
        L = A / k; s, d = DR.ni_size_max(DR.ni_nominal(L, PR), PR, grid); assert s <= L + 1e-12, (k, s, d)


def test_marge_reproductible():
    assert DR.choose_margin() == PR["marge_ni_victoire"]


def test_specs_identiques_eval_big():
    from ofsi.rl2.eval_big import specs
    s = PR["suite"]
    for s0 in PR["blocs_seed0"]: assert DR.block_specs(s0) == specs(s["maps"], s["bots"], s["difficulties"], s["games"], s0)


def test_monotonie_en_niveau():
    """Condition de Maurer-Bretz : un rejet a un niveau reste un rejet a tout niveau superieur (NI et SUP, grille de tableaux)."""
    levs = [A / 4, A / 3, A / 2, A]
    for b in range(0, 70, 7):
        for c in range(0, 70, 9):
            st = [{"n": 108, "w": [20, b // 3, c // 3, 0], "s": [0, 0, 0, 0]}, {"n": 216, "w": [40, 2 * b // 3, 2 * c // 3, 0], "s": [0, 0, 0, 0]}, {"n": 324, "w": [60, b, c, 0], "s": [0, 0, 0, 0]}]
            for f in (DR.ni_reject, DR.sup_reject):
                r = [f(st, L, PR) is not None for L in levs]; assert r == sorted(r), (f.__name__, b, c, r)


# ------------------------------------------------------------ verdicts sur fixtures synthetiques

def test_meme_score_ic_large_continuer_puis_non_concluant():
    """Meme nombre de victoires (50/108) mais 50 discordances : regard 1 -> CONTINUER (IC repete large, contient 0), jamais « egalite »."""
    o = table(25, 25, 25, 33)
    r = DR.family(arms_from("v5", "it2", [o]), 1); h = hyp(r, "H1")
    assert h["verdict"] == "CONTINUER" and h["victoire"]["diff"] == 0
    lo, hi = h["test"]["ic_repete_diff_victoire"]; assert lo < -0.2 and hi > 0.2
    assert hyp(r, "H2")["verdict"] == "EN_ATTENTE" and h["test"]["niveau_unilateral_holm"] == pytest.approx(A / 4)
    # meme score mais discordance tres forte (90 %) sur 324 paires : non-inferiorite NON etablie a la fin du plan
    o2 = table(4, 49, 49, 6)
    r3 = DR.family(arms_from("v5", "it2", [o2, o2, o2]), 3); h3 = hyp(r3, "H1")
    assert h3["verdict"] == "NON_CONCLUANT" and "PAS une egalite" in h3["motif"]


def test_meme_score_discordance_moderee_ni_en_fin_de_plan():
    """Meme score, 46 % de discordance : NI (marge 13 pts) etablie seulement au regard 3 ; c'est une NI a 13 pts, pas une parite."""
    o = table(25, 25, 25, 33, s_extra=(30, 0, 0))
    v = [DR.family(arms_from("v5", "it2", [o] * j), j) for j in (1, 2, 3)]
    assert [hyp(x, "H1")["verdict"] for x in v] == ["CONTINUER", "CONTINUER", "SUCCES"]
    assert "82 M" in hyp(v[2], "H1")["motif"]


def test_gain_survie_et_regression_victoire_negatif():
    """Le candidat survit beaucoup plus (30 contre 2) mais gagne beaucoup moins (3 contre 30) : NEGATIF ; la survie ne compense pas."""
    o = outcomes([(20, 1, 1, 1, 1), (3, 0, 1, 1, 1), (30, 1, 0, 1, 1), (2, 0, 0, 1, 0), (30, 0, 0, 0, 1), (23, 0, 0, 0, 0)])
    r = DR.family(arms_from("v5", "it2", [o]), 1); h = hyp(r, "H1")
    assert h["survie"]["diff"] > 0.2 and h["verdict"] == "NEGATIF" and "regression" in h["motif"]


def test_garde_fou_survie_veto():
    """Victoires identiques (NI etablie au regard 2) mais survie en regression significative -> NEGATIF (garde-fou) ; perte ponctuelle > 10 pts non significative -> NON_CONCLUANT."""
    o = outcomes([(40, 1, 1, 1, 1), (20, 0, 0, 1, 0), (48, 0, 0, 0, 0)])
    h = hyp(DR.family(arms_from("v5", "it2", [o, o]), 2), "H1")
    assert h["verdict"] == "NEGATIF" and "garde-fou" in h["motif"] and h["garde_fou_survie"]["regression_significative"] is True
    o2 = outcomes([(40, 1, 1, 1, 1), (18, 0, 0, 0, 1), (29, 0, 0, 1, 0), (21, 0, 0, 0, 0)])        # survie : cand-seul 18, ref-seul 29 par bloc (-10,2 pts)
    h2 = hyp(DR.family(arms_from("v5", "it2", [o2, o2]), 2), "H1")
    g = h2["garde_fou_survie"]
    assert g["regression_significative"] is False and g["diff_survie"] < -0.10 and h2["verdict"] == "NON_CONCLUANT" and "garde-fou" in h2["motif"]


def test_p_non_significatif_sup_non_concluant():
    """it2 vs e08 : 36 contre 27 discordances sur 324 paires (p brut ~0,31) -> NON_CONCLUANT a la fin du plan, pas une egalite."""
    o = table(30, 12, 9, 57)
    r = DR.family(arms_from("e08", "it2", [o, o, o]), 3); h = hyp(r, "H3")
    assert h["victoire"]["p_mcnemar_brut"] > 0.05 and h["verdict"] == "NON_CONCLUANT" and "PAS une egalite" in h["motif"]
    r2 = DR.family(arms_from("e08", "it2", [o, o]), 2); assert hyp(r2, "H3")["verdict"] == "CONTINUER"       # b > c : pas de futilite au regard 2


def test_futilite_sup_regard_2():
    o = table(30, 9, 12, 57)
    h = hyp(DR.family(arms_from("e08", "it2", [o, o]), 2), "H3"); assert h["verdict"] == "NON_CONCLUANT" and "futilite" in h["motif"]


def test_v5_change_de_score_entre_blocs():
    """v5 gagne 70/108 sur le bloc 75 M et 30/108 sur 76 M : le verdict ne depend que des paires (meme b, c => meme verdict) ; aucun seuil absolu (93/108)."""
    hi = table(60, 10, 10, 28); lo = table(20, 10, 10, 68); mid = table(40, 10, 10, 48)
    r_var = DR.family(arms_from("v5", "it2", [hi, lo]), 2); r_cst = DR.family(arms_from("v5", "it2", [mid, mid]), 2)
    hv, hc = hyp(r_var, "H1"), hyp(r_cst, "H1")
    assert [b["victoires_ref"] for b in hv["par_bloc"]] == [70, 30]
    assert hv["verdict"] == hc["verdict"] == "SUCCES" and hv["test"]["z_tango"] == pytest.approx(hc["test"]["z_tango"])
    assert "93" not in json.dumps(PR)


def test_crash_et_partie_manquante():
    base = [table(40, 10, 10, 48)] * 2
    ok = hyp(DR.family(arms_from("v5", "it2", base, cand_errors={0, 1}), 2), "H1")            # 2 crashs par bloc = 4 paires <= floor(0,02 x 216) = 4
    assert ok["verdict"] == "SUCCES" and ok["crash"]["cand"] == 4 and len(ok["crash"]["paires_exclues"]) == 4 and ok["victoire"]["n"] == 212
    bad = hyp(DR.family(arms_from("v5", "it2", base, cand_errors={0, 1, 2}), 2), "H1")           # 6 paires > 4
    assert bad["verdict"] == "NON_CONCLUANT" and "robustesse" in bad["motif"]
    with pytest.raises(DR.Refus, match="MANQUANTE"):
        DR.family(arms_from("v5", "it2", base, cand_drop={7}), 2)
    with pytest.raises(DR.Refus, match="manquants"):
        a = arms_from("v5", "it2", base); a["it2"] = a["it2"][:1]; DR.family(a, 2)       # bloc 76 M absent : regard 2 non atteint


def test_sensibilite_crash_defaite():
    """it2 vs e08 : superiorite juste etablie (10 contre 2 discordances par bloc) ; it2 plante sur 2 paires par bloc que les DEUX gagnaient (4 paires <= seuil).
    Analyse principale (paires exclues) : rejet ; sensibilite (crash = defaite d'it2 -> 2 ref-seul de plus par bloc) : plus de rejet -> NON_CONCLUANT (robustesse)."""
    o = table(40, 10, 2, 56)
    base = hyp(DR.family(arms_from("e08", "it2", [o, o]), 2), "H3"); assert base["verdict"] == "SUCCES"
    h = hyp(DR.family(arms_from("e08", "it2", [o, o], cand_errors={0, 1}), 2), "H3")
    assert h["robustesse"]["paires_crash"] == 4 and h["robustesse"]["sensibilite_crash_defaite_rejette"] is False
    assert h["verdict"] == "NON_CONCLUANT" and "crash = defaite" in h["motif"]


def test_graines_non_appariees_refus():
    o = table(40, 10, 10, 48)
    a = {"v5": [eval_json("v5", 1, o, 0)], "it2": [eval_json("it2", 2, o, 1)]}
    with pytest.raises(DR.Refus): DR.family(a, 1)
    def mut(d): d["parties"][5]["spec"] = dict(d["parties"][5]["spec"], map="World")
    with pytest.raises(DR.Refus, match="differente du plan"): DR.family({"v5": [eval_json("v5", 1, o, 0)], "it2": [eval_json("it2", 1, o, 1, mutate=mut)]}, 1)
    def dup(d): d["parties"].append(copy.deepcopy(d["parties"][0]))
    with pytest.raises(DR.Refus, match="deux fois"): DR.family({"v5": [eval_json("v5", 1, o, 0)], "it2": [eval_json("it2", 1, o, 1, mutate=dup)]}, 1)


def test_extension_post_hoc_refus():
    o = table(40, 10, 10, 48)
    with pytest.raises(DR.Refus, match="hors plan"): DR.family(arms_from("v5", "it2", [o] * 3), 4)
    a = arms_from("v5", "it2", [o]); a["v5"].append(eval_json("v5", 1, o, 0, seed0=78000000)); a["it2"].append(eval_json("it2", 1, o, 1, seed0=78000000))
    with pytest.raises(DR.Refus, match="HORS PLAN"): DR.family(a, 2)
    with pytest.raises(DR.Refus, match="exactement les blocs"): DR.family(arms_from("v5", "it2", [o] * 3), 2)


def test_seuils_modifies_apres_resultat_refus_de_succes():
    o = table(40, 10, 10, 48)
    pr = copy.deepcopy(PR); pr["marge_ni_victoire"] = 0.20
    r = DR.family(arms_from("v5", "it2", [o, o]), 2, prereg=pr); h = hyp(r, "H1")
    assert r["confirmatoire"] is False and h["verdict"] != "SUCCES" and any("NON PRE-ENREGISTRES" in w for w in r["avertissements"])


def test_identite_refus():
    o = table(40, 10, 10, 48)
    with pytest.raises(DR.Refus, match="OFSI_DECODE_SEED"):
        DR.family(arms_from("v5", "it2", [o], cand_perf={"OFSI_MASKSTOP": "1", "OFSI_DECODE_SEED": "game"}), 1)
    with pytest.raises(DR.Refus, match="engine_commit"): DR.family(arms_from("v5", "it2", [o], cand_engine="f" * 40), 1)
    with pytest.raises(DR.Refus, match="horizon"): DR.family(arms_from("v5", "it2", [o], cand_horizon=1000), 1)
    with pytest.raises(DR.Refus, match="agent"): DR.family(arms_from("v5", "it2", [o], cand_agent="spawngreedy:autre.pt"), 1)
    with pytest.raises(DR.Refus, match="non pre-enregistres"): DR.family({"v5": [eval_json("v5", 1, o, 0)], "it3": [eval_json("v5", 1, o, 1)]}, 1)


def test_holm_sequentiel_recyclage():
    """H1 tres net (rejet a alpha/4) libere de l'alpha : H3, rejete seulement a un niveau superieur, devient SUCCES grace au recyclage ; seul (alpha/4) il ne l'est pas."""
    strong = table(40, 10, 10, 48)                     # (v5, it2) : NI tres nette au regard 2 (cf. test_v5_change_de_score_entre_blocs)
    found = None
    for c in range(0, 25):                             # (b, c) par bloc : SUP rejete au niveau alpha/3 mais PAS alpha/4 au regard 2
        for b in range(c, 50):
            st = [{"n": 108 * j, "w": [0, b * j, c * j, (108 - b - c) * j], "s": [0] * 4} for j in (1, 2)]
            if DR.sup_reject(st, A / 4, PR) is None and DR.sup_reject(st, A / 3, PR) is not None: found = (b, c); break
        if found: break
    assert found is not None
    b, c = found
    w_it2 = [o[1] for o in strong]; win_idx = [i for i, w in enumerate(w_it2) if w]; lose_idx = [i for i, w in enumerate(w_it2) if not w]
    assert len(win_idx) >= b and len(lose_idx) >= c
    e08_win = set(win_idx[b:]) | set(lose_idx[:c])     # e08 perd b parties gagnees par it2, gagne c parties perdues par it2
    pair = [(i in e08_win, w_it2[i], i in e08_win, strong[i][3]) for i in range(108)]          # survie d'e08 = victoire (aucune regression de survie d'it2)
    arms = {"v5": [eval_json("v5", j, strong, 0) for j in (1, 2)], "it2": [eval_json("it2", j, strong, 1) for j in (1, 2)],
            "e08": [eval_json("e08", j, pair, 0) for j in (1, 2)]}
    r = DR.family(arms, 2); h1, h3 = hyp(r, "H1"), hyp(r, "H3")
    assert (h3["victoire"]["cand_seul"], h3["victoire"]["ref_seul"]) == (2 * b, 2 * c)
    assert h1["verdict"] == "SUCCES" and h1["test"]["niveau_unilateral_holm"] == pytest.approx(A / 4)
    assert h3["verdict"] == "SUCCES" and h3["test"]["niveau_unilateral_holm"] == pytest.approx(A / 3)          # alpha de H1 recycle (H2, H4 en attente gardent le leur)
    r_alone = DR.family({"e08": arms["e08"], "it2": arms["it2"]}, 2)
    assert hyp(r_alone, "H3")["verdict"] == "CONTINUER"                                                      # sans H1 rejetee : niveau alpha/4, pas de rejet


def test_descriptif_et_en_attente():
    o = table(40, 10, 10, 48)
    r = DR.family(arms_from("it2", "it2b", [o]), 1)
    assert hyp(r, "D1")["verdict"] == "DESCRIPTIF" and all(hyp(r, h)["verdict"] == "EN_ATTENTE" for h in ("H1", "H2", "H3", "H4"))


def test_cli_et_compare_big_non_invasif():
    o = table(40, 10, 10, 48); d = pathlib.Path(tempfile.mkdtemp())
    a = arms_from("v5", "it2", [o]); fr, fc = d / "ref.json", d / "cand.json"
    json.dump(a["v5"][0], open(fr, "w")); json.dump(a["it2"][0], open(fc, "w"))
    with contextlib.redirect_stdout(io.StringIO()) as out0: CB.main([str(fr), str(fc)])
    with contextlib.redirect_stdout(io.StringIO()) as out1: CB.main([str(fr), str(fc), "--decision-rules", "it2_vs_v5"])
    s0, s1 = out0.getvalue(), out1.getvalue()
    assert "REGLES DE DECISION" not in s0 and s1.startswith(s0) and "H1 it2_vs_v5" in s1 and "H2" not in s1[len(s0):]
    fbad = d / "bad.json"; json.dump(eval_json("it2", 1, o, 1, perf={"OFSI_MASKSTOP": "1", "OFSI_DECODE_SEED": "game"}), open(fbad, "w"))
    with contextlib.redirect_stdout(io.StringIO()) as out2:
        with pytest.raises(SystemExit) as e: CB.main([str(fr), str(fbad), "--decision-rules", "it2_vs_v5"])
    assert e.value.code == 7 and "REFUS" in out2.getvalue() and "victoire: ref" in out2.getvalue()      # sortie habituelle d'abord, puis le refus
    with contextlib.redirect_stdout(io.StringIO()) as out3: rc = DR.main(["--look", "1", "--arm", f"v5={fr}", "--arm", f"it2={fbad}"])
    assert rc == 7 and "REFUS" in out3.getvalue()
    with contextlib.redirect_stdout(io.StringIO()) as out4: rc = DR.main(["--look", "1", "--arm", f"v5={fr}", "--arm", f"it2={fc}", "--json"])
    assert rc == 0 and json.loads(out4.getvalue())["prereg_sha256"] == DR.PREREG_SHA256
