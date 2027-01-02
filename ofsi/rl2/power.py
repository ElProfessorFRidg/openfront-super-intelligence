"""Puissance et taille d'echantillon EXACTES pour la comparaison APPARIEE de deux agents (McNemar exact bilateral, celui de compare_big.py), STR-062 / STR-070.

Modele (une « paire » = la meme partie : meme spec/graine/carte jouee par REF et par CAND) :
  p10 = P(cand gagne, ref ne gagne pas)   ->  b = nombre de paires « cand-seul »
  p01 = P(ref gagne, cand ne gagne pas)   ->  c = nombre de paires « ref-seul »
  discordance d = p10 + p01 ; gain absolu g = p10 - p01 (ecart de taux de victoire, cand - ref, en fraction : 0.10 = 10 points).
Test : p = min(1, 2 * P(Bin(b+c, 1/2) <= min(b, c))) (identique a compare_big.mc) ; REJET si p <= alpha.
Calcul exact : D = b + c ~ Bin(n, d) ; sachant D, b ~ Bin(D, q) avec q = p10 / d ; la puissance est la somme EXACTE sur D de
P(D) * P(region de rejet | D) (enumeration binomiale complete, en log pour la stabilite ; aucune approximation normale).
L'approximation normale (Connor 1987) n'est donnee qu'a titre de comparaison.

Attention : la puissance exacte d'un test discret N'EST PAS monotone en n (dents de scie). On rapporte :
  n_premier = plus petit n atteignant la puissance visee ; n_stable = plus petit n a partir duquel la puissance reste >= cible
  pour TOUT n' de [n, n_max] (n_max indique). Le plan pre-enregistre doit utiliser n_stable.
« side » : "cand" (defaut) = probabilite de rejeter ET de conclure dans le bon sens (cand meilleur) ; "two" = probabilite de rejeter (quel que soit le sens).

Autres outils : puissance d'un n donne, IC de Wilson et de Clopper-Pearson (exact) d'une proportion, IC de Newcombe (methode 10, Wilson)
de la DIFFERENCE appariee, correction de Holm, plan SEQUENTIEL de groupe a depense d'alpha prefixee (Lan-DeMets type O'Brien-Fleming ou Pocock)
avec bornes EXACTES conditionnellement aux nombres de paires discordantes observes (voir sequential_boundaries).
Relation avec ofsi/power.py (ancien outil, conserve tel quel) : meme modele ; ici n est cherche pas a pas de 1 (et non de 4),
la regle de rejet est p <= alpha (ancien : p < alpha ; identique pour alpha = 0.05, aucun p exact ne vaut 0.05), et la non-monotonie est rapportee.

Usage :
  python ofsi/rl2/power.py --discord 0.3 --gain 0.10 --alpha 0.05 --power 0.8
  python ofsi/rl2/power.py --discord 0.3 --gain 0.10,0.15 --n 120              # + puissance d'un n donne
  python ofsi/rl2/power.py --discord 0.3 --gain 0.10 --sequential obf --looks 0.25,0.5,1
  python ofsi/rl2/power.py --discord 0.3 --gain 0.10,0.15 --sequential obf --looks-n 30,120,300
  python ofsi/rl2/power.py --mcnemar 14 6 ; --wilson 12 30 ; --paired 8 14 6 72 ; --holm 0.01,0.04,0.03
Aucun chiffre de ce module n'est une mesure de force : ce sont des calculs de planification sur des hypotheses (d, g) a justifier."""
import sys, math, json, argparse
from functools import lru_cache
from statistics import NormalDist

import numpy as np

_N = NormalDist()


# ---------------------------------------------------------------- binomiales exactes (log)

@lru_cache(maxsize=8)
def _lfact(nmax):
    return np.array([math.lgamma(i + 1) for i in range(nmax + 1)])


def binom_logpmf(n, p):
    """log P(Bin(n, p) = k), k = 0..n (vecteur) ; -inf hors support (p = 0 ou 1 geres exactement)."""
    k = np.arange(n + 1)
    if p <= 0.0: out = np.full(n + 1, -np.inf); out[0] = 0.0; return out
    if p >= 1.0: out = np.full(n + 1, -np.inf); out[n] = 0.0; return out
    lf = _lfact(max(n, 64))
    return lf[n] - lf[k] - lf[n - k] + k * math.log(p) + (n - k) * math.log1p(-p)


def binom_pmf(n, p): return np.exp(binom_logpmf(n, p))


def binom_cdf(k, n, p):
    """P(Bin(n, p) <= k), calcul exact par sommation des termes (en log)."""
    if k < 0: return 0.0
    if k >= n: return 1.0
    lp = binom_logpmf(n, p)[:k + 1]; m = lp.max()
    return float(min(1.0, math.exp(m) * np.exp(lp - m).sum())) if np.isfinite(m) else 0.0


# ---------------------------------------------------------------- test de McNemar exact

def mcnemar_exact_p(b, c):
    """p bilateral exact, en ENTIERS (meme formule que compare_big.mc, recodee independamment pour la verification croisee)."""
    b, c = int(b), int(c); n = b + c
    if n == 0: return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def crit_table(dmax, alpha):
    """k[D] (D = 0..dmax) = plus grand k tel que min(b, c) <= k => p <= alpha (rejet), pour b + c = D ; -1 si aucun rejet possible.
    Calcul en log (precision ~1e-12 relative), verifie contre les entiers exacts dans test_power.py ; une egalite p == alpha n'est possible que pour alpha dyadique."""
    out = np.full(dmax + 1, -1, dtype=np.int64); la = math.log(alpha)
    for D in range(1, dmax + 1):
        lcdf = np.logaddexp.accumulate(binom_logpmf(D, 0.5)[:D // 2 + 1]) + math.log(2.0)
        ok = np.nonzero(lcdf <= la + 1e-12)[0]
        out[D] = int(ok[-1]) if len(ok) else -1
    return out


@lru_cache(maxsize=64)
def _crit(dmax, alpha): return crit_table(dmax, alpha)


@lru_cache(maxsize=256)
def _reject_given_D(dmax, q, alpha, side):
    """r[D] = P(rejet | D paires discordantes), b ~ Bin(D, q). side "cand" : rejet ET b > c ; "two" : rejet (deux sens)."""
    k = _crit(dmax, alpha); r = np.zeros(dmax + 1)
    for D in range(1, dmax + 1):
        kk = int(k[D])
        if kk < 0: continue
        pm = binom_pmf(D, q); up = float(pm[D - kk:].sum())
        r[D] = up if side == "cand" else up + float(pm[:kk + 1].sum())
    return np.minimum(r, 1.0)


def _cells(gain, discord):
    p10, p01 = (discord + gain) / 2.0, (discord - gain) / 2.0
    if not (0.0 < discord <= 1.0) or p01 < -1e-15 or p10 > 1.0 + 1e-15: raise ValueError(f"gain {gain} incompatible avec la discordance {discord} (il faut 0 < d <= 1 et |g| <= d)")
    return max(p10, 0.0), max(p01, 0.0)


def power(n, gain, discord, alpha=0.05, side="cand"):
    """Puissance EXACTE du McNemar exact pour n paires, gain absolu `gain` (cand - ref) et discordance `discord`."""
    if n <= 0: return 0.0
    p10, _ = _cells(gain, discord); q = p10 / discord
    r = _reject_given_D(int(n), float(q), float(alpha), side)
    return float(min(1.0, (binom_pmf(int(n), discord) * r).sum()))


def power_curve(nmax, gain, discord, alpha=0.05, side="cand"):
    """Puissance exacte pour n = 0..nmax (vecteur)."""
    p10, _ = _cells(gain, discord); r = _reject_given_D(int(nmax), float(p10 / discord), float(alpha), side)
    out = np.zeros(nmax + 1)
    for n in range(1, nmax + 1): out[n] = (binom_pmf(n, discord) * r[:n + 1]).sum()
    return np.minimum(out, 1.0)


def normal_n(gain, discord, alpha=0.05, target=0.8):
    """Approximation normale (Connor 1987), pour comparaison seulement."""
    za, zb = _N.inv_cdf(1 - alpha / 2), _N.inv_cdf(target)
    return math.ceil((za * math.sqrt(discord) + zb * math.sqrt(max(discord - gain ** 2, 0.0))) ** 2 / gain ** 2)


def sample_size(gain, discord, alpha=0.05, target=0.8, side="cand", nmax=None):
    """Taille d'echantillon EXACTE : {n_premier, n_stable, n_max, puissance aux deux, n_normal, paires discordantes attendues}."""
    if gain <= 0: raise ValueError("gain doit etre > 0 (effet minimal d'interet en faveur de cand)")
    nn = normal_n(gain, discord, alpha, target); nmax = int(nmax or min(max(4 * nn, 200), 20000))
    pc = power_curve(nmax, gain, discord, alpha, side); ok = pc >= target
    first = int(np.argmax(ok)) if ok.any() else None
    stable = None
    if ok[-1]:
        bad = np.nonzero(~ok)[0]; stable = int(bad[-1] + 1) if len(bad) else 1
    return {"gain": gain, "discordance": discord, "alpha": alpha, "puissance_visee": target, "side": side, "n_premier": first, "n_stable": stable, "n_max_verifie": nmax,
            "puissance_n_premier": float(pc[first]) if first is not None else None, "puissance_n_stable": float(pc[stable]) if stable is not None else None,
            "n_normal": nn, "discordantes_attendues_n_stable": (round(stable * discord, 1) if stable is not None else None)}


def min_discordant(gain, discord, alpha=0.05, target=0.8, side="cand", dmax=20000):
    """Plus petit nombre D de paires DISCORDANTES tel que P(rejet | D) >= cible pour TOUT D' de [D, dmax_calcule] (puissance conditionnelle)."""
    p10, _ = _cells(gain, discord); q = p10 / discord
    hi = 64
    while hi <= dmax:
        r = _reject_given_D(hi, float(q), float(alpha), side); ok = r >= target
        if ok[-max(8, hi // 4):].all():
            bad = np.nonzero(~ok)[0]; return int(bad[-1] + 1) if len(bad) else 0
        hi *= 2
    return None


# ---------------------------------------------------------------- intervalles de confiance

def wilson(k, n, conf=0.95):
    """IC de Wilson (score) d'une proportion k/n."""
    if n <= 0: return (0.0, 1.0)
    z = _N.inv_cdf(1 - (1 - conf) / 2); p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def clopper_pearson(k, n, conf=0.95):
    """IC exact de Clopper-Pearson (inversion des queues binomiales, dichotomie)."""
    if n <= 0: return (0.0, 1.0)
    a = (1 - conf) / 2

    def solve(f):  # f croissante en p, cherche f(p) = 0
        lo, hi = 0.0, 1.0
        for _ in range(200):
            m = (lo + hi) / 2
            if f(m) < 0: lo = m
            else: hi = m
        return (lo + hi) / 2
    lo = 0.0 if k == 0 else solve(lambda p: (1 - binom_cdf(k - 1, n, p)) - a)        # P(X >= k | p) = a
    hi = 1.0 if k == n else solve(lambda p: a - binom_cdf(k, n, p))                  # P(X <= k | p) = a
    return (lo, hi)


def newcombe_paired(n11, n10, n01, n00, conf=0.95):
    """IC de la DIFFERENCE appariee taux(cand) - taux(ref) = (n10 - n01)/n, methode 10 de Newcombe (1998, Wilson, sans correction de continuite sur les proportions ; phi corrige comme dans l'article).
    n11 = les deux gagnent, n10 = cand seul, n01 = ref seul, n00 = aucun."""
    n = n11 + n10 + n01 + n00
    if n == 0: return (-1.0, 1.0)
    p1, p2 = (n11 + n10) / n, (n11 + n01) / n; l1, u1 = wilson(n11 + n10, n, conf); l2, u2 = wilson(n11 + n01, n, conf)
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00); num = n11 * n00 - n10 * n01
    if num > 0: num = max(num - n / 2, 0.0)        # correction de phi de Newcombe (1998) : evite un IC de largeur nulle sans paire discordante
    phi = num / math.sqrt(den) if den > 0 else 0.0
    th = p1 - p2
    lo = th - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = th + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return (max(-1.0, lo), min(1.0, hi))


# ---------------------------------------------------------------- multiplicite

def holm(pvals, alpha=0.05):
    """Holm-Bonferroni (controle fort du FWER). Retourne [{p, p_ajuste, rejet}] dans l'ordre d'entree."""
    m = len(pvals); order = sorted(range(m), key=lambda i: pvals[i]); adj = [0.0] * m; run = 0.0
    for r, i in enumerate(order): run = max(run, min(1.0, (m - r) * pvals[i])); adj[i] = run
    return [{"p": float(pvals[i]), "p_ajuste": adj[i], "rejet": adj[i] <= alpha} for i in range(m)]


# ---------------------------------------------------------------- plan sequentiel de groupe (depense d'alpha)

def spending(t, alpha=0.05, kind="obf"):
    """Fonction de depense d'alpha cumulee (Lan & DeMets 1983), t = fraction d'information dans [0, 1].
    "obf" (type O'Brien-Fleming) : 2 - 2 Phi(z_{1-alpha/2} / sqrt(t)) — tres peu d'alpha aux premiers regards, presque tout a la fin.
    "pocock" (type Pocock) : alpha * ln(1 + (e - 1) t) — depense plus reguliere, borne finale plus severe."""
    t = min(max(float(t), 0.0), 1.0)
    if t <= 0: return 0.0
    if kind == "obf": return min(alpha, 2 * (1 - _N.cdf(_N.inv_cdf(1 - alpha / 2) / math.sqrt(t))))
    if kind == "pocock": return min(alpha, alpha * math.log(1 + (math.e - 1) * t))
    raise ValueError("kind = obf | pocock")


def sequential_boundaries(D_list, t_list, alpha=0.05, kind="obf", q=None, side="cand"):
    """Bornes EXACTES d'un plan sequentiel bilateral sur le McNemar, CONDITIONNELLEMENT aux nombres cumules de paires discordantes D_1 <= ... <= D_K.
    Sous H0 (p10 = p01), sachant les D_j, les increments de b sont Bin(D_j - D_{j-1}, 1/2) independants : la loi de la statistique est connue exactement,
    quelle que soit la discordance. Au regard j on rejette si min(b_j, c_j) <= k_j, k_j = plus grand entier tel que la masse H0 (chemins non encore arretes)
    de la region de rejet <= alpha(t_j) - alpha deja depense. => FWER sequentiel <= alpha exactement pour toute suite D_j (donc aussi inconditionnellement).
    t_j doit etre PREFIXE (fraction de paires prevue n_j / N, jamais fonction des resultats). Les bornes du regard j ne dependent que de D_1..D_j :
    on peut les recalculer a chaque analyse intermediaire avec les D observes sans modifier les regards precedents.
    Si q est donne, calcule aussi la probabilite d'arret (rejet) a chaque regard sous l'alternative b ~ Bin(., q) (side "cand" : rejet en faveur de cand)."""
    if len(D_list) != len(t_list) or not D_list: raise ValueError("D_list et t_list de meme longueur non nulle")
    if any(b < a for a, b in zip(D_list, D_list[1:])) or any(b <= a for a, b in zip(t_list, t_list[1:])): raise ValueError("D_j non decroissants et t_j strictement croissants")
    h0 = np.array([1.0]); h1 = np.array([1.0]); Dp = 0; spent = 0.0; looks = []; pw = 0.0
    for j, (D, t) in enumerate(zip(D_list, t_list)):
        inc = int(D) - Dp; Dp = int(D)
        if inc: h0 = np.convolve(h0, binom_pmf(inc, 0.5)); h1 = np.convolve(h1, binom_pmf(inc, q)) if q is not None else h1
        target = alpha if j == len(D_list) - 1 and t >= 1.0 else spending(t, alpha, kind)
        budget = target - spent; k = -1
        for kk in range(0, (D - 1) // 2 + 1 if D > 0 else 0):
            m = h0[:kk + 1].sum() + h0[D - kk:].sum()
            if m <= budget + 1e-15: k = kk
            else: break
        rej0 = float(h0[:k + 1].sum() + h0[D - k:].sum()) if k >= 0 else 0.0; spent += rej0
        rej1 = None
        if q is not None:
            rej1 = float(h1[D - k:].sum() + (0.0 if side == "cand" else h1[:k + 1].sum())) if k >= 0 else 0.0; pw += rej1
            if k >= 0: h1 = h1.copy(); h1[:k + 1] = 0.0; h1[D - k:] = 0.0
        if k >= 0: h0 = h0.copy(); h0[:k + 1] = 0.0; h0[D - k:] = 0.0
        looks.append({"regard": j + 1, "t": t, "D": int(D), "k": k, "p_nominal_max": (mcnemar_exact_p(k, D - k) if k >= 0 else None), "alpha_cible_cumule": target,
                      "alpha_depense_cumule": spent, **({"rejet_H1_ce_regard": rej1, "puissance_cumulee": pw} if q is not None else {})})
    return {"kind": kind, "alpha": alpha, "regards": looks, "alpha_total_exact": spent, **({"puissance": pw} if q is not None else {})}


def sequential_analyse(bc, t_list, alpha=0.05, kind="obf"):
    """ANALYSE reelle d'un plan sequentiel : bc = [(b_1, c_1), ..., (b_j, c_j)] CUMULES observes aux regards deja atteints, t_list = fractions PREFIXEES
    (au moins j valeurs ; la derniere du plan = 1). Bornes exactes conditionnelles aux D observes ; arret au PREMIER regard ou min(b, c) <= k.
    Les regards futurs ne sont pas necessaires : la borne du regard j ne depend que de D_1..D_j."""
    j = len(bc); Ds = [int(b) + int(c) for b, c in bc]
    r = sequential_boundaries(Ds, list(t_list[:j]), alpha, kind)
    for L, (b, c) in zip(r["regards"], bc):
        L.update({"b": int(b), "c": int(c), "p_fixe": mcnemar_exact_p(b, c), "rejet": bool(L["k"] >= 0 and min(b, c) <= L["k"])})
        L["sens"] = ("cand" if b > c else "ref") if L["rejet"] else None
    stop = next((L for L in r["regards"] if L["rejet"]), None)
    r["decision"] = (f"ARRET au regard {stop['regard']} : H0 rejetee en faveur de {stop['sens']}" if stop else
                     ("fin du plan : H0 NON rejetee (non concluant, pas une egalite)" if t_list[j - 1] >= 1.0 else "continuer jusqu'au regard suivant prefixe"))
    return r


def sequential_plan(N, fracs, gain, discord, alpha=0.05, kind="obf", side="cand"):
    """Plan PREVISIONNEL : regards a n_j = round(f_j N) paires ; D_j remplaces par leur esperance round(n_j d) (approximation de planification,
    signalee ; l'analyse reelle utilise les D observes, voir sequential_boundaries). Retourne bornes, puissance, effectif moyen sous H1."""
    p10, _ = _cells(gain, discord); q = p10 / discord; ns = [max(1, round(f * N)) for f in fracs]; Ds = [round(n * discord) for n in ns]
    for i in range(1, len(Ds)): Ds[i] = max(Ds[i], Ds[i - 1])
    res = sequential_boundaries(Ds, [n / N for n in ns], alpha, kind, q=q, side=side)
    stop = [L["rejet_H1_ce_regard"] for L in res["regards"]]; ess = sum(n * s for n, s in zip(ns, stop)) + N * (1 - sum(stop))
    for L, n in zip(res["regards"], ns): L["n_paires"] = n
    res.update({"N": N, "gain": gain, "discordance": discord, "effectif_moyen_H1": ess, "approximation": "D_j = round(n_j * d) (planification) ; analyse exacte avec les D observes"})
    return res


def sequential_min_N(gain, discord, fracs, alpha=0.05, target=0.8, kind="obf", side="cand", nmax=20000):
    """Plus petit N (pas de 1, a partir de l'effectif fixe n_premier) tel que la puissance du plan PREVISIONNEL >= cible ET le reste sur les 20 N suivants."""
    base = sample_size(gain, discord, alpha, target, side)["n_premier"] or 10
    for N in range(base, nmax + 1):
        if all(sequential_plan(M, fracs, gain, discord, alpha, kind, side)["puissance"] >= target for M in range(N, N + 21)):
            return sequential_plan(N, fracs, gain, discord, alpha, kind, side)
    return None


# ---------------------------------------------------------------- verification d'effet minimal (utilise par compare_big --mde)

def mde_check(b, c, n_pairs, mde, alpha=0.05, target=0.8):
    """Puissance CONDITIONNELLE au nombre observe de paires discordantes D = b + c pour detecter un gain absolu `mde` (dans un sens donne ; symetrique).
    La discordance sous l'alternative est estimee par max(D/n, mde) (un gain mde impose d >= mde). Ne modifie pas le test ; sert a qualifier un
    resultat non significatif de NON CONCLUANT quand la puissance est insuffisante."""
    D = int(b) + int(c); dh = D / n_pairs if n_pairs else 0.0; de = min(1.0, max(dh, mde)); q = (de + mde) / (2 * de)
    cp = float(_reject_given_D(max(D, 1), float(q), float(alpha), "cand")[D]) if D > 0 else 0.0
    ss = sample_size(mde, de, alpha, target, "cand"); dreq = min_discordant(mde, de, alpha, target, "cand")
    return {"D": D, "n_paires": n_pairs, "discordance_obs": dh, "discordance_hyp": de, "mde": mde, "puissance_conditionnelle": cp, "insuffisante": cp < target,
            "D_requis": dreq, "n_requis_stable": ss["n_stable"], "p": mcnemar_exact_p(b, c)}


# ---------------------------------------------------------------- NON-INFERIORITE appariee (ADDITIF, STR-078 ; docs/PREREGISTRATION_IT2.md)
# Rien ci-dessous ne modifie les fonctions precedentes ni leurs sorties (compare_big --mde inchange).

def _phi_vec(x):
    """Densite normale standard (vectorisee)."""
    return np.exp(-0.5 * np.asarray(x, float) ** 2) / math.sqrt(2 * math.pi)


_erfc_vec = np.frompyfunc(math.erfc, 1, 1)


def _sf_vec(x):
    """1 - Phi(x) (vectorisee, exacte via math.erfc)."""
    return _erfc_vec(np.asarray(x, float) / math.sqrt(2)).astype(float) / 2


def tango_z(b, c, n, delta0):
    """Statistique du SCORE pour la difference appariee (Nam 1997 ; Tango 1998), H0 : Delta = p10 - p01 = delta0 (cand - ref, fraction).
    b = cand-seul, c = ref-seul, n = paires. Variance sous H0 au maximum de vraisemblance CONTRAINT (p10 = p01 + delta0) :
    p01~ = (B + sqrt(B^2 - 8 n c dl (1 + dl))) / (4 n), dl = -delta0, B = b + c + 2 n dl - b dl + c dl ; Z = (b - c - n delta0) / sqrt(n (2 p01~ - dl - dl^2)).
    delta0 = 0 redonne le z de McNemar (b - c) / sqrt(b + c). Vectorisee (b, c tableaux numpy). Z grand = favorable a cand."""
    b = np.asarray(b, float); c = np.asarray(c, float); n = float(n); dl = -float(delta0)
    B = b + c + 2 * n * dl - b * dl + c * dl
    p01 = (B + np.sqrt(np.maximum(B * B - 8 * n * c * dl * (1 + dl), 0.0))) / (4 * n)
    var = 2 * p01 - dl - dl * dl; num = b - c - n * float(delta0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = num / np.sqrt(n * np.maximum(var, 1e-300))
    return np.where(var > 1e-12, z, np.where(num > 0, np.inf, np.where(num < 0, -np.inf, 0.0)))


@lru_cache(maxsize=256)
def gs_bounds_normal(t_tuple, alpha, kind="obf", ngrid=2001):
    """Bornes UNILATERALES (superieures) c_j d'un plan sequentiel de groupe NORMAL a depense d'alpha prefixee (Lan-DeMets ; `spending`) :
    P_H0(Z_1 < c_1, ..., Z_{j-1} < c_{j-1}, Z_j >= c_j) = alpha(t_j) - alpha(t_{j-1}), Z_j = S(t_j)/sqrt(t_j), S mouvement brownien (correlations sqrt(t_i/t_j)).
    Integration numerique deterministe (recurrence d'Armitage-McPherson-Rowe sur grille, trapezes) ; verifiee dans les tests contre les valeurs publiees
    (O'Brien-Fleming de Lan-DeMets, alpha unilateral 0,025, 3 regards egaux : 3,71 / 2,51 / 1,99) et par simulation. alpha = niveau UNILATERAL."""
    t = [float(x) for x in t_tuple]
    if any(b <= a for a, b in zip(t, t[1:])) or not 0 < t[0] or t[-1] > 1 + 1e-12: raise ValueError("t_j strictement croissants dans ]0, 1]")
    cum = [spending(x, alpha, kind) for x in t]
    if t[-1] >= 1 - 1e-12: cum[-1] = alpha
    cs = [_N.inv_cdf(1 - cum[0]) if cum[0] > 0 else math.inf]
    lo = -10 * math.sqrt(t[-1]); hi0 = min(cs[0], 12.0) * math.sqrt(t[0])
    u = np.linspace(lo, hi0, ngrid); f = _phi_vec(u / math.sqrt(t[0])) / math.sqrt(t[0])
    w = np.full(ngrid, (hi0 - lo) / (ngrid - 1)); w[0] /= 2; w[-1] /= 2
    for j in range(1, len(t)):
        dt = t[j] - t[j - 1]; sd = math.sqrt(dt); target = cum[j] - cum[j - 1]; wf = w * f
        rej = lambda cc: float((wf * _sf_vec((cc * math.sqrt(t[j]) - u) / sd)).sum())
        a, bb = -10.0, 20.0
        for _ in range(80):
            m = (a + bb) / 2
            if rej(m) > target: a = m
            else: bb = m
        cj = (a + bb) / 2; cs.append(cj)
        if j < len(t) - 1:
            hi = min(cj, 12.0) * math.sqrt(t[j]); s = np.linspace(lo, hi, ngrid)
            f = (_phi_vec((s[:, None] - u[None, :]) / sd) / sd) @ wf; u = s
            w = np.full(ngrid, (hi - lo) / (ngrid - 1)); w[0] /= 2; w[-1] /= 2
    return tuple(cs)


def score_rci(b, c, n, crit):
    """Intervalle (repete) par INVERSION du score de Tango : {delta0 : -crit < Z(delta0) < crit}. Avec crit = borne c_j du regard j (niveau unilateral
    alpha_loc), c'est l'IC repete de Jennison-Turnbull (bilateral 1 - 2 alpha_loc) ; avec crit = 1,96 un IC 95 % a taille fixe. Retourne (bas, haut)."""
    f = lambda d0: float(tango_z(b, c, n, d0))

    def solve(target):  # Z decroissant en delta0 ; cherche Z(delta0) = target
        a, bb = -1.0 + 1e-9, 1.0 - 1e-9
        if f(a) <= target: return a
        if f(bb) >= target: return bb
        for _ in range(100):
            m = (a + bb) / 2
            if f(m) > target: a = m
            else: bb = m
        return (a + bb) / 2
    return (solve(crit), solve(-crit))


def _trinomial(m, p10, p01):
    """P(delta_b = i, delta_c = k) pour m paires (trinomiale), tableau (m+1) x (m+1), zero hors i + k <= m."""
    i = np.arange(m + 1)[:, None]; k = np.arange(m + 1)[None, :]; r = m - i - k; ok = r >= 0
    lf = _lfact(max(m, 64)); rr = np.where(ok, r, 0)
    lg = lambda p, x: np.where(x > 0, x * (math.log(p) if p > 0 else -np.inf), 0.0)
    with np.errstate(invalid="ignore"):
        lp = lf[m] - lf[i] - lf[k] - lf[rr] + lg(p10, i) + lg(p01, k) + lg(1 - p10 - p01, rr)
    return np.where(ok, np.exp(lp), 0.0)


def _conv2(a, b):
    s = (a.shape[0] + b.shape[0] - 1, a.shape[1] + b.shape[1] - 1)
    return np.maximum(np.fft.irfft2(np.fft.rfft2(a, s) * np.fft.rfft2(b, s), s), 0.0)


def ni_sequential(looks_n, margin, discord, gain, alpha, kind="obf", futility_looks=(), futility="ni"):
    """Probabilites EXACTES (enumeration de la loi trinomiale des (b, c) cumules, convolution par blocs ; aucune simulation) d'un plan sequentiel
    de NON-INFERIORITE apparie : au regard j (n_j paires), rejet de H0 : Delta <= -margin si tango_z(b, c, n_j, -margin) >= c_j (gs_bounds_normal, t_j = n_j / N).
    Futilite NON contraignante aux regards `futility_looks` (indices 1..K) : « ni » = Delta_chapeau = (b - c)/n <= -margin ; « sup » = b <= c.
    gain = vrai Delta (cand - ref) ; gain = -margin donne la TAILLE exacte du test (erreur de type I) a la frontiere de H0 pour cette discordance.
    Retourne puissance (rejet cumule), rejet et futilite par regard, effectif moyen, bornes c_j."""
    p10, p01 = _cells(gain, discord); N = looks_n[-1]; cs = gs_bounds_normal(tuple(n / N for n in looks_n), float(alpha), kind)
    st = np.ones((1, 1)); prev = 0; out = []; tot = 0.0; ess = 0.0
    for j, n in enumerate(looks_n):
        st = _conv2(st, _trinomial(n - prev, p10, p01)); prev = n
        b = np.arange(n + 1)[:, None]; c = np.arange(n + 1)[None, :]; valid = (b + c) <= n
        R = valid & (tango_z(b, c, n, -margin) >= cs[j]); pr = float(st[R].sum()); st[R] = 0.0
        pf = 0.0
        if (j + 1) in futility_looks:
            F = valid & (((b - c) / n <= -margin) if futility == "ni" else (b <= c)); pf = float(st[F].sum()); st[F] = 0.0
        tot += pr; ess += n * (pr + pf); out.append({"regard": j + 1, "n": n, "c_j": cs[j], "rejet": pr, "futilite": pf, "rejet_cumule": tot})
    ess += N * float(st.sum())
    return {"marge": margin, "discordance": discord, "gain": gain, "alpha_unilateral": alpha, "kind": kind, "regards": out, "puissance": tot, "effectif_moyen": ess,
            "futilite_regards": list(futility_looks)}


def ni_fixed_power(n, margin, discord, gain, alpha, crit=None):
    """Puissance exacte d'un test de NI a taille FIXE (rejet si tango_z >= crit, crit = z_{1-alpha} par defaut), pour verification croisee."""
    crit = _N.inv_cdf(1 - alpha) if crit is None else crit; p10, p01 = _cells(gain, discord); P = _trinomial(n, p10, p01)
    b = np.arange(n + 1)[:, None]; c = np.arange(n + 1)[None, :]
    return float(P[((b + c) <= n) & (tango_z(b, c, n, -margin) >= crit)].sum())


# ---------------------------------------------------------------- CLI

def _fmt(x, nd=3): return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Puissance / taille d'echantillon EXACTES du McNemar apparie (OFSI, STR-062/070)")
    ap.add_argument("--discord", type=float, default=0.30, help="taux de paires discordantes attendu d = p10 + p01 (fraction)")
    ap.add_argument("--gain", default="0.10", help="gain(s) absolu(s) minimal(aux) d'interet, fraction, liste separee par des virgules (0.10 = 10 points)")
    ap.add_argument("--alpha", type=float, default=0.05); ap.add_argument("--power", type=float, default=0.8)
    ap.add_argument("--side", choices=("cand", "two"), default="cand", help="cand : rejet ET bon sens (defaut, prudent) ; two : rejet quel que soit le sens")
    ap.add_argument("--n", default="", help="calculer aussi la puissance pour ces n (liste)")
    ap.add_argument("--sequential", choices=("obf", "pocock"), help="plan sequentiel de groupe a depense d'alpha")
    ap.add_argument("--looks", default="0.25,0.5,1", help="fractions d'information prefixees des regards (la derniere = 1) ; N cherche pour la puissance visee")
    ap.add_argument("--looks-n", default="", help="regards en NOMBRES DE PAIRES prefixes (ex. 30,120,300 ; N = le dernier) : puissance de ce plan (avec --sequential)")
    ap.add_argument("--seq-obs", default="", help="ANALYSE sequentielle : b:c cumules observes par regard, ex. 7:2,26:10 (avec --sequential et --looks-n)")
    ap.add_argument("--mcnemar", nargs=2, type=int, metavar=("B", "C"), help="p exact pour b = cand-seul, c = ref-seul")
    ap.add_argument("--wilson", nargs=2, type=int, metavar=("K", "N"), help="IC 95 %% Wilson et Clopper-Pearson de k/n")
    ap.add_argument("--paired", nargs=4, type=int, metavar=("N11", "N10", "N01", "N00"), help="IC 95 %% Newcombe de la difference appariee + McNemar")
    ap.add_argument("--holm", help="liste de p-values : correction de Holm")
    ap.add_argument("--ni-margin", type=float, default=None, help="ADDITIF : plan sequentiel de NON-INFERIORITE (score de Tango, bornes normales de --sequential, regards --looks-n) ; "
                    "--alpha est alors UNILATERAL ; --gain = vrai ecart (0 = agents egaux ; -marge = taille exacte)")
    ap.add_argument("--ni-futility", default="", help="regards (indices 1..K) de futilite non contraignante « Delta_chapeau <= -marge » (ex. 2)")
    ap.add_argument("--json", action="store_true"); a = ap.parse_args(argv)
    if a.ni_margin is not None:
        if not (a.sequential and a.looks_n): ap.error("--ni-margin exige --sequential et --looks-n")
        ln = [int(x) for x in a.looks_n.split(",")]; fl = tuple(int(x) for x in a.ni_futility.split(",") if x.strip())
        res = [ni_sequential(ln, a.ni_margin, a.discord, float(g), a.alpha, a.sequential, fl) for g in a.gain.split(",")]
        if a.json: print(json.dumps(res, indent=1, default=float))
        else:
            for r in res:
                print(f"NI marge {100 * r['marge']:.1f} pts, discordance {r['discordance']:.3f}, vrai ecart {100 * r['gain']:+.1f} pts, alpha unilateral {r['alpha_unilateral']:.5f}, {r['kind']}, futilite {r['futilite_regards']} : "
                      f"P(rejet) = {r['puissance']:.4f}, effectif moyen {r['effectif_moyen']:.0f}")
                for L in r["regards"]: print(f"    regard {L['regard']} n={L['n']} c_j={L['c_j']:.4f} rejet {L['rejet']:.4f} futilite {L['futilite']:.4f} cumule {L['rejet_cumule']:.4f}")
        return {"ni": res}
    out = {}
    if a.mcnemar: out["mcnemar"] = {"b": a.mcnemar[0], "c": a.mcnemar[1], "p": mcnemar_exact_p(*a.mcnemar)}
    if a.wilson: out["ic"] = {"k": a.wilson[0], "n": a.wilson[1], "wilson": wilson(*a.wilson), "clopper_pearson": clopper_pearson(*a.wilson)}
    if a.paired: n11, n10, n01, n00 = a.paired; out["apparie"] = {"diff": (n10 - n01) / max(1, sum(a.paired)), "ic_newcombe": newcombe_paired(*a.paired), "p_mcnemar": mcnemar_exact_p(n10, n01)}
    if a.holm: out["holm"] = holm([float(x) for x in a.holm.split(",")], a.alpha)
    if not (a.mcnemar or a.wilson or a.paired or a.holm) or a.n or a.sequential or "--gain" in (argv if argv is not None else sys.argv):
        gains = [float(x) for x in a.gain.split(",")]; ns = [int(x) for x in a.n.split(",") if x.strip()]
        out["taille"] = [sample_size(g, a.discord, a.alpha, a.power, a.side) for g in gains]
        if ns: out["puissance_n"] = [{"gain": g, "n": n, "puissance": power(n, g, a.discord, a.alpha, a.side)} for g in gains for n in ns]
        if a.sequential:
            if a.seq_obs:
                if not a.looks_n: ap.error("--seq-obs exige --looks-n (regards prefixes en paires)")
                ln = [int(x) for x in a.looks_n.split(",")]; bc = [tuple(int(v) for v in x.split(":")) for x in a.seq_obs.split(",")]
                r = sequential_analyse(bc, [x / ln[-1] for x in ln], a.alpha, a.sequential); out = {"analyse_sequentielle": r}
                if a.json: print(json.dumps(r, indent=1, default=float))
                else:
                    print(r["decision"])
                    for L in r["regards"]: print(f"  regard {L['regard']} : b={L['b']} c={L['c']} D={L['D']} k={L['k']} p_fixe={L['p_fixe']:.4f} alpha cumule {L['alpha_depense_cumule']:.4f} rejet={L['rejet']}")
                return out
            if a.looks_n:
                ln = [int(x) for x in a.looks_n.split(",")]; out["sequentiel"] = [sequential_plan(ln[-1], [x / ln[-1] for x in ln], g, a.discord, a.alpha, a.sequential, a.side) for g in gains]
            else:
                fr = [float(x) for x in a.looks.split(",")]
                out["sequentiel"] = [sequential_min_N(g, a.discord, fr, a.alpha, a.power, a.sequential, a.side) for g in gains]
    if a.json: print(json.dumps(out, indent=1, default=float)); return out
    if "mcnemar" in out: print(f"McNemar exact : b={out['mcnemar']['b']} c={out['mcnemar']['c']} p={out['mcnemar']['p']:.4f}")
    if "ic" in out: w, cp = out["ic"]["wilson"], out["ic"]["clopper_pearson"]; print(f"{a.wilson[0]}/{a.wilson[1]} = {a.wilson[0] / max(1, a.wilson[1]):.3f}  Wilson 95 % [{w[0]:.3f}, {w[1]:.3f}]  Clopper-Pearson 95 % [{cp[0]:.3f}, {cp[1]:.3f}]")
    if "apparie" in out: x = out["apparie"]; print(f"difference appariee cand-ref {x['diff']:+.3f}  IC 95 % Newcombe [{x['ic_newcombe'][0]:+.3f}, {x['ic_newcombe'][1]:+.3f}]  McNemar p={x['p_mcnemar']:.4f}")
    if "holm" in out: [print(f"  p={h['p']:.4g}  p_Holm={h['p_ajuste']:.4g}  {'REJET' if h['rejet'] else 'non rejete'}") for h in out["holm"]]
    for s in out.get("taille", []):
        print(f"discordance {s['discordance']:.2f}, gain +{100 * s['gain']:.1f} pts, alpha {s['alpha']} (bilateral), puissance visee {s['puissance_visee']:.0%}, side={s['side']} :")
        print(f"  EXACT : n_premier = {_fmt(s['n_premier'])} (puissance {_fmt(s['puissance_n_premier'])}) ; n_stable = {_fmt(s['n_stable'])} (puissance {_fmt(s['puissance_n_stable'])}, verifie jusqu'a n = {s['n_max_verifie']}) ; ~{_fmt(s['discordantes_attendues_n_stable'], 1)} paires discordantes attendues")
        print(f"  approximation normale (Connor) : n = {s['n_normal']}")
    for p in out.get("puissance_n", []): print(f"  puissance exacte n={p['n']} gain +{100 * p['gain']:.1f} pts : {p['puissance']:.3f}")
    for sq in out.get("sequentiel", []):
        if sq is None: print("  plan sequentiel : aucun N trouve"); continue
        print(f"  SEQUENTIEL {sq['kind']} : N max = {sq['N']} paires, puissance (plan previsionnel) {sq['puissance']:.3f}, effectif moyen sous H1 {sq['effectif_moyen_H1']:.0f}, alpha exact depense {sq['alpha_total_exact']:.4f}")
        for L in sq["regards"]: print(f"    regard {L['regard']} : n={L['n_paires']} D_attendu={L['D']} rejet si min(b,c) <= {L['k']} (p nominal <= {_fmt(L['p_nominal_max'], 4)}) ; alpha cumule {L['alpha_depense_cumule']:.4f} ; puissance cumulee {L['puissance_cumulee']:.3f}")
    return out


if __name__ == "__main__":
    main()
