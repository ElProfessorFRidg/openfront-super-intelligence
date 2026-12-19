"""Tests de ofsi/rl2/power.py (STR-062/070) : controle des faux positifs, puissance empirique vs calculee, coherence avec compare_big.py, cas limites.
Simulations numpy COURTES (graine fixe) : aucun benchmark de jeu, aucune donnee du projet lue ou ecrite (dossiers temporaires uniquement)."""
import io, json, math, tempfile, pathlib, contextlib
import numpy as np
import pytest

from ofsi.rl2 import power as P
from ofsi.rl2 import compare_big as CB

ALPHA = 0.05


def _ptable(nmax):
    """p exact (compare_big.mc) pour tous les (b, c), b + c <= nmax : table de consultation pour les simulations."""
    T = np.ones((nmax + 1, nmax + 1))
    for b in range(nmax + 1):
        for c in range(nmax + 1 - b): T[b, c] = CB.mc(b, c)
    return T


# ------------------------------------------------------------ coherence avec compare_big

def test_pvalue_identique_compare_big():
    for b in range(0, 61):
        for c in range(0, 61): assert P.mcnemar_exact_p(b, c) == CB.mc(b, c)


def test_crit_table_exacte_vs_entiers():
    k = P.crit_table(300, ALPHA)
    for D in range(1, 301):
        ent = max([kk for kk in range(D // 2 + 1) if CB.mc(kk, D - kk) <= ALPHA], default=-1)
        assert k[D] == ent, D


def test_rejet_exact_vs_enumeration_directe():
    """Puissance par la table conditionnelle == enumeration multinomiale directe (b, c) avec la p-value de compare_big."""
    n, g, d = 40, 0.15, 0.4; p10, p01 = (d + g) / 2, (d - g) / 2; tot2 = totc = 0.0
    for b in range(n + 1):
        for c in range(n + 1 - b):
            pr = math.comb(n, b) * math.comb(n - b, c) * p10 ** b * p01 ** c * (1 - d) ** (n - b - c)
            if CB.mc(b, c) <= ALPHA: tot2 += pr; totc += pr if b > c else 0.0
    assert abs(P.power(n, g, d, ALPHA, "two") - tot2) < 1e-12 and abs(P.power(n, g, d, ALPHA, "cand") - totc) < 1e-12


# ------------------------------------------------------------ faux positifs (agents reellement egaux)

def test_faux_positifs_agents_egaux_simulation():
    """Deux agents IDENTIQUES en loi : difficulte de graine s ~ Beta(2, 3), chacun gagne independamment avec proba s. Taux de rejet ~<= alpha."""
    rng = np.random.default_rng(12345); n, S = 120, 20000; T = _ptable(n)
    s = rng.beta(2, 3, size=(S, n)); wr = rng.random((S, n)) < s; wc = rng.random((S, n)) < s
    b = (wc & ~wr).sum(1); c = (wr & ~wc).sum(1); rate = float((T[b, c] <= ALPHA).mean())
    se = math.sqrt(ALPHA * (1 - ALPHA) / S)
    assert rate <= ALPHA + 3 * se                       # test exact : conservateur
    d = float(((wc != wr).mean()))                      # discordance realisee ; le calcul exact a gain nul doit coller a la simulation
    assert abs(rate - P.power(n, 0.0, d, ALPHA, "two")) < 4 * se + 0.003


def test_erreur_type_I_exacte_bornee():
    for d in (0.1, 0.3, 0.6, 1.0):
        for n in (10, 30, 60, 120, 249): assert P.power(n, 0.0, d, ALPHA, "two") <= ALPHA + 1e-12


# ------------------------------------------------------------ puissance empirique d'un gain connu

@pytest.mark.parametrize("n,g,d", [(112, 0.15, 0.30), (249, 0.10, 0.30), (60, 0.20, 0.40)])
def test_puissance_empirique_vs_calculee(n, g, d):
    rng = np.random.default_rng(7 + n); S = 10000; T = _ptable(n)
    cnt = rng.multinomial(n, [(d + g) / 2, (d - g) / 2, 1 - d], size=S); b, c = cnt[:, 0], cnt[:, 1]
    emp = float(((T[b, c] <= ALPHA) & (b > c)).mean()); ex = P.power(n, g, d, ALPHA, "cand")
    assert abs(emp - ex) < 4 * math.sqrt(ex * (1 - ex) / S) + 0.003


# ------------------------------------------------------------ tailles d'echantillon (ordres de grandeur STR-062)

def test_ordres_de_grandeur_str062():
    s10, s15 = P.sample_size(0.10, 0.30), P.sample_size(0.15, 0.30)
    assert P.normal_n(0.10, 0.30) == 234 and P.normal_n(0.15, 0.30) == 103        # approximation normale du JOURNAL (~235 / ~105)
    assert 230 <= s10["n_stable"] <= 260 and 100 <= s15["n_stable"] <= 120          # calcul exact : un peu plus (test exact conservateur)
    assert s10["n_stable"] >= s10["n_premier"] and P.power(s10["n_stable"], 0.10, 0.30) >= 0.8
    assert P.power(s10["n_stable"] - 1, 0.10, 0.30) < 0.8


def test_non_monotonie_signalee():
    """Petits effectifs : la puissance exacte est en dents de scie ; n_stable garantit la cible pour tout n' >= n_stable (jusqu'a n_max)."""
    s = P.sample_size(0.4, 0.5, target=0.8); pc = P.power_curve(s["n_max_verifie"], 0.4, 0.5)
    assert (pc[s["n_stable"]:] >= 0.8).all() and pc[s["n_stable"] - 1] < 0.8


def test_min_discordant_coherent():
    D = P.min_discordant(0.10, 0.30); q = (0.30 + 0.10) / 0.60
    r = P._reject_given_D(D + 50, q, ALPHA, "cand")
    assert r[D] >= 0.8 and r[D - 1] < 0.8 and (r[D:] >= 0.8).all()


# ------------------------------------------------------------ IC et multiplicite

def test_ic_proportion():
    assert P.wilson(0, 0) == (0.0, 1.0) and P.clopper_pearson(0, 10)[0] == 0.0 and P.clopper_pearson(10, 10)[1] == 1.0
    lo, hi = P.clopper_pearson(12, 30); assert abs(lo - 0.2266) < 5e-4 and abs(hi - 0.5940) < 5e-4
    lo, hi = P.wilson(12, 30); assert abs(lo - 0.2459) < 5e-4 and abs(hi - 0.5768) < 5e-4
    n = 30                                               # couverture EXACTE de Clopper-Pearson >= 95 % sur une grille de p
    ics = [P.clopper_pearson(k, n) for k in range(n + 1)]
    for p in np.linspace(0.02, 0.98, 25):
        pm = P.binom_pmf(n, p); cov = sum(pm[k] for k in range(n + 1) if ics[k][0] <= p <= ics[k][1]); assert cov >= 0.95 - 1e-9


def test_newcombe_apparie():
    lo, hi = P.newcombe_paired(8, 14, 6, 72); assert lo < 0.08 < hi and -1 <= lo and hi <= 1
    lo2, hi2 = P.newcombe_paired(8, 6, 14, 72); assert abs(lo2 + hi) < 1e-12 and abs(hi2 + lo) < 1e-12     # antisymetrie
    assert P.newcombe_paired(0, 0, 0, 0) == (-1.0, 1.0)
    lo, hi = P.newcombe_paired(10, 0, 0, 10); assert lo < 0 < hi                                       # aucune discordance : IC autour de 0


def test_holm():
    h = P.holm([0.01, 0.04, 0.03]); assert [x["p_ajuste"] for x in h] == pytest.approx([0.03, 0.06, 0.06]) and [x["rejet"] for x in h] == [True, False, False]
    assert P.holm([]) == [] and P.holm([0.9])[0]["p_ajuste"] == 0.9
    assert all(x["p_ajuste"] <= 1.0 for x in P.holm([0.5, 0.6, 0.7]))


# ------------------------------------------------------------ sequentiel

def test_sequentiel_un_regard_egal_test_fixe():
    for D in (10, 37, 80):
        r = P.sequential_boundaries([D], [1.0], ALPHA)
        assert r["regards"][0]["k"] == P.crit_table(D, ALPHA)[D]


@pytest.mark.parametrize("kind", ["obf", "pocock"])
def test_sequentiel_alpha_exact_et_simulation_h0(kind):
    r = P.sequential_boundaries([20, 41, 83], [0.25, 0.5, 1.0], ALPHA, kind); assert r["alpha_total_exact"] <= ALPHA + 1e-12
    cum = [L["alpha_depense_cumule"] for L in r["regards"]]; assert all(cum[i] <= P.spending(t, ALPHA, kind) + 1e-12 for i, t in enumerate((0.25, 0.5)))
    # simulation H0 avec D ALEATOIRES (bornes recalculees sur les D observes) : FWER <= alpha
    rng = np.random.default_rng(99); S, ns, d = 3000, (40, 80, 160), 0.3; rej = 0; cache = {}
    for _ in range(S):
        x = rng.multinomial(1, [d / 2, d / 2, 1 - d], size=160); b = np.cumsum(x[:, 0]); c = np.cumsum(x[:, 1])
        Ds = tuple(int(b[n - 1] + c[n - 1]) for n in ns)
        if Ds not in cache: cache[Ds] = [L["k"] for L in P.sequential_boundaries(list(Ds), [0.25, 0.5, 1.0], ALPHA, kind)["regards"]]
        rej += any(min(b[n - 1], c[n - 1]) <= k for n, k in zip(ns, cache[Ds]))
    assert rej / S <= ALPHA + 3 * math.sqrt(ALPHA * (1 - ALPHA) / S)


def test_sequentiel_plan_puissance_et_sens():
    pl = P.sequential_plan(256, [0.25, 0.5, 1.0], 0.10, 0.30, ALPHA, "obf"); assert 0.75 < pl["puissance"] < 0.9 and pl["effectif_moyen_H1"] <= 256
    assert P.spending(1.0, ALPHA, "obf") == pytest.approx(ALPHA) and P.spending(1.0, ALPHA, "pocock") == pytest.approx(ALPHA)
    assert P.spending(0.25, ALPHA, "obf") < P.spending(0.25, ALPHA, "pocock")
    with pytest.raises(ValueError): P.sequential_boundaries([10, 5], [0.5, 1.0])


def test_sequentiel_analyse_et_cli():
    r = P.sequential_analyse([(7, 2), (26, 10)], [0.1, 0.4, 1.0], ALPHA, "obf")
    assert [L["rejet"] for L in r["regards"]] == [False, False] and r["decision"].startswith("continuer")
    r = P.sequential_analyse([(7, 2), (30, 4)], [0.1, 0.4, 1.0], ALPHA, "obf"); assert r["regards"][1]["rejet"] and "cand" in r["decision"]
    r = P.sequential_analyse([(7, 2), (26, 10), (50, 40)], [0.1, 0.4, 1.0], ALPHA, "obf"); assert "NON rejetee" in r["decision"]
    out = P.main(["--discord", "0.3", "--gain", "0.10,0.15", "--json"]); assert [s["n_stable"] for s in out["taille"]] == [P.sample_size(0.10, 0.3)["n_stable"], P.sample_size(0.15, 0.3)["n_stable"]]


# ------------------------------------------------------------ cas limites

def test_cas_limites():
    assert P.mcnemar_exact_p(0, 0) == 1.0 and P.mcnemar_exact_p(0, 5) == 0.0625 and P.power(0, 0.1, 0.3) == 0.0
    assert P.crit_table(5, ALPHA)[5] == -1 and P.crit_table(6, ALPHA)[6] == 0      # 5 discordantes ne peuvent jamais etre significatives a 5 %
    with pytest.raises(ValueError): P.power(50, 0.4, 0.3)                          # gain > discordance
    with pytest.raises(ValueError): P.power(50, 0.1, 0.0)
    with pytest.raises(ValueError): P.sample_size(0.0, 0.3)
    assert 0.0 < P.power(30, 0.3, 0.3) <= 1.0 and 0.0 < P.power(30, 0.2, 1.0) <= 1.0   # q = 1 et discordance totale
    m = P.mde_check(0, 0, 30, 0.10); assert m["puissance_conditionnelle"] == 0.0 and m["insuffisante"]


# ------------------------------------------------------------ compare_big : comportement inchange + --mde

def _rep(tmp, name, wins, obs="v3"):
    parts = [{"spec": {"_id": i, "map": "Europe", "_seed": f"bg{72000000 + i + 1:08d}"}, "survit": w, "win": w, "end": "win" if w else "dead", "tick": 1000, "part_territoire": 0.5 if w else 0.0} for i, w in enumerate(wins)]
    p = pathlib.Path(tmp) / name; p.write_text(json.dumps({"obs_profile": obs, "parties": parts})); return str(p)


def _run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): CB.main(argv)
    return buf.getvalue()


def test_compare_big_sans_mde_inchange_et_avec_mde():
    with tempfile.TemporaryDirectory() as t:
        ref = [i % 3 == 0 for i in range(30)]; cand = [i % 3 == 0 or i % 7 == 1 for i in range(30)]
        r, c = _rep(t, "r.json", ref), _rep(t, "c.json", cand); out = _run([r, c])
        assert "puissance" not in out and "NON CONCLUANT" not in out
        b = sum(1 for x, y in zip(ref, cand) if y and not x); cc = sum(1 for x, y in zip(ref, cand) if x and not y)
        assert f"cand-seul {b} ref-seul {cc}  McNemar p={P.mcnemar_exact_p(b, cc):.4f}" in out                    # meme p-value
        out2 = _run([r, c, "--mde", "0.10"])
        assert [l for l in out2.splitlines() if not l.startswith("  ")] == out.splitlines()                         # lignes d'origine identiques
        assert out2.count("NON CONCLUANT : puissance insuffisante") == 2                                           # 30 paires, peu de discordantes
        with pytest.raises(SystemExit): _run([r, c, "--mde", "10"])                                                 # points au lieu d'une fraction : refuse


def test_compare_big_mde_puissance_suffisante():
    with tempfile.TemporaryDirectory() as t:
        n = 400; ref = [i % 10 < 3 for i in range(n)]; cand = [(i % 10 < 3 and i % 40 != 0) or (3 <= i % 10 < 6) for i in range(n)]
        out = _run([_rep(t, "r.json", ref), _rep(t, "c.json", cand), "--mde", "0.15"])
        assert "puissance (gain minimal +15.0 pts" in out and "NON CONCLUANT" not in out
