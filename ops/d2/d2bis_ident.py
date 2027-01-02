#!/usr/bin/env python3
"""D2bis, amendement 1 (20/12, avant toute partie du bloc 84 M) : identite technique coordinateur (cloud) contre pipeline local.
Le pipeline local (eval_big du depot principal, moteur db8bf7c4) n'ecrit pas le champ `calcul` (ajoute dans la version 0fabd38ff740 des workers) ;
il tourne en CPU par construction (conteneur sans GPU). `d2bis_verdict.py --ident` refuse donc ces fichiers sur `calcul` absent. Ce script compare les
memes cles d'issue (IDENT_KEYS), memes agents, horizon et graines, sans exiger `calcul` cote local (il l'exige cote coordinateur : cpu).
Usage : python ops/d2/d2bis_ident.py  (exit 0 si identique, 8 sinon)"""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2])); from ofsi.rl2 import d2bis_verdict as V
D = pathlib.Path(__file__).resolve().parents[2] / "reports/d2bis/identite"; ok = True
for b in (20, 100):
    for arm in "AB":
        X = json.load(open(D / f"d2b_ident{b}_{arm}_cloud.json")); Y = json.load(open(D / f"d2b_ident{b}_{arm}_local.json"))
        gx = {p["spec"]["_seed"]: p for p in X["parties"]}; gy = {p["spec"]["_seed"]: p for p in Y["parties"]}
        want = set(V.AMEND1["identite_100_bots"]["graines"] if b == 100 else V.PLAN["identite_technique"]["graines"])
        good = X["agent"] == Y["agent"] == V.PLAN["agents"][arm] and X["horizon"] == Y["horizon"] == V.PLAN["horizon"] and set(gx) == set(gy) == want
        for s in sorted(want & set(gx)):
            good &= "error" not in gx[s] and "error" not in gy[s] and (gx[s].get("calcul") or {}).get("device") == "cpu"
            good &= all(gx[s].get(k) == gy[s].get(k) for k in V.IDENT_KEYS)
        print(f"{b} bots, bras {arm} : {'IDENTIQUE' if good else 'DIFFERENT'}"); ok &= good
sys.exit(0 if ok else 8)
