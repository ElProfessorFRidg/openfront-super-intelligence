"""Porte de fidelite : chaque rejeu de reports/diag_revenus/runs/ doit reproduire EXACTEMENT les etats (tick, tuiles, troupes, or, unites) du rejeu enregistre correspondant de reports/diag_morts
sur leur longueur commune. Si oui, l'instrumentation supplementaire (appels `result` / `replay_view`, copie de champs) n'a rien change a la partie.
Usage : python ofsi/rl2/diag_revenus_gate.py [fichier ...]  (par defaut tous) ; ecrit reports/diag_revenus/gate.json"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"; RV = ROOT / "reports/diag_revenus"
REF = {"e08_own": lambda i: DM / ("e08_%d_cold.json" % i if i in (2, 4) else "e08_%d_warm.json" % i), "v5_at_e08": lambda i: DM / f"swap_v5_at_e08spawn_{i}.json",
       "e08_at_v5": lambda i: DM / f"swap_e08_at_v5spawn_{i}.json", "v5_own": lambda i: DM / f"v5_{i}.json"}
KEYS = ("tick", "tiles", "troops", "gold", "units")


def check(p):
    kind, i = p.stem[4:].rsplit("_", 1); i = int(i); new = json.loads(p.read_text()); ref = json.loads(REF[kind](i).read_text())
    a = [x for x in new["trajectoire"] if "tick" in x and "tiles" in x]; b = [x for x in ref["trajectoire"] if "tick" in x and "tiles" in x]; n = min(len(a), len(b))
    bad = next((k for k in range(n) if any(a[k][f] != b[k][f] for f in KEYS)), None)
    return {"fichier": p.name, "id": i, "type": kind, "ref": REF[kind](i).name, "etats_compares": n, "decisions_nouveau": len(a), "decisions_ref": len(b), "identiques": bad is None,
            "premier_ecart": None if bad is None else {"k": bad, "nouveau": {f: a[bad][f] for f in KEYS}, "ref": {f: b[bad][f] for f in KEYS}},
            "fin_nouveau": new["resultat"]["end"], "fin_ref": ref["resultat"]["end"], "fin_identique_si_meme_longueur": (len(a) != len(b)) or new["resultat"]["end"] == ref["resultat"]["end"]}


def main():
    files = [pathlib.Path(f) for f in sys.argv[1:]] or sorted(f for f in (RV / "runs").glob("rev_*.json") if f.stem[4:].rsplit("_", 1)[0] in REF)
    rows = [check(p) for p in files]; (RV / "gate.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(r["fichier"], "compares", r["etats_compares"], "identiques" if r["identiques"] else "ECART " + json.dumps(r["premier_ecart"]))
    print("portes passees", sum(r["identiques"] for r in rows), "sur", len(rows))


if __name__ == "__main__":
    main()
