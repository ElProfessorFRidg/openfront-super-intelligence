"""Verdict I7 (docs/PREREGISTRATION_I7.md) : it7 (N) contre v5 (V) et contre it6 (A), 900 graines neuves (bloc 204 M), trois bras. Plan fige, empreinte PLAN_SHA256. Le sha du reseau it7, inconnu a l'ecriture, est lu dans reports/i7/checkpoint.json (commite avant la premiere partie).
Usage : i7_verdict.py --plan | --selftest | --puissance | --bruts reports/i7/bruts --prov reports/i7/provenance.json --checkpoint reports/i7/checkpoint.json --out reports/i7/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

Refus, BASE = S.Refus, S.PLAN; CK6, CK7 = "runs/_snap/spawn_it6_last.pt", "runs/_snap/spawn_it7_last.pt"
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "horizon", "profil")},
        "schema": "ofsi-prereg-i7-1", "document": "docs/PREREGISTRATION_I7.md", "seed0": 204000000, "games": 450, "n": 900, "version": "bdb0513eedae", "paquet": 15,
        "agents": {"V": "teacher5", "A": CK6, "N": CK7}, "it6_sha256": "5fa7af5905bb8d4ca70ff806c1a83cdbdd987e7ad2726781a38a92a4e6323d5e",
        "bat_v5": {"victoires_ic95_bas_sup_pts": 0.0, "survie_ic95_bas_sup_pts": -3.0}, "progres": {"survie_ic95_bas_sup_pts": 0.0, "victoires_ecart_min_pts": -5.0},
        "regle": "BAT_V5_A_CONFIRMER si N contre V passe bat_v5 ; sinon PROGRES si N survit plus que A et ecart de victoires N - A >= -5 ; sinon SANS_PROGRES. Ordre fixe, une seule analyse."}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]; KEY = {"survie": "survit", "victoires": "win"}


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p, sha7):
    """Version, reseau, et meme worker par paquet. Un changement d hote sous le meme identifiant (cas P1) ne se voit PAS ici : il se controle a part, voir docs/PREREGISTRATION_I7.md § 4."""
    if set(p) != {f"i7_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
        need = {"A": PLAN["it6_sha256"], "N": sha7}.get(t[3])
        if need and need not in r["inputs_sha256"]: raise Refus(f"{t} : reseau hors plan")
    for i in range(NP):
        w = {p[f"i7_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def bat_v5(v_bas, s_bas): return v_bas > PLAN["bat_v5"]["victoires_ic95_bas_sup_pts"] and s_bas > PLAN["bat_v5"]["survie_ic95_bas_sup_pts"]


def decision(bat, s_bas, v_diff): return "BAT_V5_A_CONFIRMER" if bat else "PROGRES" if s_bas > PLAN["progres"]["survie_ic95_bas_sup_pts"] and v_diff >= PLAN["progres"]["victoires_ecart_min_pts"] - 1e-9 else "SANS_PROGRES"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    W = with_plan(S.seeds); C = {f"{x}_contre_{y}": (arms[x], arms[y]) for x, y in (("N", "V"), ("N", "A"), ("A", "V"))}
    r = {c: {k: S.pair(x, y, f) for k, f in KEY.items()} for c, (x, y) in C.items()}; bas = lambda c, k: r[c][k]["ic95_pts"][0]
    b = bat_v5(bas("N_contre_V", "victoires"), bas("N_contre_V", "survie")); fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "decision": decision(b, bas("N_contre_A", "survie"), r["N_contre_A"]["victoires"]["diff_pts"]), "N_bat_v5": b, "comparaisons": r, "fins": fins,
            "cellules": {str(q): {c: {k: S.pair(x, y, f, lambda s: W[s] == q) for k, f in KEY.items()} for c, (x, y) in C.items()} for q in PLAN["bots"]}}


def load(a, docs): return with_plan(S.load, a, docs)


def puissance(T=20000):
    """Effets supposes (survie N-V, victoires N-V, survie N-A, victoires N-A), criteres supposes independants ; discordances 30, 41, 30 et 42 % (S4) ; intervalle de Wald."""
    import numpy as np
    g = np.random.default_rng(0); n = PLAN["n"]
    def tire(d, e):
        a, b = g.binomial(n, (d + e / 100) / 2, T), g.binomial(n, (d - e / 100) / 2, T); x = (a - b) / n
        return 100 * x, 100 * (x - 1.96 * np.sqrt(((a + b) / n - x ** 2) / n))
    out = {}
    for h in ((3, 9, 10, 0), (1, 9, 8, 0), (-1, 9, 6, 0), (-3, 9, 4, 0), (-7, 9, 0, 0)):
        sv, wv, sa, wa = tire(.30, h[0])[1], tire(.41, h[1])[1], tire(.30, h[2])[1], tire(.42, h[3])[0]; bat = (wv > 0) & (sv > -3); pr = ~bat & (sa > 0) & (wa >= -5)
        out["survie N-V {:+}, victoires N-V {:+}, survie N-A {:+}, victoires N-A {:+}".format(*h)] = {"BAT_V5": round(float(bat.mean()), 3), "PROGRES": round(float(pr.mean()), 3)}
    return out


def selftest():
    W = with_plan(S.seeds); H = "h7"
    def arm(a, sv, q): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": i % 20 < sv, "win": i % 20 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(n, a=(14, 8), v=(16, 6)): return verdict({k: load(k, [arm(k, *q)]) for k, q in (("V", v), ("A", a), ("N", n))})
    P = {f"i7_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w", "inputs_sha256": {"V": [], "A": [PLAN["it6_sha256"]], "N": [H]}[a]} for a in ARMS for i in range(NP)}; check_prov(P, H)
    def refuse(t="i7_N_p03", **k):
        q = copy.deepcopy(P); q[t].update(k)
        try: check_prov(q, H); return False
        except Refus: return True
    def casse(f):
        d = arm("N", 16, 8); f(d)
        try: load("N", [d]); return False
        except Refus: return True
    D = lambda *a: lit(*a)["decision"]; x = lit((16, 8))
    ok = {"n": len(W) == 900 and sum(b == 20 for b in W.values()) == 450 and min(W) == "bg204000001" and max(W) == "bg204000900", "bat": D((16, 8)) == "BAT_V5_A_CONFIRMER", "progres": D((15, 8)) == "PROGRES", "rien": D((14, 8)) == "SANS_PROGRES", "victoires_perdues": D((15, 6)) == "SANS_PROGRES",
          "signe": x["comparaisons"]["N_contre_A"]["survie"]["diff_pts"] == 10.0, "seuils": [bat_v5(.1, -2.9), bat_v5(0, 0), bat_v5(5, -3)] == [True, False, False] and [decision(False, .1, -5), decision(False, .1, -5.1), decision(False, 0, 3)] == ["PROGRES", "SANS_PROGRES", "SANS_PROGRES"], "s1_intact": S.PLAN is BASE,
          "refus_machine": refuse(worker="z"), "refus_version": refuse(version="z"), "refus_reseau": refuse(inputs_sha256=[]), "refus_it6": refuse("i7_A_p00", inputs_sha256=[H]), "refus_manquante": casse(lambda d: d["parties"].pop()), "refus_erreur": casse(lambda d: d["parties"][0].update(error="x")), "refus_agent": casse(lambda d: d.update(agent=CK6))}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser()
    for x in ("plan", "selftest", "puissance"): ap.add_argument("--" + x, action="store_true")
    for x in ("bruts", "prov", "checkpoint", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.puissance: print(json.dumps(puissance(), indent=1)); return 0
    if a.selftest: return selftest()
    try:
        D = {k: [json.loads((pathlib.Path(a.bruts) / f"i7_{k}_p{i:02d}.json").read_text()) for i in range(NP)] for k in ARMS}
        check_prov(json.load(open(a.prov)), json.load(open(a.checkpoint))["sha256"]); v = verdict({k: load(k, D[k]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    v["paquets_repris"] = [f"i7_{k}_p{i:02d}" for k in ARMS for i, d in enumerate(D[k]) if d["secondes"] < 300]
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
