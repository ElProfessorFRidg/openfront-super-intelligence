"""Analyse des CONTREFACTUELS apparies (diag_deaths.py, agents relay:K1:K2:A|B) : porte de fidelite + issue locale.
Porte de fidelite : les K1 premieres decisions du rejeu contrefactuel doivent reproduire EXACTEMENT (tick, tuiles, troupes, or, unites) la trajectoire de reference (rejeu fidele d'e08) ;
sinon le bras est marque NON FIDELE et exclu. Issue = vivant/mort a la fin de l'horizon de suivi (survie LOCALE, pas victoire), tuiles a la fin, tuiles a +50/+100 decisions apres K1.
Usage : python ofsi/rl2/diag_deaths_cf.py  (lit reports/diag_morts/cf_*.json, ecrit reports/diag_morts/cf_summary.json)"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"
KEYS = ("tick", "tiles", "troops", "gold", "units")


def traj(p): return [x for x in json.loads(pathlib.Path(p).read_text())["trajectoire"] if "tick" in x]


def win(W):
    """resume d'une fenetre de decisions : actions emises, reserve moyenne, decisions sous attaque entrante, troupes debut/fin, batiments eco en fin."""
    import collections
    if not W: return None
    c = collections.Counter(a for x in W for a in x.get("acts", []))
    return {"n": len(W), "actions": dict(sorted(c.items())), "reserve_moy": round(sum(x["troops"] / max(1, x["maxTroops"]) for x in W) / len(W), 2), "sous_attaque": sum(1 for x in W if x["inc"]),
            "troupes_debut_fin": [W[0]["troops"], W[-1]["troops"]], "eco_fin": {u: W[-1]["units"].get(u, 0) for u in ("City", "Port", "Factory", "Defense Post")}}


def main():
    rows = []
    for p in sorted(DM.glob("cf_*_k*.json")):
        d = json.loads(p.read_text()); i = d["spec"]["_id"]; ag = d["agent_demande"]
        k1 = int(ag.split(":")[1]); k2 = int(ag.split(":")[2]); arm = ag.split("|")[1]
        ref = traj(DM / f"e08_{i}_warm.json"); tr = [x for x in d["trajectoire"] if "tick" in x]
        m = k1 - 1                                   # la trajectoire ne journalise pas la decision d'apparition : l'enregistrement j = appel d'agent n° j+2 ; les decisions 1..K1 (A) = enregistrements 0..K1-2
        n = min(m, len(ref), len(tr)); bad = [j for j in range(n) if any(tr[j][k] != ref[j][k] for k in KEYS)]
        fid = (not bad) and n == m
        at = lambda j: (tr[j]["tiles"] if j < len(tr) else 0)
        rows.append({"id": i, "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "fichier": p.name, "bras": ("v5_fenetre" if arm == "teacher5" and k2 < 999999 else "v5_definitif" if arm == "teacher5" else arm), "K1": k1, "K2": k2,
                     "tick_K1": ref[m - 1]["tick"] if m - 1 < len(ref) else None, "mort_ref_decision": len(ref), "fidele": fid, "premier_ecart": (bad[0] if bad else None),
                     "fin": d["resultat"]["end"], "decisions": d["resultat"]["steps"], "tick_fin": d["resultat"]["tick"], "vivant_fin_suivi": d["resultat"]["end"] not in ("dead", "spawn_failed", "loss_winner_other") ,
                     "tuiles_K1": ref[m - 1]["tiles"] if m - 1 < len(ref) else None, "tuiles_K1+50": at(m + 49), "tuiles_K1+100": at(m + 99), "tuiles_fin": (tr[-1]["tiles"] if tr else 0),
                     "troupes_min_apres_K1": min((x["troops"] for x in tr[m:]), default=None),
                     "fenetre_50_apres_K1": win(tr[m:m + 50]), "fenetre_50_apres_K1_reference_e08": win(ref[m:m + 50])})
    (DM / "cf_summary.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(json.dumps(r))


if __name__ == "__main__":
    main()
