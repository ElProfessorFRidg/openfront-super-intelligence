"""Verdict R2 (CONFIRMATION, docs/PREREGISTRATION_R2.md) : F = v5 a plancher de reserve double (reserve5:1.3:0.30) contre v5, 1 260 paires neuves (bloc 201 M). Plan fige, empreinte PLAN_SHA256.
Usage : r2_verdict.py --plan | --selftest | --puissance | --bruts reports/r2/bruts --prov reports/r2/provenance.json --out reports/r2/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

Refus, BASE = S.Refus, S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil")},
        "schema": "ofsi-prereg-r2-1", "document": "docs/PREREGISTRATION_R2.md", "seed0": 201000000, "games": 630, "n": 1260, "version": "0eca405c7ed7", "paquet": 15,
        "agents": {"V": "teacher5", "F": "reserve5:1.3:0.30"},
        "survie": {"ic95_bas_sup_pts": 0.0, "ecart_min_pts": 3.0}, "victoires": {"ic95_bas_sup_pts": -5.0},
        "regle": "CONFIRMEE si survie ET victoires ; SURVIE_SEULE si survie seulement ; NON_CONFIRMEE sinon. Les deux criteres sont obligatoires : aucune correction de multiplicite."}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEY = {"survie": "survit", "victoires": "win"}


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    if set(p) != {f"r2_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
    for i in range(NP):
        w = {p[f"r2_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def decision(s_diff, s_bas, v_bas):
    if not (s_bas > PLAN["survie"]["ic95_bas_sup_pts"] and s_diff >= PLAN["survie"]["ecart_min_pts"] - 1e-9): return "NON_CONFIRMEE"
    return "CONFIRMEE" if v_bas > PLAN["victoires"]["ic95_bas_sup_pts"] else "SURVIE_SEULE"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    W = with_plan(S.seeds); r = {k: S.pair(arms["F"], arms["V"], f) for k, f in KEY.items()}
    d = decision(r["survie"]["diff_pts"], r["survie"]["ic95_pts"][0], r["victoires"]["ic95_pts"][0]); fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "type": "CONFIRMATION", "decision": d, "F_contre_V": r, "fins": fins,
            "cellules": {str(b): {k: S.pair(arms["F"], arms["V"], f, lambda s: W[s] == b) for k, f in KEY.items()} for b in PLAN["bots"]}}


def load(a, docs): return with_plan(S.load, a, docs)


def puissance(tirages=3000):
    """Discordances observees dans R1 (18,5 % en survie, 40 % en victoires), criteres supposes independants, niveaux R1 de v5 (84,8 % et 30,7 %)."""
    import numpy as np
    r = np.random.default_rng(0); n = PLAN["n"]
    def tire(d, e, p):
        m = r.multinomial(n, [(d + e) / 2, (d - e) / 2, p - (d - e) / 2, 1 - p - (d + e) / 2], tirages); out = []
        for a, b, c, z in m.tolist(): out.append((100 * (a - b) / n, 100 * float(S.P.newcombe_paired(c, a, b, z)[-2])))
        return out
    res = {}
    for s, v in ((0, 0), (4, 0), (5, 0), (8, 0), (8, -.7), (8, -2.2), (8, -5)):
        x = [decision(a[0], a[1], b[1]) for a, b in zip(tire(.185, s / 100, .848), tire(.40, v / 100, .307))]; res[f"survie {s:+}, victoires {v:+}"] = {k: round(x.count(k) / tirages, 3) for k in ("CONFIRMEE", "SURVIE_SEULE", "NON_CONFIRMEE")}
    return res


def selftest():
    W = with_plan(S.seeds)
    def arm(a, sv, q): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": i % 20 < sv, "win": i % 20 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(f): return verdict({a: load(a, [arm(a, *q)]) for a, q in (("V", (16, 6)), ("F", f))})
    P = {f"r2_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w"} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(**k):
        q = copy.deepcopy(P); q["r2_F_p03"].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def casse(f):
        d = arm("F", 17, 6); f(d)
        try: load("F", [d]); return False
        except Refus: return True
    ok = {"n": len(W) == 1260 and sum(b == 20 for b in W.values()) == 630 and min(W) == "bg201000001" and max(W) == "bg201001260", "confirmee": lit((17, 6))["decision"] == "CONFIRMEE", "nul": lit((16, 6))["decision"] == "NON_CONFIRMEE", "victoires_perdues": lit((17, 5))["decision"] == "SURVIE_SEULE", "signe": lit((17, 6))["F_contre_V"]["survie"]["diff_pts"] == 5.0,
          "seuils": [decision(*x) for x in ((3, .1, -4.9), (2.9, .1, 0), (5, 0, 0), (5, 1, -5), (9, 4, -5.1))] == ["CONFIRMEE", "NON_CONFIRMEE", "NON_CONFIRMEE", "SURVIE_SEULE", "SURVIE_SEULE"], "s1_intact": S.PLAN is BASE,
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
        D = {k: [json.loads((pathlib.Path(a.bruts) / f"r2_{k}_p{i:02d}.json").read_text()) for i in range(NP)] for k in ARMS}
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, D[k]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    v["paquets_repris"] = [f"r2_{k}_p{i:02d}" for k in ARMS for i, d in enumerate(D[k]) if d["secondes"] < 300]
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
