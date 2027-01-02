"""Verdict R1 (CRIBLAGE, docs/PREREGISTRATION_R1.md) : v5 a reserve de defense augmentee contre v5 d'origine, 270 graines neuves (bloc 200 M). Plan fige, empreinte PLAN_SHA256.
Aucune conclusion de superiorite : le criblage choisit au plus un reglage a confirmer (bloc neuf, 1 080 paires).
Usage : r1_verdict.py --plan | --selftest | --puissance | --bruts reports/r1/bruts --prov reports/r1/provenance.json --out reports/r1/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

Refus, BASE = S.Refus, S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil")},
        "schema": "ofsi-prereg-r1-1", "document": "docs/PREREGISTRATION_R1.md", "seed0": 200000000, "games": 135, "n": 270, "version": "0eca405c7ed7", "paquet": 15,
        "agents": {"V": "teacher5", "M": "reserve5:2.0:0.15", "F": "reserve5:1.3:0.30"}, "candidats": ["M", "F"],
        "prometteur": {"survie_min_pts": 3.0, "victoires_min_pts": -4.0}, "abandon": {"survie_max_pts": 0.0, "victoires_sous_pts": -8.0},
        "choix": "parmi les PROMETTEUR : plus de survie, puis plus de victoires, puis M"}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEY = {"survie": "survit", "victoires": "win"}


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    if set(p) != {f"r1_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
    for i in range(NP):
        w = {p[f"r1_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def decision(sur, vic):
    p, q, e = PLAN["prometteur"], PLAN["abandon"], 1e-9
    if sur <= q["survie_max_pts"] + e or vic < q["victoires_sous_pts"] - e: return "ABANDON"
    return "PROMETTEUR" if sur >= p["survie_min_pts"] - e and vic >= p["victoires_min_pts"] - e else "AMBIGU"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    W = with_plan(S.seeds); res = {}; ps = {}
    for c in PLAN["candidats"]:
        r = {k: S.pair(arms[c], arms["V"], f) for k, f in KEY.items()}; r["decision"] = decision(r["survie"]["diff_pts"], r["victoires"]["diff_pts"])
        r["cellules"] = {str(b): {k: S.pair(arms[c], arms["V"], f, lambda s: W[s] == b)["diff_pts"] for k, f in KEY.items()} for b in PLAN["bots"]}
        for k in KEY: ps[c, k] = r[k]["p_exact"]
        res[c] = r
    run = 0.0
    for i, (c, k) in enumerate(sorted(ps, key=ps.get)): run = max(run, min(1.0, (len(ps) - i) * ps[c, k])); res[c][k]["p_holm"] = run
    ok = [c for c in PLAN["candidats"] if res[c]["decision"] == "PROMETTEUR"]
    fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "type": "CRIBLAGE (jamais une preuve de superiorite)", "candidats": res, "a_confirmer": max(ok, key=lambda c: (res[c]["survie"]["x"], res[c]["victoires"]["x"], c == "M")) if ok else None,
            "fins": fins, "totaux": {a: {k: sum(bool(g[f]) for g in arms[a].values()) for k, f in KEY.items()} for a in ARMS}}


def load(a, docs): return with_plan(S.load, a, docs)


def puissance(tirages=20000):
    """Simulation simple : discordance survie 12 %, victoires 35 % (ordre de grandeur suppose) ; survie et victoires independantes. Probabilite qu'UN candidat soit PROMETTEUR."""
    import numpy as np
    r = np.random.default_rng(0); n = PLAN["n"]
    def ecart(d, e): m = r.multinomial(n, [(d + e) / 2, (d - e) / 2, 1 - d], tirages); return 100 * (m[:, 0] - m[:, 1]) / n
    return {f"survie {s:+d}, victoires {v:+d}": round(float(np.mean([decision(a, b) == "PROMETTEUR" for a, b in zip(ecart(.12, s / 100), ecart(.35, v / 100))])), 3) for s, v in ((0, 0), (3, 0), (5, 0), (7, 0), (5, -4))}


def selftest():
    W = with_plan(S.seeds)
    def arm(a, sv, q): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": i % 10 < sv, "win": i % 10 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(m, f): return verdict({a: load(a, [arm(a, *q)]) for a, q in zip(ARMS, ((8, 5), m, f))})
    P = {f"r1_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w"} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(**k):
        q = copy.deepcopy(P); q["r1_M_p03"].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def casse(f):
        d = arm("M", 8, 5); f(d)
        try: load("M", [d]); return False
        except Refus: return True
    v = lit((9, 5), (8, 6))
    ok = {"n": len(W) == 270 and sum(b == 20 for b in W.values()) == 135, "prometteur": v["candidats"]["M"]["decision"] == "PROMETTEUR" and v["a_confirmer"] == "M", "abandon_nul": v["candidats"]["F"]["decision"] == "ABANDON", "choix": lit((9, 5), (10, 5))["a_confirmer"] == "F", "egalite": lit((9, 5), (9, 5))["a_confirmer"] == "M",
          "victoires_perdues": lit((9, 4), (8, 5))["a_confirmer"] is None, "seuils": [decision(*x) for x in ((3, -4), (2.9, 0), (3, -4.1), (0, 5), (5, -8.1))] == ["PROMETTEUR", "AMBIGU", "AMBIGU", "ABANDON", "ABANDON"], "diff": v["candidats"]["M"]["survie"]["diff_pts"] == 10.0, "s1_intact": S.PLAN is BASE,
          "refus_machine": refuse(worker="z"), "refus_version": refuse(version="z"), "refus_manquante": casse(lambda d: d["parties"].pop()), "refus_erreur": casse(lambda d: d["parties"][0].update(error="x")), "refus_agent": casse(lambda d: d.update(agent="teacher5"))}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser()
    for x in ("plan", "selftest", "puissance"): ap.add_argument("--" + x, action="store_true")
    for x in ("bruts", "prov", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.puissance: print(json.dumps(puissance(), indent=1)); return 0
    if a.selftest: return selftest()
    try:
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, [json.loads((pathlib.Path(a.bruts) / f"r1_{k}_p{i:02d}.json").read_text()) for i in range(NP)]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
