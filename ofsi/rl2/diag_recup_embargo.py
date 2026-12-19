"""Audit des EMBARGO_ALL_ON du benchmark (docs/DIAGNOSTIC_RECUPERATION.md § 0.10) a partir des rejeux traces trace_<id>.json (porte P2) :
pour chaque emission, phase, indice de sous-action, masque (canEmbargoAll), distributions des 3 sous-actions, autres ordres, et etat commercial de -15 a +15 decisions
(or, or commercial cumule, partenaires, navires de commerce, embargos d'e08 / contre e08). -> reports/diag_recuperation/embargo_audit.json
Usage : python ofsi/rl2/diag_recup_embargo.py --ids 15,58"""
import json, pathlib, argparse
OUT = pathlib.Path(__file__).resolve().parents[2] / "reports/diag_recuperation"


def audit(i, W=15):
    d = json.loads((OUT / f"trace_{i}.json").read_text()); L = {x["s"]: x for x in d["log"]}; T = {r["s"]: r for r in d["trace"]}; res = []
    for s, x in sorted(L.items()):
        idx = [j for j, o in enumerate(x["acts"]) if o["type"] == "EMBARGO_ALL_ON"]
        if not idx: continue
        r = T.get(s) or {}
        # le decodage s'arrete au premier STOP : l'indice de sous-action d'un ordre = sa position dans la liste des ordres emis (model.act)
        sub = idx[0]; dist = (r.get("dist_agent") or [])
        p_emis = next((p for t, p in (dist[sub]["types_top"] if sub < len(dist) else []) if t == "EMBARGO_ALL_ON"), None)
        fen = []
        for k in range(s - W, s + W + 1):
            y = L.get(k); q = T.get(k) or {}
            if not y: continue
            fen.append({"s": k, "tick": y["tick"], "tuiles": y["tiles"], "troupes": y["troops"], "or": y["gold"], "navires_commerce": (y["units"] or {}).get("Trade Ship", 0),
                        "or_commercial_cumule": y["tradeGold"], "partenaires": y["partners"], "embargos": q.get("embargos"),
                        "moteur_tradeGold": (q.get("joueur_moteur") or {}).get("tradeGold"), "moteur_goldEarned": (q.get("joueur_moteur") or {}).get("goldEarned"), "ordres": [o["type"] for o in y["acts"]]})
        res.append({"id": i, "s": s, "tick": x["tick"], "phase_apparition": x["spawn"], "sous_action": sub, "autres_ordres": [o["type"] for j, o in enumerate(x["acts"]) if j != sub],
                    "type_autorise": "EMBARGO_ALL_ON" in (r.get("types_autorises") or []), "canEmbargoAll": (r.get("self") or {}).get("canEmbargoAll"),
                    "p_type_a_la_sous_action": p_emis, "distributions": dist, "intents": r.get("intents"), "etat": r.get("self"), "fenetre": fen})
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ids", default="15,58"); a = ap.parse_args()
    out = {str(i): audit(int(i)) for i in a.ids.split(",")}
    (OUT / "embargo_audit.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for i, L in out.items():
        for e in L:
            print("id", i, "s", e["s"], "tick", e["tick"], "spawn", e["phase_apparition"], "sous_action", e["sous_action"], "p", e["p_type_a_la_sous_action"], "autorise", e["type_autorise"], "autres", e["autres_ordres"])
            for f in e["fenetre"]:
                print("  ", f["s"], "t", f["tuiles"], "tr", f["troupes"], "or", f["or"], "TS", f["navires_commerce"], "tg", f["or_commercial_cumule"], "mtg", f["moteur_tradeGold"], "earned", f["moteur_goldEarned"], "part", f["partenaires"], "emb", f["embargos"], f["ordres"])


if __name__ == "__main__":
    main()
