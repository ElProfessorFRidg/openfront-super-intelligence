"""Resume par partie des rejeux e08 (diag_deaths.py) : fidelite a l'evaluation publiee, pic de territoire, economie, or moyen, reserve, tueur (attaquant principal des 15 dernieres decisions) et son historique.
Lecture seule. Usage : python ofsi/rl2/diag_deaths_summary.py [prefixe=e08] [ids]"""
import sys, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]; DM = ROOT / "reports/diag_morts"
ECO = lambda u: u.get("City", 0) + u.get("Port", 0) + u.get("Factory", 0)


def summary(path, bench):
    d = json.loads(pathlib.Path(path).read_text()); tr = [x for x in d["trajectoire"] if "tick" in x]; r = d["resultat"]; i = d["spec"]["_id"]
    B = {p["spec"]["_id"]: p for p in json.loads((ROOT / bench).read_text())["parties"]}
    fid = (r["steps"] == B[i]["steps"] and r["tick"] == B[i]["tick"] and r["tuiles_hist"] == B[i]["tuiles_hist"])
    peak = max(tr, key=lambda x: x["tiles"]); kill = {}
    for x in tr[-15:]:
        for f in x["inc"]: kill[f[0]] = kill.get(f[0], 0) + f[1]
    k = max(kill, key=kill.get) if kill else None
    first_k = next((x for x in tr if any(f[0] == k for f in x["inc"])), None)
    kinfo = next((f for x in tr[-15:] for f in x["inc"] if f[0] == k), None)
    # plateau final : decisions consecutives a tuiles constantes avant la chute finale
    return {"id": i, "carte": d["spec"]["map"], "bots": d["spec"]["bots"], "fichier": pathlib.Path(path).name, "fidele_a_l_eval": fid, "fin": r["end"], "decisions": r["steps"], "tick": r["tick"],
            "spawn": (d.get("integrite") or {}).get("spawn_acceptee"), "pic_tuiles": peak["tiles"], "pic_tick": peak["tick"], "eco_max": max(ECO(x["units"]) for x in tr),
            "eco_a_t3000": next((ECO(x["units"]) for x in tr if x["tick"] >= 3000), None), "or_moyen": round(sum(x["gold"] for x in tr) / len(tr)), "or_max": max(x["gold"] for x in tr),
            "troupes_sur_max_moy": round(sum(x["troops"] / max(1, x["maxTroops"]) for x in tr) / len(tr), 2), "tueur": k, "tueur_type_troupes_tuiles": (kinfo[2:] if kinfo else None),
            "tueur_premiere_attaque_tick": first_k["tick"] if first_k else None, "pas_attaque_par_tueur": sum(1 for x in tr if any(f[0] == k for f in x["inc"])),
            "tueur_cible_par_moi": sum(1 for x in tr if any(o[0] == k for o in x["out"])), "pas_avec_transport_pct": round(100 * sum(1 for x in tr if x["units"].get("Transport", 0) > 0) / len(tr))}


if __name__ == "__main__":
    pre = sys.argv[1] if len(sys.argv) > 1 else "e08"; bench = {"e08": "benchmarks/sel_sg_it1_e08_n30.json", "v5": "benchmarks/long_v5_n30.json"}[pre]
    out = []
    for p in sorted(DM.glob(f"{pre}_*.json"), key=lambda p: (int(p.stem.split("_")[1]), p.stem)):
        if len(p.stem.split("_")) > 3 or not p.stem.split("_")[1].isdigit(): continue
        s = summary(p, bench); out.append(s); print(json.dumps(s))
    (DM / f"summary_{pre}.json").write_text(json.dumps(out, indent=1))
