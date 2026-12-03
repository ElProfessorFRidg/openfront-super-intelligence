"""Analyse des CONTREFACTUELS apparies (diag_deaths.py, agents relay:K1:K2:A|B) : porte de fidelite + issue locale.
Porte de fidelite : les K1 premieres decisions du rejeu contrefactuel doivent reproduire EXACTEMENT (tick, tuiles, troupes, or, unites) la trajectoire de reference (rejeu fidele d'e08) ;
sinon le bras est marque NON FIDELE et exclu. Issue = vivant/mort a la fin de l'horizon de suivi (survie LOCALE, pas victoire), tuiles a la fin, tuiles a +50/+100 decisions apres K1.
Usage : python ofsi/rl2/diag_deaths_cf.py  (lit reports/diag_morts/cf_*.json, ecrit reports/diag_morts/cf_summary.json)"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"
KEYS = ("tick", "tiles", "troops", "gold", "units")


def traj(p): return [x for x in json.loads(pathlib.Path(p).read_text())["trajectoire"] if "tick" in x]


def main():
    rows = []
    for p in sorted(DM.glob("cf_*.json")):
        d = json.loads(p.read_text()); i = d["spec"]["_id"]; ag = d["agent_demande"]
        k1 = int(ag.split(":")[1]); k2 = int(ag.split(":")[2]); arm = ag.split("|")[1]
        ref = traj(DM / f"e08_{i}_warm.json"); tr = [x for x in d["trajectoire"] if "tick" in x]
        n = min(k1, len(ref), len(tr)); bad = [j for j in range(n) if any(tr[j][k] != ref[j][k] for k in KEYS)]
        fid = (not bad) and n == k1
        at = lambda j: (tr[j]["tiles"] if j < len(tr) else 0)
        rows.append({"id": i, "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "fichier": p.name, "bras": ("v5_fenetre" if arm == "teacher5" and k2 < 10**6 else "v5_definitif" if arm == "teacher5" else arm), "K1": k1, "K2": k2,
                     "tick_K1": ref[k1 - 1]["tick"] if k1 - 1 < len(ref) else None, "mort_ref_decision": len(ref), "fidele": fid, "premier_ecart": (bad[0] if bad else None),
                     "fin": d["resultat"]["end"], "decisions": d["resultat"]["steps"], "tick_fin": d["resultat"]["tick"], "vivant_fin_suivi": d["resultat"]["end"] not in ("dead", "spawn_failed", "loss_winner_other") ,
                     "tuiles_K1": ref[k1 - 1]["tiles"] if k1 - 1 < len(ref) else None, "tuiles_K1+50": at(k1 + 49), "tuiles_K1+100": at(k1 + 99), "tuiles_fin": (tr[-1]["tiles"] if tr else 0),
                     "troupes_min_apres_K1": min((x["troops"] for x in tr[k1:]), default=None)})
    (DM / "cf_summary.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(json.dumps(r))


if __name__ == "__main__":
    main()
