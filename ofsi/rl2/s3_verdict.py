"""Verdict S3 (CRIBLAGE d'ablation, docs/PREREGISTRATION_S3.md) : v5 joue les K premieres decisions puis it6 ; K = 0, 1 (apparition seule), 100, 300. 270 graines, bloc 88 M.
Usage : s3_verdict.py --plan | --selftest | --bruts reports/s3/bruts --prov reports/s3/provenance.json --out reports/s3/verdict.json   (exit 7 = REFUS)"""
import sys, json, hashlib, argparse, pathlib, copy, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from ofsi.rl2 import s1_verdict as S

CK6 = "runs/_snap/spawn_it6_last.pt"; Refus = S.Refus; BASE = S.PLAN
PLAN = {**{k: BASE[k] for k in ("map", "bots", "difficulty", "games", "n", "horizon", "profil", "alpha_holm")},
        "schema": "ofsi-prereg-s3-1", "document": "docs/PREREGISTRATION_S3.md", "seed0": 88000000, "version": "dee251fbeed4", "paquet": 15,
        "checkpoint_sha256": "5fa7af5905bb8d4ca70ff806c1a83cdbdd987e7ad2726781a38a92a4e6323d5e",
        "agents": {"K0": f"spawngreedy:{CK6}", "K1": f"open5:1:{CK6}", "K100": f"open5:100:{CK6}", "K300": f"open5:300:{CK6}"},
        "contrastes": [["K300", "K0"], ["K1", "K0"], ["K300", "K1"]], "descriptifs": [["K100", "K0"], ["K300", "K100"]],
        "gain_total_min_pts": 5.0, "part_haute": [2, 3], "part_basse": [1, 3], "bootstrap": {"n": 10000, "graine": 88}}
PLAN_SHA256 = hashlib.sha256(json.dumps(PLAN, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
ARMS = tuple(PLAN["agents"]); NP = PLAN["n"] // PLAN["paquet"]


def with_plan(f, *a):
    old = S.PLAN, S.PLAN_SHA256; S.PLAN, S.PLAN_SHA256 = PLAN, PLAN_SHA256
    try: return f(*a)
    finally: S.PLAN, S.PLAN_SHA256 = old


def check_prov(p):
    """Version, checkpoint et machine de CHAQUE tache ; les quatre bras d'un paquet doivent venir de la meme machine."""
    if set(p) != {f"s3_{a}_p{i:02d}" for a in ARMS for i in range(NP)}: raise Refus(f"provenance : {len(p)} taches, attendu {len(ARMS) * NP}")
    for t, r in p.items():
        if r["version"] != PLAN["version"]: raise Refus(f"{t} : version {r['version']}")
        if PLAN["checkpoint_sha256"] not in r["inputs_sha256"]: raise Refus(f"{t} : checkpoint hors plan")
    for i in range(NP):
        w = {p[f"s3_{a}_p{i:02d}"]["worker"] for a in ARMS}
        if len(w) != 1 or None in w: raise Refus(f"paquet {i:02d} : machines {w}")


def classe(k0, k1, k300, n):
    """Victoires (nombres) -> lecture. Comparaisons en entiers, sans arrondi."""
    g, a = k300 - k0, k1 - k0
    if 100 * g < PLAN["gain_total_min_pts"] * n: return "GAIN_NON_REPRODUIT"
    (h, hd), (b, bd) = PLAN["part_haute"], PLAN["part_basse"]
    return "APPARITION" if hd * a >= h * g else "JEU_OUVERTURE" if bd * a <= b * g else "MIXTE"


def verdict(arms):
    ad = {g["integrite"]["code"].get("adapter_sha256") for v in arms.values() for g in v.values()}
    if len(ad) != 1 or None in ad: raise Refus(f"adaptateur different ou inconnu : {ad}")
    K = (("survie", "survit"), ("victoires", "win")); W = with_plan(S.seeds); sd = sorted(W); n = len(sd)
    c = {f"{x}-{y}:{k}": S.pair(arms[x], arms[y], key) for x, y in PLAN["contrastes"] for k, key in K}
    run, order = 0.0, sorted(c, key=lambda k: c[k]["p_exact"])
    for i, k in enumerate(order): run = max(run, min(1.0, (len(order) - i) * c[k]["p_exact"])); c[k]["p_holm"] = run
    w = {a: [int(arms[a][s]["win"]) for s in sd] for a in ARMS}; tot = {a: sum(v) for a, v in w.items()}
    r = random.Random(PLAN["bootstrap"]["graine"]); cl = {}
    for _ in range(PLAN["bootstrap"]["n"]):
        ix = r.choices(range(n), k=n); z = classe(*(sum(w[a][i] for i in ix) for a in ("K0", "K1", "K300")), n); cl[z] = cl.get(z, 0) + 1
    fins = {a: {} for a in ARMS}
    for a in ARMS:
        for g in arms[a].values(): fins[a][g["end"]] = fins[a].get(g["end"], 0) + 1
    return {"plan_sha256": PLAN_SHA256, "type": "CRIBLAGE (oriente le prochain entrainement, aucune preuve de superiorite)", "lecture": classe(tot["K0"], tot["K1"], tot["K300"], n),
            "stabilite_bootstrap": {k: v / PLAN["bootstrap"]["n"] for k, v in sorted(cl.items())}, "victoires": tot, "survie": {a: sum(bool(g["survit"]) for g in arms[a].values()) for a in ARMS}, "contrastes": c,
            "descriptifs": {f"{x}-{y}:{k}": S.pair(arms[x], arms[y], key) for x, y in PLAN["descriptifs"] for k, key in K},
            "cellules": {str(b): {f"{x}-{y}:{k}": S.pair(arms[x], arms[y], key, lambda s: W[s] == b)["diff_pts"] for x, y in PLAN["contrastes"] for k, key in K} for b in PLAN["bots"]}, "fins": fins}


def load(a, docs): return with_plan(S.load, a, docs)


def selftest():
    W = with_plan(S.seeds)
    def arm(a, q): return {"agent": PLAN["agents"][a], "horizon": 2500, **PLAN["profil"], "parties": [{"spec": {"_seed": s, "bots": b, "map": "NorthAmerica", "difficulty": "Medium"}, "survit": True, "win": i % 10 < q, "end": "win", "integrite": {"code": {"adapter_sha256": "x"}}} for i, (s, b) in enumerate(W.items())]}
    def lit(*q): return verdict({a: load(a, [arm(a, x)]) for a, x in zip(ARMS, q)})
    v = lit(3, 4, 4, 4)
    P = {f"s3_{a}_p{i:02d}": {"version": PLAN["version"], "worker": "w", "inputs_sha256": [PLAN["checkpoint_sha256"]]} for a in ARMS for i in range(NP)}; check_prov(P)
    def refuse(**k):
        q = copy.deepcopy(P); q["s3_K1_p03"].update(k)
        try: check_prov(q); return False
        except Refus: return True
    def coupe():
        d = arm("K1", 3); d["parties"].pop()
        try: load("K1", [d]); return False
        except Refus: return True
    ok = {"apparition": v["lecture"] == "APPARITION", "ouverture": lit(3, 3, 4, 5)["lecture"] == "JEU_OUVERTURE", "mixte": lit(3, 4, 4, 5)["lecture"] == "MIXTE", "nul": lit(3, 4, 4, 3)["lecture"] == "GAIN_NON_REPRODUIT",
          "bornes": [classe(0, a, 30, 270) for a in (10, 11, 19, 20)] == ["JEU_OUVERTURE", "MIXTE", "MIXTE", "APPARITION"], "diff": v["contrastes"]["K1-K0:victoires"]["diff_pts"] == 10.0, "holm": all(x["p_holm"] >= x["p_exact"] for x in v["contrastes"].values()),
          "s1_intact": S.PLAN is BASE, "refus_machine": refuse(worker="z"), "refus_version": refuse(version="z"), "refus_ckpt": refuse(inputs_sha256=[]), "refus_manquante": coupe()}
    print(json.dumps(ok)); return 0 if all(ok.values()) else 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", action="store_true"); ap.add_argument("--selftest", action="store_true")
    for x in ("bruts", "prov", "out"): ap.add_argument("--" + x)
    a = ap.parse_args()
    if a.plan: print(json.dumps(PLAN, indent=1, ensure_ascii=False)); print(PLAN_SHA256); return 0
    if a.selftest: return selftest()
    try:
        check_prov(json.load(open(a.prov))); v = verdict({k: load(k, [json.loads((pathlib.Path(a.bruts) / f"s3_{k}_p{i:02d}.json").read_text()) for i in range(NP)]) for k in ARMS})
    except Refus as e: print("REFUS :", e); return 7
    pathlib.Path(a.out).write_text(json.dumps(v, indent=1, ensure_ascii=False)); print(json.dumps(v, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": sys.exit(main())
