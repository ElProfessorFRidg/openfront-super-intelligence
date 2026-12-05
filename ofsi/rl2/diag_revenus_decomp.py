"""Decomposition arithmetique de l'ecart d'or par source, a partir de reports/diag_revenus/summary.json (totaux par paire). Aucune inference statistique.
Ecart = gagne(v5 ou 2e terme) - gagne(e08 ou 1er terme) ; part de chaque source dans l'ecart ; revenu par decision ; et, pour le commerce, decomposition
ecart = (nb de pas avec paiement) x (paiement moyen par pas) : effet de FREQUENCE et effet de MONTANT (a montant moyen du 2e terme / a frequence du 1er).
Usage : python ofsi/rl2/diag_revenus_decomp.py -> reports/diag_revenus/decomposition.json"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; RV = ROOT / "reports/diag_revenus"
SRC = ("commerce", "trains", "piraterie", "travail_formule", "autres_inferes")


def main():
    S = json.loads((RV / "summary.json").read_text())["totaux"]; out = {}
    for pair, t in S.items():
        a, b = t["e08"], t["v5"]; da, db = a["decisions"], b["decisions"]
        gap = b["gagne_total"] - a["gagne_total"]
        row = {"parties": a["parties"], "decisions_1er": da, "decisions_2e": db, "gagne_1er": a["gagne_total"], "gagne_2e": b["gagne_total"], "ecart_total": gap,
               "par_decision_1er": round(a["gagne_total"] / da), "par_decision_2e": round(b["gagne_total"] / db), "sources": {}}
        for k in SRC:
            ga, gb = a["gagne_" + k], b["gagne_" + k]
            row["sources"][k] = {"1er": ga, "2e": gb, "ecart": gb - ga, "part_de_l_ecart": round((gb - ga) / gap, 4) if gap else None, "par_decision_1er": round(ga / da), "par_decision_2e": round(gb / db)}
        na, nb = a["paiements_n"], b["paiements_n"]; ma = a["gagne_commerce"] / na if na else 0; mb = b["gagne_commerce"] / nb if nb else 0
        row["commerce"] = {"pas_avec_paiement_1er": na, "pas_avec_paiement_2e": nb, "montant_moyen_par_pas_1er": round(ma), "montant_moyen_par_pas_2e": round(mb),
                           "effet_frequence_(nb2-nb1)*montant2": round((nb - na) * mb), "effet_montant_nb1*(montant2-montant1)": round(na * (mb - ma)),
                           "navire_decisions_1er": a["navire_decisions"], "navire_decisions_2e": b["navire_decisions"], "or_par_navire_decision_1er": round(a["gagne_commerce"] / max(1, a["navire_decisions"])), "or_par_navire_decision_2e": round(b["gagne_commerce"] / max(1, b["navire_decisions"])),
                           "decisions_avec_port_1er": a["decisions_avec_port"], "decisions_port_sans_navire_1er": a["decisions_port_sans_navire"], "decisions_avec_port_2e": b["decisions_avec_port"], "decisions_port_sans_navire_2e": b["decisions_port_sans_navire"]}
        out[pair] = row
    (RV / "decomposition.json").write_text(json.dumps(out, indent=1))
    for pair, r in out.items():
        print(pair, "ecart", r["ecart_total"], "par decision", r["par_decision_1er"], "->", r["par_decision_2e"], {k: (v["ecart"], v["part_de_l_ecart"]) for k, v in r["sources"].items()})
        print("   commerce", json.dumps(r["commerce"]))


if __name__ == "__main__":
    main()
