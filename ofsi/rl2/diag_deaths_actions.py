"""Profil d'actions sur une FENETRE commune (memes decisions 1..N, N = min(mort e08, N_MAX)) : e08 (rejeu fidele) vs v5 (meme graine), lecture seule.
Comptes bruts par type d'action emis (les actions emises ne sont pas toutes executees/efficaces), reserve moyenne troupes/max, or moyen, batiments economiques a la fin de la fenetre.
Usage : python ofsi/rl2/diag_deaths_actions.py [N_MAX=150]"""
import sys, json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"


def prof(tr, n):
    w = tr[:n]; c = collections.Counter(a for x in w for a in x.get("acts", []))
    u = w[-1]["units"] if w else {}
    return {"n": len(w), "actions": dict(sorted(c.items())), "reserve_moy": round(sum(x["troops"] / max(1, x["maxTroops"]) for x in w) / max(1, len(w)), 2), "or_moy": round(sum(x["gold"] for x in w) / max(1, len(w))),
            "eco_fin": {k: u.get(k, 0) for k in ("City", "Port", "Factory", "Defense Post")}, "tuiles_fin": w[-1]["tiles"] if w else None, "pas_transport": sum(1 for x in w if x["units"].get("Transport", 0) > 0)}


def main(nmax):
    summ = json.loads((DM / "summary_e08.json").read_text()); rows = []; tot = {"e08": collections.Counter(), "v5": collections.Counter()}
    for s in summ:
        if not (s["fidele_a_l_eval"] and s["fin"] == "dead"): continue
        q = DM / f"v5_{s['id']}.json"
        if not q.exists(): continue
        a = [x for x in json.loads((DM / s["fichier"]).read_text())["trajectoire"] if "tick" in x]; b = [x for x in json.loads(q.read_text())["trajectoire"] if "tick" in x]
        n = min(len(a), nmax); r = {"id": s["id"], "carte": s["carte"], "N": n, "e08": prof(a, n), "v5": prof(b, n)}; rows.append(r)
        for k in ("e08", "v5"): tot[k].update(r[k]["actions"])
    (DM / f"actions_fenetre_{nmax}.json").write_text(json.dumps({"parties": rows, "total": {k: dict(v) for k, v in tot.items()}}, indent=1))
    for r in rows: print(r["id"], r["carte"][:5], "N", r["N"], "\n  e08", json.dumps(r["e08"]), "\n  v5 ", json.dumps(r["v5"]))
    print("TOTAL e08", dict(tot["e08"])); print("TOTAL v5 ", dict(tot["v5"]))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 150)
