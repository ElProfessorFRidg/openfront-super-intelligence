"""Portes de fidelite et mesures du diagnostic de recuperation (docs/DIAGNOSTIC_RECUPERATION.md § 0.4, § 0.8) -> reports/diag_recuperation/summary.json.
P1 (fidele_<id>) et P2 (trace_<id>) : meme fin, meme nombre de decisions, meme tick, meme tuiles_hist que le benchmark.
P3 (cf_<id>_k<K>_<bras>) : etats vus aux decisions s <= K (tick, tuiles, troupes, or, unites) identiques a ceux du rejeu fidele.
Mesures par rejeu d'intervention (fenetre K .. fin du suivi) : fin, decision de mort, survie, reconquete (>= 100 tuiles 25 decisions consecutives, si < 100 tuiles a K), chute evitee
(jamais <= 100 tuiles, si > 100 a K), troupes engagees (ATTACK_*, BOAT, DONATE_TROOPS), variations de troupes et d'or, tuiles finales / max, ordres par type, secondes."""
import json, pathlib, re, sys
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2.diag_recup_jobs import OUT, bench, points

KEYS = ("tick", "tiles", "troops", "gold", "units")


def gate_bench(d, b):
    r = d["resultat"]; ok = r["end"] == b["end"] and r["steps"] == b["steps"] and r["tick"] == b["tick"] and r["tuiles_hist"] == b["tuiles_hist"]
    return {"ok": ok, "fin": [r["end"], b["end"]], "decisions": [r["steps"], b["steps"]], "tick": [r["tick"], b["tick"]], "tuiles_hist_identique": r["tuiles_hist"] == b["tuiles_hist"]}


def gate_prefix(d, ref, K):
    a = {x["s"]: x for x in d["log"]}; b = {x["s"]: x for x in ref["log"]}; n = 0
    for s in range(0, K + 1):
        if s not in b: break
        if s not in a or any(a[s].get(k) != b[s].get(k) for k in KEYS): return {"ok": False, "premiere_difference": s, "compares": n}
        n += 1
    return {"ok": n == K + 1, "compares": n}


def measures(d, K):
    L = [x for x in d["log"] if x["s"] >= K]; r = d["resultat"]; post = d.get("post") or {}; ps = post.get("self") or {}
    t0 = L[0]["tiles"] if L else None
    tiles = [x["tiles"] for x in L] + ([ps.get("tiles")] if ps.get("tiles") is not None else [])
    run, best, rec = 0, 0, False
    for t in tiles:
        run = run + 1 if (t or 0) >= 100 else 0; best = max(best, run)
    if t0 is not None and t0 < 100: rec = best >= 25
    eng = Counter(); typ = Counter()
    for x in L:
        for o in x["acts"]:
            typ[o["type"]] += 1
            if o.get("troupes") and o["type"] in ("ATTACK_NEUTRAL", "ATTACK_PLAYER", "BOAT", "DONATE_TROOPS"): eng[o["type"]] += o["troupes"]
    alive_end = r["end"] != "dead"
    return {"fin": r["end"], "decisions": r["steps"], "tick_fin": r["tick"], "mort_a": (r["steps"] if r["end"] == "dead" else None), "decisions_suivies": r["steps"] - K,
            "survie": alive_end, "survie_partie_terminee": r["end"] in ("win", "loss_winner_other"), "tuiles_K": t0, "troupes_K": L[0]["troops"] if L else None, "or_K": L[0]["gold"] if L else None,
            "reconquete": (rec if (t0 is not None and t0 < 100) else None), "plus_longue_serie_ge100": best, "chute_evitee": ((min(t for t in tiles if t is not None) > 100) if (t0 is not None and t0 > 100) else None),
            "tuiles_fin": (ps.get("tiles") if ps else 0) if alive_end else 0, "tuiles_max_apres_K": max([t for t in tiles if t is not None] or [0]),
            "troupes_engagees": dict(eng), "troupes_engagees_total": sum(eng.values()), "delta_troupes": ((ps.get("troops") or 0) - L[0]["troops"]) if (alive_end and L and ps) else None,
            "delta_or": ((ps.get("gold") or 0) - L[0]["gold"]) if (alive_end and L and ps) else None, "ordres": dict(typ), "secondes": d.get("secondes")}


def main():
    B = bench(); out = {"P1": {}, "P2": {}, "P3": {}, "points": {}, "interventions": {}, "agregats": {}}
    for f in sorted(OUT.glob("fidele_*.json")):
        m = re.match(r"fidele_(\d+)\.json$", f.name)
        if not m: continue
        i = int(m.group(1)); d = json.loads(f.read_text()); out["P1"][i] = gate_bench(d, B[i]); out["points"][i] = points(i, B)
    for f in sorted(OUT.glob("trace_*.json")):
        m = re.match(r"trace_(\d+)\.json$", f.name)
        if m: i = int(m.group(1)); out["P2"][i] = gate_bench(json.loads(f.read_text()), B[i])
    refs = {}
    for f in sorted(OUT.glob("cf_*.json")):
        m = re.match(r"cf_(\d+)_k(\d+)_(v5s\d|e08r\d)\.json$", f.name)
        if not m: continue
        i, K, arm = int(m.group(1)), int(m.group(2)), m.group(3)
        if i not in refs: refs[i] = json.loads((OUT / f"fidele_{i}.json").read_text())
        d = json.loads(f.read_text()); key = f"{i}_k{K}_{arm}"
        out["P3"][key] = gate_prefix(d, refs[i], K); out["interventions"][key] = measures(d, K)
        g = out["agregats"].setdefault(f"{i}_k{K}_{arm[:3]}", {"n": 0, "survie": 0, "reconquete": 0, "chute_evitee": 0, "morts_a": [], "tuiles_fin": [], "troupes_engagees": [], "P3_ok": 0})
        mm = out["interventions"][key]; g["n"] += 1; g["survie"] += int(mm["survie"]); g["reconquete"] += int(bool(mm["reconquete"])); g["chute_evitee"] += int(bool(mm["chute_evitee"]))
        g["morts_a"].append(mm["mort_a"]); g["tuiles_fin"].append(mm["tuiles_fin"]); g["troupes_engagees"].append(mm["troupes_engagees_total"]); g["P3_ok"] += int(out["P3"][key]["ok"])
    for i, ref in refs.items():                                  # reference : e08 d'origine (rejeu fidele) sur la meme fenetre
        for k in sorted({int(kk.split("_k")[1].split("_")[0]) for kk in out["interventions"] if kk.startswith(f"{i}_k")}):
            out["interventions"][f"{i}_k{k}_origine"] = measures(ref, k)
    (OUT / "summary.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("P1", {i: g["ok"] for i, g in out["P1"].items()}); print("P2", {i: g["ok"] for i, g in out["P2"].items()})
    print("P3", sum(g["ok"] for g in out["P3"].values()), "/", len(out["P3"])); print("points", out["points"])
    for k, g in sorted(out["agregats"].items()): print(k, {x: g[x] for x in ("n", "survie", "reconquete", "chute_evitee", "morts_a", "tuiles_fin", "P3_ok")})


if __name__ == "__main__":
    main()
