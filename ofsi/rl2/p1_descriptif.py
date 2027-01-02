"""Analyses DESCRIPTIVES de P1 (section 6 de docs/PREREGISTRATION_P1.md). Ne decident de rien : le verdict est dans p1_verdict.py.
Ecrit APRES le calcul du verdict. Reutilise resume() de R2 : dans chaque comparaison « A_contre_B », F = A et V = B.
Usage : p1_descriptif.py --bruts reports/p1/bruts --out reports/p1/descriptif.json"""
import sys, json, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.r2_descriptif import resume

TRANCHES = [(0, 320), (320, 600), (600, 900), (900, 1200), (1200, 2501)]

ap = argparse.ArgumentParser(); ap.add_argument("--bruts", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
X = {k: {} for k in "VPR"}
for k in X:
    for i in range(60):
        for g in json.loads((pathlib.Path(a.bruts) / f"p1_{k}_p{i:02d}.json").read_text())["parties"]: X[k][g["spec"]["_seed"]] = g
if not set(X["V"]) == set(X["P"]) == set(X["R"]) or len(X["V"]) != 900: sys.exit("REFUS : graines non appariees")
B = {s: g["spec"]["bots"] for s, g in X["V"].items()}
r = {"type": "DESCRIPTIF", "morts_par_tranche": {k: {f"{lo}-{hi - 1}": sum(not g["survit"] and lo <= g["steps"] < hi for g in X[k].values()) for lo, hi in TRANCHES} for k in X}}
for A, C in ("RV", "RP", "PV"):
    arms = {"F": X[A], "V": X[C]}
    r[f"{A}_contre_{C}"] = {"tout": resume(arms, lambda s: True), **{f"{b}_bots": resume(arms, lambda s, b=b: B[s] == b) for b in (20, 100)},
                            "victoires_si_les_deux_survivent": {A: sum(X[A][s]["win"] and X[A][s]["survit"] and X[C][s]["survit"] for s in B), C: sum(X[C][s]["win"] and X[A][s]["survit"] and X[C][s]["survit"] for s in B), "n": sum(X[A][s]["survit"] and X[C][s]["survit"] for s in B)}}
pathlib.Path(a.out).write_text(json.dumps(r, indent=1, ensure_ascii=False))
print(json.dumps({"morts_par_tranche": r["morts_par_tranche"], **{k: v if k == "x" else {"tout": v["tout"], "2surv": v["victoires_si_les_deux_survivent"]} for k, v in r.items() if "contre" in k}}, ensure_ascii=False))
