"""Verification de power.py : taux d'erreur de type I <= alpha, monotonie, valeurs connues, accord avec une simulation Monte-Carlo independante."""
import sys, pathlib, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import ofsi.power as P
ok = []
def check(n, c): ok.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
a0 = P.power(96, 0.0, 0.4); check(f"erreur de type I (ecart nul, n=96) = {a0:.3f} <= 0,05 (test exact conservateur)", a0 <= 0.05)
check("puissance croissante avec n", P.power(96, 0.1, 0.4) < P.power(192, 0.1, 0.4) < P.power(384, 0.1, 0.4))
check("puissance croissante avec l'ecart", P.power(96, 0.05, 0.4) < P.power(96, 0.10, 0.4) < P.power(96, 0.20, 0.4))
check("p exact connu : mcnemar_p(7, 11) = 0,4807 (valeur obtenue dans l'experience du cycle 0)", abs(P.mcnemar_p(7, 11) - 0.4806823730) < 1e-6)
rng = random.Random(1); n, d, dl = 96, 0.4, 0.15; hits = 0; N = 4000
for _ in range(N):
    b = c = 0
    for _ in range(n):
        u = rng.random()
        if u < (d + dl) / 2: b += 1
        elif u < d: c += 1
    hits += P.mcnemar_p(b, c) < 0.05
mc = hits / N; ex = P.power(n, dl, d); check(f"calcul exact {ex:.3f} accord avec Monte-Carlo independant {mc:.3f} (ecart < 0,03)", abs(ex - mc) < 0.03)
print(f"{sum(ok)}/{len(ok)} PASS"); sys.exit(0 if all(ok) else 1)
