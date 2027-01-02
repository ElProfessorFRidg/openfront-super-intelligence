"""Planification de PUISSANCE pour les comparaisons appariees (MISSION §41) : McNemar exact bilateral, calcul EXACT (pas d'approximation normale).
Modele : sur n parties appariees, chaque partie est « seulement A gagne » (prob. p01), « seulement B gagne » (p10) ou concordante. Effet = p10 - p01 (difference de taux de victoire de B sur A),
taux de desaccord d = p10 + p01. Usage : python ofsi/power.py [--discord 0.40] [--alpha 0.05] [--power 0.8]"""
import math, argparse


import numpy as np
from functools import lru_cache


def _logpmf(n, p):
    k = np.arange(n + 1); lg = np.array([math.lgamma(i + 1) for i in range(n + 1)])
    with np.errstate(divide="ignore"): return lg[n] - lg[k] - lg[n - k] + k * np.log(p) + (n - k) * np.log1p(-p) if 0 < p < 1 else None


def mcnemar_p(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


@lru_cache(maxsize=None)
def _crit(D, alpha):
    """Plus grand k tel que le test exact rejette pour min(b, D-b) <= k (region de rejet symetrique) ; -1 si jamais."""
    k = -1
    for kk in range(D // 2 + 1):
        if mcnemar_p(kk, D - kk) < alpha: k = kk
        else: break
    return k


def power(n, delta, discord, alpha=0.05):
    """P(rejeter H0) quand l'ecart reel de taux de victoire vaut `delta` (B meilleur si > 0) et que `discord` de parties sont discordantes. Calcul EXACT."""
    p10, p01 = (discord + delta) / 2, (discord - delta) / 2
    if p01 < 0 or p10 < 0 or p10 + p01 > 1: raise ValueError("delta incompatible avec le taux de desaccord")
    pdisc = p10 + p01; q = p10 / pdisc if pdisc > 0 else 0.5
    lp = _logpmf(n, pdisc) if 0 < pdisc < 1 else None; tot = 0.0
    for D in range(1, n + 1):
        w = math.exp(lp[D]) if lp is not None else float(D == n and pdisc == 1)
        if w < 1e-15: continue
        k = _crit(D, alpha)
        if k < 0: continue
        if q in (0.0, 1.0): tot += w; continue
        lq = _logpmf(D, q); pm = np.exp(lq)
        tot += w * float(pm[:k + 1].sum() + pm[D - k:].sum())
    return min(1.0, tot)


def min_n(delta, discord, alpha=0.05, target=0.8, nmax=2000):
    for n in range(10, nmax + 1, 4):
        if power(n, delta, discord, alpha) >= target: return n
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--discord", type=float, default=0.40); ap.add_argument("--alpha", type=float, default=0.05); ap.add_argument("--power", type=float, default=0.8); a = ap.parse_args()
    print(f"Taux de desaccord {a.discord:.2f}, alpha {a.alpha}, puissance visee {a.power:.0%} : parties appariees necessaires")
    for d in (0.03, 0.05, 0.08, 0.10, 0.15, 0.20): print(f"  ecart de taux de victoire +{100 * d:4.0f} points : n = {min_n(d, a.discord, a.alpha, a.power)}")
    print("Puissance pour n=96, 192, 384 :"); [print(f"  n={n:3d}: " + "  ".join(f"+{100 * d:.0f}pt {power(n, d, a.discord, a.alpha):.2f}" for d in (0.05, 0.10, 0.15, 0.20))) for n in (96, 192, 384)]
