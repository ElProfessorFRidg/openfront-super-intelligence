"""Echange d'apparition (lecture seule des rejeux `--spawn-at`) : e08 place sur l'apparition de v5 et v5 place sur celle d'e08, meme graine moteur.
Rapporte l'apparition effectivement acceptee (doit egaler la cible), l'issue a l'horizon de suivi (survie LOCALE), et la rapproche de l'issue d'origine.
Usage : python ofsi/rl2/diag_deaths_swap.py"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"


def main():
    e08 = {p["spec"]["_id"]: p for p in json.loads((ROOT / "benchmarks/sel_sg_it1_e08_n30.json").read_text())["parties"]}
    v5 = {p["spec"]["_id"]: p for p in json.loads((ROOT / "benchmarks/long_v5_n30.json").read_text())["parties"]}
    rows = []
    for p in sorted(DM.glob("swap_*_at_*.json")):
        d = json.loads(p.read_text()); i = d["spec"]["_id"]; who = "e08" if "swap_e08" in p.name else "v5"
        forced = next((x["spawn_force"] for x in d["trajectoire"] if "spawn_force" in x), None); acc = (d.get("integrite") or {}).get("spawn_acceptee")
        tr = [x for x in d["trajectoire"] if "tick" in x]; o = (e08 if who == "e08" else v5)[i]
        rows.append({"id": i, "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "agent": who, "apparition_cible": forced, "apparition_acceptee": [acc["x"], acc["y"]] if acc else None,
                     "apparition_ok": bool(acc and forced and [acc["x"], acc["y"]] == forced), "horizon_suivi": d["resultat"]["steps"] if d["resultat"]["end"] == "horizon" else None,
                     "fin": d["resultat"]["end"], "decisions": d["resultat"]["steps"], "tick_fin": d["resultat"]["tick"], "tuiles_fin": tr[-1]["tiles"] if tr else 0, "pic_tuiles": max((x["tiles"] for x in tr), default=0),
                     "origine_meme_agent": {"fin": o["end"], "decisions": o["steps"], "apparition": [o["spawn"]["x"], o["spawn"]["y"]] if o.get("spawn") else None}})
    (DM / "swap_summary.json").write_text(json.dumps(rows, indent=1))
    for r in rows: print(json.dumps(r))


if __name__ == "__main__":
    main()
