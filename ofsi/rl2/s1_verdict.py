"""Verdict S1 (CRIBLAGE, docs/PREREGISTRATION_S1.md) : it5 + v5 hybride contre v5 et it5, 270 graines du bloc 85 M. Plan fige, empreinte PLAN_SHA256.
Aucune conclusion de superiorite : le criblage choisit seulement quel candidat merite une confirmation (bloc neuf, 1 080 paires).
Usage : s1_verdict.py --plan | --selftest | --a it5.json --b v5.json --open open.json --guard guard.json --out reports/s1/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import power as P

CK = "runs/_snap/spawn_it5_last.pt"
PLAN = {
    "schema": "ofsi-prereg-s1-1", "document": "docs/PREREGISTRATION_S1.md", "seed0": 85000000, "map": "NorthAmerica", "bots": [20, 100], "difficulty": "Medium", "games": 135, "n": 270, "horizon": 2500,
    "profil": {"obs_profile": "v3", "spawnfeat": "share", "fracs": "fine"}, "checkpoint_sha256": "d0533cf1fa4c663ba898d20e894fdebd3a5e9d232fd38affa6371fde820454fa",
    "agents": {"A": f"spawngreedy:{CK}", "B": "teacher5", "OPEN": f"open5:300:{CK}", "GUARD": f"guard5:0.3:1.5:10:{CK}"},
    "candidats": ["OPEN", "GUARD"], "alpha_holm": 0.05,
    "prometteur": {"survie_vs_v5_min_pts": -5.0, "victoires_vs_it5_min_pts": -3.0, "victoires_vs_v5_min_pts": 0.0},
    "abandon": {"survie_vs_v5_sous_pts": -10.0, "victoires_vs_v5_sous_pts": -5.0},
    "choix": "parmi les PROMETTEUR : plus de victoires, puis plus de survie, puis OPEN",
}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Refus(Exception): pass


def seeds(): return {f"bg{PLAN['seed0'] + k:08d}": (PLAN["bots"][0] if k <= PLAN["games"] else PLAN["bots"][1]) for k in range(1, PLAN["n"] + 1)}


def load(arm, docs):
    """docs : un ou plusieurs fichiers eval_big (paquets) du meme bras -> {graine: partie}. Refus sur toute incoherence."""
    want, out = seeds(), {}
    for d in docs:
        if d.get("agent") != PLAN["agents"][arm] or d.get("horizon") != PLAN["horizon"]: raise Refus(f"{arm} : agent/horizon hors plan")
        if {k: d.get(k) for k in PLAN["profil"]} != PLAN["profil"]: raise Refus(f"{arm} : profil hors plan")
        for g in d["parties"]:
            s = g["spec"]; sd = s["_seed"]
            if "error" in g: raise Refus(f"{arm} : {sd} en erreur technique")
            if sd not in want or s["bots"] != want[sd] or s["map"] != PLAN["map"] or s["difficulty"] != PLAN["difficulty"]: raise Refus(f"{arm} : {sd} hors plan")
            if sd in out: raise Refus(f"{arm} : {sd} en double")
            out[sd] = g
    if set(out) != set(want): raise Refus(f"{arm} : {len(set(want) - set(out))} graines absentes")
    return out


def pair(x, y, key, keep=None):
    n = [0, 0, 0, 0]
    for s in x:
        if keep and not keep(s): continue
        n[(0 if x[s][key] else 2) + (0 if y[s][key] else 1)] += 1
    n11, n10, n01, n00 = n; N = sum(n); ci = P.newcombe_paired(n11, n10, n01, n00)
    return {"n": N, "x": n11 + n10, "y": n11 + n01, "diff_pts": round(100 * (n10 - n01) / N, 3), "ic95_pts": [round(100 * float(c), 2) for c in ci[-2:]], "discordantes": [n10, n01], "p_exact": P.mcnemar_exact_p(n10, n01)}


def verdict(arms):
    ad = {a: {g["integrite"]["code"].get("adapter_sha256") for g in v.values()} for a, v in arms.items()}
    if len(set.union(*ad.values())) != 1 or None in set.union(*ad.values()): raise Refus(f"adaptateur different ou inconnu : {ad}")
    res, ps = {}, {}; W = seeds()
    for c in PLAN["candidats"]:
        r = {f"{k}_vs_{n}": pair(arms[c], arms[b], key) for b, n in (("B", "v5"), ("A", "it5")) for k, key in (("survie", "survit"), ("victoires", "win"))}
        for k, v in r.items(): ps[c + ":" + k] = v["p_exact"]
        p, q = PLAN["prometteur"], PLAN["abandon"]; e = 1e-9
        if r["survie_vs_v5"]["diff_pts"] < q["survie_vs_v5_sous_pts"] - e or r["victoires_vs_v5"]["diff_pts"] < q["victoires_vs_v5_sous_pts"] - e: r["decision"] = "ABANDON"
        elif r["survie_vs_v5"]["diff_pts"] >= p["survie_vs_v5_min_pts"] - e and r["victoires_vs_it5"]["diff_pts"] >= p["victoires_vs_it5_min_pts"] - e and r["victoires_vs_v5"]["diff_pts"] >= p["victoires_vs_v5_min_pts"] - e: r["decision"] = "PROMETTEUR"
        else: r["decision"] = "AMBIGU"
        d = [g.get("agent_diag") or {} for g in arms[c].values()]; n = sum(x.get("decisions", 0) for x in d); r["part_decisions_v5"] = round(sum(x.get("v5", 0) for x in d) / n, 4) if n else None
        r["cellules"] = {str(b): {f"{k}_vs_{nm}": pair(arms[c], arms[y], key, lambda s: W[s] == b)["diff_pts"] for y, nm in (("B", "v5"), ("A", "it5")) for k, key in (("survie", "survit"), ("victoires", "win"))} for b in PLAN["bots"]}
        res[c] = r
    order = sorted(ps, key=ps.get); m = len(order); run = 0.0; adj = {}
    for i, k in enumerate(order): run = max(run, min(1.0, (m - i) * ps[k])); adj[k] = run
    for k, v in adj.items(): c, t = k.split(":"); res[c][t]["p_holm"] = v
    ok = [c for c in PLAN["candidats"] if res[c]["decision"] == "PROMETTEUR"]
    best = max(ok, key=lambda c: (res[c]["victoires_vs_v5"]["x"], res[c]["survie_vs_v5"]["x"], c == "OPEN")) if ok else None
    ends = {a: {} for a in arms}
    for a, v in arms.items():
        for g in v.values(): ends[a][g["end"]] = ends[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "type": "CRIBLAGE (jamais une preuve de superiorite)", "candidats": res, "a_confirmer": best, "fins": ends, "reference_it5_vs_v5": {k: pair(arms["A"], arms["B"], key) for k, key in (("survie", "survit"), ("victoires", "win"))}}


def selftest():
    import copy
    def arm(a, fs, fw): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": fs(i), "win": fw(i), "end": "win" if fw(i) else "dead", "agent_diag": {"decisions": 10, "v5": 3}, "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(seeds().items())]}
    D = {"A": arm("A", lambda i: i % 3 != 0, lambda i: i % 3 == 1), "B": arm("B", lambda i: i % 7 != 0, lambda i: i % 4 == 1), "OPEN": arm("OPEN", lambda i: i % 7 != 0, lambda i: i % 3 == 1), "GUARD": arm("GUARD", lambda i: i % 3 != 0, lambda i: i % 3 == 1)}
    v = verdict({a: load(a, [d]) for a, d in D.items()}); ok = {"prometteur": v["candidats"]["OPEN"]["decision"] == "PROMETTEUR" and v["a_confirmer"] == "OPEN", "abandon": v["candidats"]["GUARD"]["decision"] == "ABANDON", "part": v["candidats"]["OPEN"]["part_decisions_v5"] == 0.3, "holm": all(x["p_holm"] >= x["p_exact"] for c in v["candidats"].values() for k, x in c.items() if "_vs_" in k)}
    def refuse(f):
        d = copy.deepcopy(D["A"]); f(d)
        try: load("A", [d]); return False
        except Refus: return True
    ok["refus_manquante"] = refuse(lambda d: d["parties"].pop()); ok["refus_erreur"] = refuse(lambda d: d["parties"][0].update(error="x")); ok["refus_agent"] = refuse(lambda d: d.update(agent="z")); ok["refus_double"] = refuse(lambda d: d["parties"].append(d["parties"][0]))
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--out")
    for x in ("a", "b", "open", "guard"): ap.add_argument("--" + x, nargs="+")
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try: v = verdict({k: load(k, [json.load(open(f)) for f in fs]) for k, fs in (("A", a.a), ("B", a.b), ("OPEN", a.open), ("GUARD", a.guard))})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
