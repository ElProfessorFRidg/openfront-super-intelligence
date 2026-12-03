"""Temoins de bruit de decodage sur partie ENTIERE (lecture seule des rejeux rng_e08_<id>_s<graine>.json) : e08, meme graine moteur, meme apparition (argmax deterministe),
autre graine de decodage (1, 2) ; horizon de suivi = mort d'origine + 200 decisions (<= 800). Met en regard l'echange d'apparition (swap_summary.json).
Usage : python ofsi/rl2/diag_deaths_rng.py"""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"


def main():
    rows = []
    for p in sorted(DM.glob("rng_e08_*_s*.json")):
        m = re.match(r"rng_e08_(\d+)_s(\d+)", p.stem); d = json.loads(p.read_text()); tr = [x for x in d["trajectoire"] if "tick" in x]
        rows.append({"id": int(m.group(1)), "graine_decodage": int(m.group(2)), "apparition": (d.get("integrite") or {}).get("spawn_acceptee"), "fin": d["resultat"]["end"], "decisions": d["resultat"]["steps"], "tuiles_fin": tr[-1]["tiles"] if tr else 0})
    swap = {(r["id"], r["agent"]): r for r in json.loads((DM / "swap_summary.json").read_text())}
    D = {q["spec"]["_id"]: q["steps"] for q in json.loads((ROOT / "benchmarks/sel_sg_it1_e08_n30.json").read_text())["parties"]}
    def alive_at(r, h): return None if r is None else bool(r["fin"] != "dead" or r["decisions"] > h)      # vivant a la decision h (horizon commun = mort d'origine + 200, <= 800)
    ids = sorted({r["id"] for r in rows}); tab = []
    for i in ids:
        R = [r for r in rows if r["id"] == i]
        tab.append({"id": i, "rng_survie": sum(r["fin"] != "dead" for r in R), "rng_n": len(R), "rng_fins": [(r["fin"], r["decisions"]) for r in R],
                    "horizon_commun": min(D[i] + 200, 800), "e08_a_apparition_v5_vivant": alive_at(swap.get((i, "e08")), min(D[i] + 200, 800)), "v5_a_apparition_e08_vivant": alive_at(swap.get((i, "v5")), min(D[i] + 200, 800))})
    (DM / "rng_summary.json").write_text(json.dumps({"rejeux": rows, "tableau": tab}, indent=1))
    for t in tab: print(json.dumps(t))


if __name__ == "__main__":
    main()
