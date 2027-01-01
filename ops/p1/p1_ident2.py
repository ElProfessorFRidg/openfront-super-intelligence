#!/usr/bin/env python3
"""Identite P1 REFAITE apres coup : l'hote du conteneur cloud a change le 01/01 a 05:48 UTC pendant P1 (le protocole demandait de la refaire ; oubli releve par le contradicteur).
Memes 4 graines techniques x 3 bras, memes references que la premiere fois, plus R compare a R de l'ancien hote. Usage : p1_ident2.py submit | check"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p1_coord as P
S, C2 = P.S, P.C2; OUT = S.ROOT / "reports/p1/identite2"


def tasks():
    ts = P.ident_tasks()
    for t in ts: t.update(json.loads(json.dumps(t).replace("p1i_", "p1j_")))
    return ts


if sys.argv[1] == "submit": sys.exit(P.submit(tasks()))
OUT.mkdir(parents=True, exist_ok=True)
if S.fetch(tasks(), OUT): sys.exit(3)
key = lambda f: {p["spec"]["_seed"]: [p.get(k) for k in C2.V2.IDENT_KEYS] for p in json.load(open(f))["parties"]}
r = {f"{n}_{b}": {"identiques": sum(key(OUT / f"p1j_{n}_{b}.json")[s] == v for s, v in key(P.IDT / f"p1i_{n}_{b}.json").items()), "sur": 2} for b in (20, 100) for n in "VPR"}
ok = all(x["identiques"] == 2 for x in r.values()); r["tout_identique"] = ok; (OUT / "resultat.json").write_text(json.dumps(r, indent=1)); print(r); sys.exit(0 if ok else 8)
