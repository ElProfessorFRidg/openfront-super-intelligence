"""EXPLORATOIRE : professeur sam_pression contre v5, par chaine INDIRECTE (E4 : sam - v5, bloc 96 M ; E5 : sam_pression - sam, bloc 97 M), NorthAmerica Medium.
Suppose que l'effet se transporte d'un bloc de graines a l'autre. Aucune partie jouee. IC 95 % par bootstrap de paires. Sortie : reports/it7/professeur_contre_v5.json"""
import json, pathlib
import numpy as np
R = pathlib.Path(__file__).resolve().parents[2] / "reports"
L = lambda f: {p["spec"]["_seed"]: p for p in json.loads((R / f).read_text())["parties"] if p["spec"]["map"] == "NorthAmerica"}
v5, s4, s5, sp = L("e4/ctrl.json"), L("e4/sam.json"), L("e5/ctrl.json"), L("e5/pression.json"); g = np.random.default_rng(0); out = {}
assert set(v5) == set(s4) and set(s5) == set(sp)
def boot(a, b, k, keep, n=10000):
    d = np.array([bool(b[x][k]) - bool(a[x][k]) for x in sorted(a) if keep(a[x]["spec"]["bots"])], float); return len(d), d.mean() * 100, d[g.integers(0, len(d), (n, len(d)))].mean(1) * 100
for nom, keep in (("tout", lambda b: True), ("20", lambda b: b == 20), ("100", lambda b: b == 100)):
    for k in ("win", "survit"):
        n1, m1, b1 = boot(v5, s4, k, keep); n2, m2, b2 = boot(s5, sp, k, keep); ic = lambda b: [round(float(x), 2) for x in np.percentile(b, [2.5, 97.5])]
        out[f"{nom}:{k}"] = {"sam-v5": [n1, round(m1, 2), ic(b1)], "sam_pression-sam": [n2, round(m2, 2), ic(b2)], "somme": [round(m1 + m2, 2), ic(b1 + b2)]}
(R / "it7/professeur_contre_v5.json").write_text(json.dumps(out, indent=1))
for k, v in out.items(): print(k, v)
