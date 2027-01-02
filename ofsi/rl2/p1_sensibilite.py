"""Sensibilite de P1 au changement d'hote du conteneur (A POSTERIORI, ne remplace pas le verdict gele) : memes criteres sans le paquet 44 (a cheval) et sur les paquets 0-43, 45-59.
Usage : p1_sensibilite.py  ->  reports/p1/sensibilite.json"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import p1_verdict as V
B = pathlib.Path("reports/p1/bruts"); X, Q = {}, {}
for a in V.ARMS:
    X[a] = {}
    for i in range(V.NP):
        for g in json.loads((B / f"p1_{a}_p{i:02d}.json").read_text())["parties"]: X[a][g["spec"]["_seed"]] = g; Q[g["spec"]["_seed"]] = i
out = {}
for nom, k in {"tout": lambda i: True, "sans_paquet_44": lambda i: i != 44, "paquets_0_43_ancien_hote": lambda i: i < 44, "paquets_45_59_nouvel_hote": lambda i: i > 44}.items():
    r = {f"{x}_contre_{y}": {c: {z: w for z, w in V.S.pair(X[x], X[y], f, lambda s: k(Q[s])).items() if z in ("n", "diff_pts", "ic95_pts")} for c, f in V.KEY.items()} for x, y in (("R", "V"), ("R", "P"))}
    bat = V.bat_v5(r["R_contre_V"]["victoires"]["ic95_pts"][0], r["R_contre_V"]["survie"]["ic95_pts"][0])
    out[nom] = {"decision_memes_criteres": V.decision(bat, r["R_contre_P"]["survie"]["ic95_pts"][0], r["R_contre_P"]["victoires"]["diff_pts"]), **r}
pathlib.Path("reports/p1/sensibilite.json").write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(json.dumps(out, ensure_ascii=False))
