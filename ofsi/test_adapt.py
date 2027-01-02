"""Tests de l'adaptation en ligne sur donnees SYNTHETIQUES a verite connue : apprentissage, optimalite approchee, transfert, oubli lors d'un changement de distribution, alignement du bootstrap."""
import sys, pathlib, random, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np
import ofsi.adapt as A
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
def synth(rates, ngames, per, seed=0):
    r = random.Random(seed); G = []
    for g in range(ngames):
        evs = []
        for i in range(per):
            t = r.choice(A.TYPES); evs.append({"type": t, "rel": r.randrange(4), "ratio": r.random() * 3, "border": r.random() < .5, "pid": r.randrange(8), "ok": int(r.random() < rates[t])})
        G.append(evs)
    return G
R = {"BOT": 0.95, "NATION": 0.25, "HUMAN": 0.6}; G = synth(R, 60, 15)
bayes = min(R.values()); opt = np.mean([R[e["type"]] * (1 - R[e["type"]]) for g in G for e in g])      # Brier optimal (connaissant les taux)
res = {p.name: A.prequential(G, p) for p in (A.Const(), A.TypeBeta(), A.TypeBeta(carry=True), A.OnlineLogistic())}
b = {k: A.brier(v) for k, v in res.items()}; [print(f"   {k:48s} Brier {v:.4f}") for k, v in b.items()]; print(f"   Brier optimal (taux connus) {opt:.4f}")
names = list(b)
check("apprendre dans la partie bat la constante", b[names[1]] < b[names[0]] - 0.02)
check("le transfert entre parties bat l'apprentissage dans la partie seule", b[names[2]] < b[names[1]])
check(f"le predicteur transfere approche l'optimum (ecart {b[names[2]] - opt:.4f} < 0,02)", b[names[2]] - opt < 0.02)
# changement de distribution : les taux s'inversent apres 30 parties ; l'oubli doit mieux s'adapter que la memoire parfaite
R2 = {"BOT": 0.1, "NATION": 0.9, "HUMAN": 0.5}; G2 = synth(R, 30, 15, 1) + synth(R2, 30, 15, 2)
def post(p): rows = A.prequential(G2, p); return A.brier([r for r in rows if r[0] >= 30 and r[1] < 99]), A.brier([r for r in rows if 30 <= r[0] < 36])
nf, nfe = post(A.TypeBeta(carry=True, gamma=1.0)); fg, fge = post(A.TypeBeta(carry=True, gamma=0.93))
check(f"apres changement de distribution : l'oubli (Brier {fg:.3f}) bat la memoire parfaite ({nf:.3f})", fg < nf)
check(f"... et surtout juste apres le changement (6 parties : {fge:.3f} contre {nfe:.3f})", fge < nfe)
d, lo, hi = A.bootstrap_diff(res[names[2]], res[names[0]]); check(f"bootstrap : transfere - constante = {d:.3f} [{lo:.3f} ; {hi:.3f}] entierement < 0", hi < 0)
d0, lo0, hi0 = A.bootstrap_diff(res[names[0]], res[names[0]]); check("bootstrap : un predicteur contre lui-meme = 0 exactement", d0 == 0 and lo0 == 0 and hi0 == 0)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
