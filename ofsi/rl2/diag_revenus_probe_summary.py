"""Synthese de la sonde d'apparition (reports/diag_revenus/probe_apparition/<ckpt>_<id>.json, 8 decisions par partie) : dans combien de parties la decision d'apparition (decision 0) emet EMBARGO_ALL_ON,
et quelle part des nations est sous embargo de l'agent apres 8 decisions. Comptes bruts. Usage : python ofsi/rl2/diag_revenus_probe_summary.py -> reports/diag_revenus/probe_summary.json"""
import json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]; RV = ROOT / "reports/diag_revenus"; P = RV / "probe_apparition"


def main():
    out = {}
    for nom in sorted({f.name.rsplit("_", 1)[0] for f in P.glob("*.json")}):
        rows = []
        for f in sorted(P.glob(f"{nom}_*.json"), key=lambda f: int(f.stem.rsplit("_", 1)[1])):
            d = json.loads(f.read_text()); T = d["trajectoire"]; a0 = next((x["acts"] for x in T if "acts" in x), []); E = [x for x in T if "emb" in x]
            e = E[-1]["emb"] if E else None
            rows.append({"id": d["spec"]["_id"], "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "acts_decision_0": a0, "embargo_all_on_au_spawn": "EMBARGO_ALL_ON" in a0,
                         "embargo_all_on_plus_tard": sum(1 for x in T[1:] if "EMBARGO_ALL_ON" in x.get("acts", [])),
                         "nations_listees": e and e["nat_listees"], "nations_embargo_par_moi": e and e["nat_embargo_par_moi"], "nations_commerce_possible": e and e["nat_commerce_possible"]})
        c = collections.Counter(r["carte"] for r in rows if r["embargo_all_on_au_spawn"])
        out[nom] = {"parties": len(rows), "embargo_all_on_au_spawn": sum(r["embargo_all_on_au_spawn"] for r in rows), "par_carte": dict(c), "details": rows,
                    "decision_0_distincts": dict(collections.Counter(",".join(r["acts_decision_0"]) for r in rows))}
        print(nom, "parties", len(rows), "EMBARGO_ALL_ON a la decision d'apparition :", out[nom]["embargo_all_on_au_spawn"], dict(c), out[nom]["decision_0_distincts"])
    (RV / "probe_summary.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
