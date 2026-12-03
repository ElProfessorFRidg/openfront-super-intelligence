"""Comparaison a APPARITION EGALE (lecture seule) : e08 (rejeu fidele de la partie de mort) vs v5 place sur la meme apparition (swap_v5_at_e08spawn_<id>.json), meme graine moteur.
Fenetre = 200 premieres decisions (ou moins si l'un meurt) ; et decisions passees sous attaque entrante sur toute la fenetre commune.
Comptes bruts d'actions EMISES, reserve troupes/max, troupes moyennes, chutes de troupes > 40 % sans attaque entrante (envois propres).
Usage : python ofsi/rl2/diag_deaths_samespawn.py"""
import json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"
T = lambda f: [x for x in json.loads(pathlib.Path(f).read_text())["trajectoire"] if "tick" in x]
drops = lambda tr: sum(1 for p, x in zip(tr, tr[1:]) if p["troops"] > 0 and x["troops"] < 0.6 * p["troops"] and not x["inc"] and x["tiles"] >= 0.95 * p["tiles"])


def main(W=200):
    S = {s["id"]: s for s in json.loads((DM / "summary_e08.json").read_text()) if s["fidele_a_l_eval"] and s["fin"] == "dead"}
    rows = []; tot = {"e08": collections.Counter(), "v5_meme_apparition": collections.Counter()}; agg = collections.Counter()
    for i, s in sorted(S.items()):
        q = DM / f"swap_v5_at_e08spawn_{i}.json"
        if not q.exists(): continue
        a = T(DM / s["fichier"]); b = T(q); nc = min(len(a), len(b)); n = min(nc, W); A, B = a[:n], b[:n]
        r = {"id": i, "carte": s["carte"], "bots": s["bots"], "fenetre": n, "fenetre_commune": nc}
        for k, X, full in (("e08", A, a[:nc]), ("v5_meme_apparition", B, b[:nc])):
            c = collections.Counter(t for x in X for t in x["acts"]); tot[k].update(c)
            r[k] = {"actions": dict(sorted(c.items())), "reserve_moy": round(sum(x["troops"] / max(1, x["maxTroops"]) for x in X) / n, 2), "troupes_moy": round(sum(x["troops"] for x in X) / n),
                    "chutes_40": drops(X), "tuiles_d100": X[min(99, n - 1)]["tiles"], "decisions_sous_attaque_fenetre_commune": sum(1 for x in full if x["inc"])}
            agg[k + "_sous_attaque"] += r[k]["decisions_sous_attaque_fenetre_commune"]; agg[k + "_reserve_x_n"] += r[k]["reserve_moy"] * n; agg[k + "_chutes"] += r[k]["chutes_40"]
        agg["n"] += n; rows.append(r)
    out = {"parties": rows, "total_actions": {k: dict(v) for k, v in tot.items()}, "agregats": dict(agg)}
    (DM / "same_spawn_summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["total_actions"])); print(json.dumps(out["agregats"]))


if __name__ == "__main__":
    main()
