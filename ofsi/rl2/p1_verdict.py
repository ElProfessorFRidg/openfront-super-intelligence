"""Verdict P1 (docs/PREREGISTRATION_P1.md) : professeur d'it7 a reserve 0,30 (R) contre professeur actuel (P) et contre v5 (V), 900 graines neuves (bloc 202 M), trois bras. Plan fige, empreinte PLAN_SHA256.
Usage : p1_verdict.py --plan | --selftest | --puissance | --bruts reports/p1/bruts --prov reports/p1/provenance.json --out reports/p1/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

Refus, BASE = S.Refus, S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil")},
        "schema": "ofsi-prereg-p1-1", "document": "docs/PREREGISTRATION_P1.md", "seed0": 202000000, "games": 450, "n": 900, "version": "bdb0513eedae", "paquet": 15,
        "agents": {"V": "teacher5", "P": "profres:1.3:0.15", "R": "profres:1.3:0.30"},
        "bat_v5": {"victoires_ic95_bas_sup_pts": 0.0, "survie_ic95_bas_sup_pts": -3.0}, "R_contre_P": {"survie_ic95_bas_sup_pts": 0.0, "victoires_ecart_min_pts": -5.0},
        "regle": "RESERVE_RETENUE si R bat_v5 ET R survit plus que P ET ecart de victoires R - P >= -5 ; PROFESSEUR_ACTUEL sinon. Conditions toutes obligatoires : aucune correction de multiplicite."}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEY = {"survie": "survit", "victoires": "win"}


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    if set(p) != {f"p1_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
    for i in range(NP):
        w = {p[f"p1_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def bat_v5(v_bas, s_bas): return v_bas > PLAN["bat_v5"]["victoires_ic95_bas_sup_pts"] and s_bas > PLAN["bat_v5"]["survie_ic95_bas_sup_pts"]


def decision(bat, s_bas, v_diff): return "RESERVE_RETENUE" if bat and s_bas > PLAN["R_contre_P"]["survie_ic95_bas_sup_pts"] and v_diff >= PLAN["R_contre_P"]["victoires_ecart_min_pts"] - 1e-9 else "PROFESSEUR_ACTUEL"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    W = with_plan(S.seeds); C = {f"{x}_contre_{y}": (arms[x], arms[y]) for x, y in (("R", "V"), ("R", "P"), ("P", "V"))}
    r = {c: {k: S.pair(x, y, f) for k, f in KEY.items()} for c, (x, y) in C.items()}
    b = {x: bat_v5(r[f"{x}_contre_V"]["victoires"]["ic95_pts"][0], r[f"{x}_contre_V"]["survie"]["ic95_pts"][0]) for x in "RP"}
    fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "decision": decision(b["R"], r["R_contre_P"]["survie"]["ic95_pts"][0], r["R_contre_P"]["victoires"]["diff_pts"]), "R_bat_v5": b["R"], "P_bat_v5_descriptif": b["P"], "comparaisons": r, "fins": fins,
            "cellules": {str(q): {c: {k: S.pair(x, y, f, lambda s: W[s] == q) for k, f in KEY.items()} for c, (x, y) in C.items()} for q in PLAN["bots"]}}


def load(a, docs): return with_plan(S.load, a, docs)


def puissance(T=20000):
    """Effets supposes en points (survie R-V, victoires R-V, survie R-P, victoires R-P), criteres supposes independants ; discordances 20, 40, 17 et 38 % ; intervalle de Wald (proche de Newcombe a cette taille)."""
    import numpy as np
    g = np.random.default_rng(0); n = PLAN["n"]
    def tire(d, e):
        a, b = g.binomial(n, (d + e / 100) / 2, T), g.binomial(n, (d - e / 100) / 2, T); x = (a - b) / n
        return 100 * x, 100 * (x - 1.96 * np.sqrt(((a + b) / n - x ** 2) / n))
    out = {}
    for h in ((2.5, 9, 5, -1), (1, 8, 4, -2), (0, 6, 3, -3), (-3, 9, 0, 0), (0, 0, 5, -1)):
        sv, wv, sp, wp = tire(.20, h[0])[1], tire(.40, h[1])[1], tire(.17, h[2])[1], tire(.38, h[3])[0]
        bat = (wv > 0) & (sv > -3); out["survie R-V {:+}, victoires R-V {:+}, survie R-P {:+}, victoires R-P {:+}".format(*h)] = {"R_bat_v5": round(float(bat.mean()), 3), "RESERVE_RETENUE": round(float((bat & (sp > 0) & (wp >= -5)).mean()), 3)}
    return out


def selftest():
    W = with_plan(S.seeds)
    def arm(a, sv, q): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": i % 20 < sv, "win": i % 20 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(r, p=(16, 8), v=(17, 6)): return verdict({a: load(a, [arm(a, *q)]) for a, q in (("V", v), ("P", p), ("R", r))})
    P = {f"p1_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w"} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(**k):
        q = copy.deepcopy(P); q["p1_R_p03"].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def casse(f):
        d = arm("R", 17, 8); f(d)
        try: load("R", [d]); return False
        except Refus: return True
    x = lit((17, 8)); ok = {"n": len(W) == 900 and sum(b == 20 for b in W.values()) == 450 and min(W) == "bg202000001" and max(W) == "bg202000900", "retenue": x["decision"] == "RESERVE_RETENUE" and x["R_bat_v5"], "P_bat": not x["P_bat_v5_descriptif"],
          "pas_v5": lit((17, 6))["decision"] == "PROFESSEUR_ACTUEL", "survie_egale_P": lit((17, 8), (17, 8))["decision"] == "PROFESSEUR_ACTUEL", "victoires_perdues": lit((17, 7), (16, 9))["decision"] == "PROFESSEUR_ACTUEL", "meurt": lit((15, 9))["decision"] == "PROFESSEUR_ACTUEL",
          "signe": x["comparaisons"]["R_contre_P"]["survie"]["diff_pts"] == 5.0, "seuils": [bat_v5(.1, -2.9), bat_v5(0, 0), bat_v5(5, -3)] == [True, False, False] and [decision(True, .1, -5), decision(True, .1, -5.1), decision(True, 0, 3), decision(False, 4, 3)] == ["RESERVE_RETENUE"] + ["PROFESSEUR_ACTUEL"] * 3, "s1_intact": S.PLAN is BASE,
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
        D = {k: [json.loads((pathlib.Path(a.bruts) / f"p1_{k}_p{i:02d}.json").read_text()) for i in range(NP)] for k in ARMS}
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, D[k]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    v["paquets_repris"] = [f"p1_{k}_p{i:02d}" for k in ARMS for i, d in enumerate(D[k]) if d["secondes"] < 300]
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
